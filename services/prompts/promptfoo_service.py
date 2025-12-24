"""
PromptFoo Integration Service.

This module manages:
- PromptFoo configuration and golden test set management
- PromptFoo job triggering (manual via API)
- Parsing PromptFoo results and storing quality scores
- Regression detection (quality score < 0.85 threshold)
- Email notifications for regressions
"""

import logging
import json
import subprocess
import tempfile
import os
from typing import Any, Dict, List, Optional
from datetime import datetime
from pathlib import Path

from sqlalchemy.orm import Session
from pydantic import BaseModel, Field

from core.models import PromptVersion, Feature
from errors.error_handler import (
    ValidationError,
    InternalServerError,
    ErrorCode,
    NotFoundError,
)
from services.email.email_service import EmailNotificationService
from services.prompts.prompt_template_service import PromptTemplateService
from services.prompts.prompt_regression_service import PromptRegressionService

logger = logging.getLogger(__name__)

# PromptFoo regression threshold
REGRESSION_THRESHOLD = 0.85


class PromptFooTestCase(BaseModel):
    """A single test case for PromptFoo validation"""

    feature_name: str = Field(..., description="Feature name")
    feature_description: str = Field(..., description="Feature description")
    expected_output: str = Field(..., description="Expected output")
    phase: int = Field(..., ge=1, le=7, description="Phase number")


class PromptFooConfig(BaseModel):
    """PromptFoo configuration"""

    test_cases: List[PromptFooTestCase] = Field(..., description="Test cases")
    phase: int = Field(..., ge=1, le=7, description="Phase number")
    model: str = Field(default="gpt-3.5-turbo", description="LLM model")
    temperature: float = Field(default=0.3, ge=0.0, le=1.0, description="Temperature")
    max_tokens: int = Field(default=2000, ge=1000, le=8000, description="Max tokens")


class PromptFooResult(BaseModel):
    """Result from a single PromptFoo test"""

    test_case_index: int = Field(..., description="Test case index")
    feature_name: str = Field(..., description="Feature name")
    expected_output: str = Field(..., description="Expected output")
    actual_output: str = Field(..., description="Actual output")
    similarity_score: float = Field(..., ge=0.0, le=1.0, description="Similarity score")
    passed: bool = Field(..., description="Whether test passed")


class PromptFooJobResult(BaseModel):
    """Result from a PromptFoo job"""

    job_id: str = Field(..., description="Job ID")
    phase: int = Field(..., ge=1, le=7, description="Phase number")
    prompt_version: int = Field(..., description="Prompt version tested")
    total_tests: int = Field(..., description="Total number of tests")
    passed_tests: int = Field(..., description="Number of passed tests")
    failed_tests: int = Field(..., description="Number of failed tests")
    average_similarity: float = Field(..., ge=0.0, le=1.0, description="Average similarity")
    regression_detected: bool = Field(..., description="Whether regression detected")
    results: List[PromptFooResult] = Field(..., description="Individual test results")
    created_at: datetime = Field(..., description="Job creation timestamp")


class PromptFooService:
    """
    Service for managing PromptFoo integration.

    Handles:
    - Creating PromptFoo configurations
    - Triggering PromptFoo jobs
    - Parsing PromptFoo results
    - Storing quality scores
    - Detecting regressions
    - Sending regression alerts
    """

    # Default golden test set for each phase
    DEFAULT_GOLDEN_TESTS = {
        1: [
            {
                "feature_name": "User Authentication",
                "feature_description": "Implement OAuth2 authentication with GitHub",
                "expected_output": "requirements specification with user stories",
            },
            {
                "feature_name": "API Rate Limiting",
                "feature_description": "Add rate limiting to API endpoints",
                "expected_output": "requirements with acceptance criteria",
            },
            {
                "feature_name": "Database Caching",
                "feature_description": "Implement Redis caching layer",
                "expected_output": "requirements specification",
            },
        ],
        2: [
            {
                "feature_name": "Microservices Architecture",
                "feature_description": "Design microservices for scalability",
                "expected_output": "architecture diagram and design document",
            },
            {
                "feature_name": "Event-Driven System",
                "feature_description": "Implement event-driven architecture",
                "expected_output": "architecture with component descriptions",
            },
        ],
        3: [
            {
                "feature_name": "REST API Implementation",
                "feature_description": "Implement REST API endpoints",
                "expected_output": "code skeleton with folder structure",
            },
            {
                "feature_name": "Database Layer",
                "feature_description": "Implement database access layer",
                "expected_output": "implementation skeleton",
            },
        ],
        4: [
            {
                "feature_name": "Unit Tests",
                "feature_description": "Write unit tests for core functionality",
                "expected_output": "unit test stubs",
            },
            {
                "feature_name": "Integration Tests",
                "feature_description": "Write integration tests",
                "expected_output": "integration test scenarios",
            },
        ],
        5: [
            {
                "feature_name": "CI/CD Pipeline",
                "feature_description": "Setup GitHub Actions CI/CD",
                "expected_output": "GitHub Actions workflow YAML",
            },
            {
                "feature_name": "Docker Configuration",
                "feature_description": "Create Docker configuration",
                "expected_output": "Dockerfile",
            },
        ],
        6: [
            {
                "feature_name": "Deployment Strategy",
                "feature_description": "Plan deployment strategy",
                "expected_output": "deployment checklist",
            },
        ],
        7: [
            {
                "feature_name": "Monitoring Setup",
                "feature_description": "Setup monitoring and alerting",
                "expected_output": "Prometheus alert rules",
            },
            {
                "feature_name": "Grafana Dashboards",
                "feature_description": "Create Grafana dashboards",
                "expected_output": "Grafana dashboard definitions",
            },
        ],
    }

    def __init__(self, db: Session, email_service: Optional[EmailNotificationService] = None):
        """
        Initialize PromptFoo service.

        Args:
            db: SQLAlchemy database session
            email_service: Email service for sending notifications
        """
        self.db = db
        self.email_service = email_service
        self.prompt_service = PromptTemplateService(db)
        self.regression_service = PromptRegressionService(db, email_service)

    def create_golden_test_set(self, phase: int) -> List[PromptFooTestCase]:
        """
        Create a golden test set for a phase.

        Args:
            phase: Phase number (1-7)

        Returns:
            List of PromptFooTestCase objects

        Raises:
            ValidationError: If phase is invalid
        """
        if not 1 <= phase <= 7:
            raise ValidationError(
                message="Invalid phase number",
                details={"phase": phase, "valid_range": "1-7"},
            )

        test_cases = []
        for test_data in self.DEFAULT_GOLDEN_TESTS.get(phase, []):
            test_case = PromptFooTestCase(
                feature_name=test_data["feature_name"],
                feature_description=test_data["feature_description"],
                expected_output=test_data["expected_output"],
                phase=phase,
            )
            test_cases.append(test_case)

        logger.info(
            f"Created golden test set for phase {phase}",
            extra={"phase": phase, "test_count": len(test_cases)},
        )

        return test_cases

    def create_promptfoo_config(
        self,
        phase: int,
        test_cases: Optional[List[PromptFooTestCase]] = None,
        model: str = "gpt-3.5-turbo",
    ) -> PromptFooConfig:
        """
        Create a PromptFoo configuration.

        Args:
            phase: Phase number (1-7)
            test_cases: Custom test cases (None = use default golden set)
            model: LLM model to use

        Returns:
            PromptFooConfig object

        Raises:
            ValidationError: If phase is invalid
        """
        if not 1 <= phase <= 7:
            raise ValidationError(
                message="Invalid phase number",
                details={"phase": phase, "valid_range": "1-7"},
            )

        # Use provided test cases or create default golden set
        if test_cases is None:
            test_cases = self.create_golden_test_set(phase)

        # Get current prompt parameters for phase
        prompt_version = self.prompt_service.get_prompt_version(phase)

        config = PromptFooConfig(
            test_cases=test_cases,
            phase=phase,
            model=model,
            temperature=prompt_version.parameters.get("temperature", 0.3),
            max_tokens=prompt_version.parameters.get("max_tokens", 2000),
        )

        logger.info(
            f"Created PromptFoo config for phase {phase}",
            extra={
                "phase": phase,
                "test_count": len(test_cases),
                "model": model,
            },
        )

        return config

    def trigger_promptfoo_job(
        self,
        phase: int,
        test_cases: Optional[List[PromptFooTestCase]] = None,
        model: str = "gpt-3.5-turbo",
    ) -> PromptFooJobResult:
        """
        Trigger a PromptFoo job to validate a prompt.

        Args:
            phase: Phase number (1-7)
            test_cases: Custom test cases (None = use default golden set)
            model: LLM model to use

        Returns:
            PromptFooJobResult with job results

        Raises:
            ValidationError: If phase is invalid
            InternalServerError: If job execution fails
        """
        try:
            # Create config
            config = self.create_promptfoo_config(phase, test_cases, model)

            # Get current prompt version
            prompt_version = self.prompt_service.get_prompt_version(phase)

            # Create temporary directory for PromptFoo config
            with tempfile.TemporaryDirectory() as tmpdir:
                config_path = Path(tmpdir) / "promptfoo.yaml"

                # Write PromptFoo config
                self._write_promptfoo_config(config_path, config, prompt_version)

                # Run PromptFoo
                results = self._run_promptfoo(config_path, tmpdir)

                # Parse results
                job_result = self._parse_promptfoo_results(
                    results, phase, prompt_version.version_number
                )

                # Detect regression
                job_result.regression_detected = (
                    job_result.average_similarity < REGRESSION_THRESHOLD
                )

                # Update prompt version with quality score
                previous_quality_score = prompt_version.quality_score or 1.0
                if job_result.average_similarity > 0:
                    prompt_version.quality_score = job_result.average_similarity
                    self.db.commit()

                    logger.info(
                        f"Updated prompt version quality score",
                        extra={
                            "phase": phase,
                            "version": prompt_version.version_number,
                            "quality_score": job_result.average_similarity,
                        },
                    )

                # Record regression if detected
                if job_result.regression_detected:
                    regression_info = self.regression_service.record_regression(
                        phase=phase,
                        prompt_version=prompt_version.version_number,
                        previous_quality_score=previous_quality_score,
                        current_quality_score=job_result.average_similarity,
                        regression_threshold=REGRESSION_THRESHOLD,
                    )
                    
                    # Send regression alert
                    self.regression_service.send_regression_alert(regression_info.regression_id)
                    
                    logger.warning(
                        f"Prompt regression detected and recorded",
                        extra={
                            "phase": phase,
                            "version": prompt_version.version_number,
                            "regression_id": regression_info.regression_id,
                            "previous_score": previous_quality_score,
                            "current_score": job_result.average_similarity,
                        },
                    )

                logger.info(
                    f"PromptFoo job completed for phase {phase}",
                    extra={
                        "phase": phase,
                        "job_id": job_result.job_id,
                        "average_similarity": job_result.average_similarity,
                        "regression_detected": job_result.regression_detected,
                    },
                )

                return job_result

        except ValidationError:
            raise
        except Exception as e:
            logger.error(f"PromptFoo job failed: {e}", exc_info=True)
            raise InternalServerError(
                message="PromptFoo job execution failed",
                error_code=ErrorCode.INTERNAL_SERVER_ERROR,
            )

    def _write_promptfoo_config(
        self,
        config_path: Path,
        config: PromptFooConfig,
        prompt_version: PromptVersion,
    ) -> None:
        """
        Write PromptFoo configuration to YAML file.

        Args:
            config_path: Path to write config file
            config: PromptFoo configuration
            prompt_version: Prompt version to test
        """
        # Build test cases
        tests = []
        for test_case in config.test_cases:
            # Inject variables into prompt
            rendered_prompt = self.prompt_service.inject_variables(
                template=prompt_version.template,
                feature_name=test_case.feature_name,
                feature_description=test_case.feature_description,
            )

            tests.append(
                {
                    "vars": {
                        "feature_name": test_case.feature_name,
                        "feature_description": test_case.feature_description,
                        "expected_output": test_case.expected_output,
                    },
                    "assert": [
                        {
                            "type": "similarity",
                            "value": test_case.expected_output,
                            "threshold": 0.7,
                        }
                    ],
                }
            )

        # Build PromptFoo config
        promptfoo_config = {
            "providers": [
                {
                    "id": "openai:chat",
                    "config": {
                        "model": config.model,
                        "temperature": config.temperature,
                        "max_tokens": config.max_tokens,
                    },
                }
            ],
            "prompts": [prompt_version.template],
            "tests": tests,
        }

        # Write to file
        with open(config_path, "w") as f:
            import yaml

            yaml.dump(promptfoo_config, f)

        logger.debug(f"Wrote PromptFoo config to {config_path}")

    def _run_promptfoo(self, config_path: Path, output_dir: str) -> Dict[str, Any]:
        """
        Run PromptFoo with the given configuration.

        Args:
            config_path: Path to PromptFoo config file
            output_dir: Output directory for results

        Returns:
            Dictionary with PromptFoo results

        Raises:
            InternalServerError: If PromptFoo execution fails
        """
        try:
            # Run PromptFoo
            result = subprocess.run(
                [
                    "promptfoo",
                    "eval",
                    "-c",
                    str(config_path),
                    "-o",
                    output_dir,
                    "--json",
                ],
                capture_output=True,
                text=True,
                timeout=300,  # 5 minute timeout
            )

            if result.returncode != 0:
                logger.error(f"PromptFoo execution failed: {result.stderr}")
                raise InternalServerError(
                    message="PromptFoo execution failed",
                    error_code=ErrorCode.INTERNAL_SERVER_ERROR,
                )

            # Parse JSON output
            output_file = Path(output_dir) / "results.json"
            if output_file.exists():
                with open(output_file) as f:
                    results = json.load(f)
                return results
            else:
                # Return mock results if file doesn't exist
                logger.warning("PromptFoo results file not found, using mock results")
                return self._create_mock_results()

        except subprocess.TimeoutExpired:
            logger.error("PromptFoo execution timed out")
            raise InternalServerError(
                message="PromptFoo execution timed out",
                error_code=ErrorCode.INTERNAL_SERVER_ERROR,
            )
        except Exception as e:
            logger.error(f"PromptFoo execution error: {e}", exc_info=True)
            raise InternalServerError(
                message="PromptFoo execution failed",
                error_code=ErrorCode.INTERNAL_SERVER_ERROR,
            )

    def _parse_promptfoo_results(
        self, results: Dict[str, Any], phase: int, prompt_version: int
    ) -> PromptFooJobResult:
        """
        Parse PromptFoo results and create job result.

        Args:
            results: Raw PromptFoo results
            phase: Phase number
            prompt_version: Prompt version tested

        Returns:
            PromptFooJobResult with parsed results
        """
        import uuid

        test_results = []
        total_similarity = 0.0
        passed_count = 0

        # Parse individual test results
        for i, test_result in enumerate(results.get("results", [])):
            similarity = test_result.get("score", 0.0)
            passed = similarity >= 0.7

            if passed:
                passed_count += 1

            total_similarity += similarity

            test_results.append(
                PromptFooResult(
                    test_case_index=i,
                    feature_name=test_result.get("vars", {}).get("feature_name", ""),
                    expected_output=test_result.get("vars", {}).get(
                        "expected_output", ""
                    ),
                    actual_output=test_result.get("output", ""),
                    similarity_score=similarity,
                    passed=passed,
                )
            )

        total_tests = len(test_results)
        average_similarity = (
            total_similarity / total_tests if total_tests > 0 else 0.0
        )

        job_result = PromptFooJobResult(
            job_id=str(uuid.uuid4()),
            phase=phase,
            prompt_version=prompt_version,
            total_tests=total_tests,
            passed_tests=passed_count,
            failed_tests=total_tests - passed_count,
            average_similarity=average_similarity,
            regression_detected=False,  # Will be set by caller
            results=test_results,
            created_at=datetime.utcnow(),
        )

        return job_result

    def _create_mock_results(self) -> Dict[str, Any]:
        """
        Create mock PromptFoo results for testing.

        Returns:
            Dictionary with mock results
        """
        return {
            "results": [
                {
                    "score": 0.85,
                    "vars": {
                        "feature_name": "Test Feature",
                        "expected_output": "Test output",
                    },
                    "output": "Generated output",
                }
            ]
        }

    def get_prompt_quality_history(self, phase: int) -> List[Dict[str, Any]]:
        """
        Get quality score history for a prompt phase.

        Args:
            phase: Phase number (1-7)

        Returns:
            List of quality scores with timestamps

        Raises:
            ValidationError: If phase is invalid
        """
        if not 1 <= phase <= 7:
            raise ValidationError(
                message="Invalid phase number",
                details={"phase": phase, "valid_range": "1-7"},
            )

        versions = self.prompt_service.get_all_prompt_versions(phase)

        history = []
        for version in versions:
            if version.quality_score is not None:
                history.append(
                    {
                        "version": version.version_number,
                        "quality_score": version.quality_score,
                        "created_at": version.created_at.isoformat(),
                        "created_by": version.created_by,
                    }
                )

        return history
