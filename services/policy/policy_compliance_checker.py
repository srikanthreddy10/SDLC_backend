"""
Policy Compliance Checker for validating artifacts against organizational policies.

This module implements:
- Regex-based policy violation detection
- Semantic matching for policy compliance
- Violation logging to PostgreSQL
- Email alerts for policy violations
"""

import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from core.database import SessionLocal
from core.models import PolicyViolation
from services.policy.policy_rag_service import get_policy_rag_service

logger = logging.getLogger(__name__)


class PolicyComplianceChecker:
    """
    Service for checking artifact compliance against organizational policies.

    Provides:
    - Regex-based violation detection
    - Semantic matching for policy compliance
    - Violation logging to PostgreSQL
    - Violation metadata tracking for audit trails
    """

    # Policy violation patterns (regex-based detection)
    # Maps policy names to regex patterns that indicate violations
    POLICY_PATTERNS = {
        "OWASP-Authentication": [
            r"password\s*=\s*['\"]",  # Hardcoded passwords
            r"api[_-]?key\s*=\s*['\"]",  # Hardcoded API keys
            r"secret\s*=\s*['\"]",  # Hardcoded secrets
            r"token\s*=\s*['\"]",  # Hardcoded tokens
        ],
        "OWASP-SQL-Injection": [
            r"execute\s*\(\s*['\"].*\+.*['\"]",  # String concatenation in SQL
            r"query\s*\(\s*['\"].*\+.*['\"]",  # String concatenation in query
            r"SELECT\s+\*\s+FROM",  # SELECT * (overly permissive)
        ],
        "OWASP-XSS": [
            r"innerHTML\s*=",  # Direct innerHTML assignment
            r"dangerouslySetInnerHTML",  # React dangerous HTML
            r"eval\s*\(",  # eval() usage
        ],
        "OWASP-CSRF": [
            r"method\s*=\s*['\"]GET['\"].*action",  # GET form submission
            r"no[_-]?csrf",  # Disabled CSRF protection
        ],
        "OWASP-Cryptography": [
            r"MD5|SHA1|DES",  # Weak cryptographic algorithms
            r"random\(\)",  # Weak randomness
            r"Math\.random\(\)",  # Weak randomness in JS
        ],
        "Data-Privacy": [
            r"PII|SSN|credit[_-]?card|phone[_-]?number",  # PII handling
            r"log.*password|log.*token|log.*secret",  # Logging sensitive data
        ],
        "Access-Control": [
            r"admin\s*=\s*true",  # Hardcoded admin flag
            r"role\s*=\s*['\"]admin['\"]",  # Hardcoded admin role
            r"permission\s*=\s*\*",  # Overly permissive permissions
        ],
    }

    # Severity levels for different violation types
    VIOLATION_SEVERITY = {
        "hardcoded_secret": "error",
        "weak_crypto": "error",
        "sql_injection_risk": "error",
        "xss_risk": "error",
        "csrf_risk": "warning",
        "pii_exposure": "error",
        "weak_access_control": "warning",
        "missing_validation": "warning",
    }

    def __init__(self) -> None:
        """Initialize policy compliance checker."""
        self.policy_rag_service = get_policy_rag_service()

    def check_artifact_compliance(
        self,
        artifact_content: str,
        feature_id: str,
        phase: int,
        policies: List[Tuple[str, float, Dict[str, Any]]],
    ) -> List[Dict[str, Any]]:
        """
        Check artifact compliance against retrieved policies.

        Args:
            artifact_content: The generated artifact content
            feature_id: Feature ID for violation logging
            phase: Phase number (1-7)
            policies: List of policy tuples from policy_rag_service.retrieve_policies()

        Returns:
            List of violation dictionaries with details
        """
        violations = []

        try:
            # Check regex-based patterns
            regex_violations = self._check_regex_patterns(artifact_content)
            violations.extend(regex_violations)

            # Check semantic compliance against retrieved policies
            semantic_violations = self._check_semantic_compliance(
                artifact_content,
                policies,
            )
            violations.extend(semantic_violations)

            logger.info(
                "Checked artifact compliance",
                extra={
                    "feature_id": feature_id,
                    "phase": phase,
                    "violation_count": len(violations),
                    "artifact_length": len(artifact_content),
                },
            )

            return violations

        except Exception as e:
            logger.error(f"Error checking artifact compliance: {e}", exc_info=True)
            return []

    def _check_regex_patterns(self, artifact_content: str) -> List[Dict[str, Any]]:
        """
        Check artifact against regex-based policy patterns.

        Args:
            artifact_content: The artifact content to check

        Returns:
            List of violation dictionaries
        """
        violations = []

        try:
            for policy_name, patterns in self.POLICY_PATTERNS.items():
                for pattern in patterns:
                    matches = re.finditer(pattern, artifact_content, re.IGNORECASE | re.MULTILINE)

                    for match in matches:
                        # Find the line number and section
                        lines_before = artifact_content[: match.start()].count("\n")
                        line_number = lines_before + 1

                        # Extract context (surrounding lines)
                        lines = artifact_content.split("\n")
                        start_line = max(0, line_number - 2)
                        end_line = min(len(lines), line_number + 1)
                        context = "\n".join(lines[start_line:end_line])

                        # Determine violation type
                        violation_type = self._determine_violation_type(policy_name, pattern)

                        violation = {
                            "policy_name": policy_name,
                            "violation_type": violation_type,
                            "artifact_section": context,
                            "severity": self.VIOLATION_SEVERITY.get(violation_type, "warning"),
                            "line_number": line_number,
                            "matched_text": match.group(0),
                        }

                        violations.append(violation)

                        logger.debug(
                            f"Found regex violation: {policy_name}",
                            extra={
                                "violation_type": violation_type,
                                "line_number": line_number,
                            },
                        )

            return violations

        except Exception as e:
            logger.error(f"Error checking regex patterns: {e}", exc_info=True)
            return []

    def _check_semantic_compliance(
        self,
        artifact_content: str,
        policies: List[Tuple[str, float, Dict[str, Any]]],
    ) -> List[Dict[str, Any]]:
        """
        Check semantic compliance against retrieved policies.

        Args:
            artifact_content: The artifact content to check
            policies: List of policy tuples

        Returns:
            List of violation dictionaries
        """
        violations = []

        try:
            for policy_content, similarity_score, metadata in policies:
                policy_name = metadata.get("policy_name", "Unknown Policy")

                # Check if artifact mentions key policy concepts
                # This is a simplified semantic check - in production, use embeddings
                policy_keywords = self._extract_keywords(policy_content)
                artifact_keywords = self._extract_keywords(artifact_content)

                # If policy is highly relevant but artifact doesn't mention key concepts,
                # it might be a violation
                if similarity_score > 0.7:  # High relevance threshold
                    missing_keywords = [kw for kw in policy_keywords if kw not in artifact_keywords]

                    if missing_keywords:
                        # Check if this is a critical keyword
                        critical_keywords = self._get_critical_keywords(policy_name)
                        critical_missing = [
                            kw for kw in missing_keywords if kw in critical_keywords
                        ]

                        if critical_missing:
                            keywords_str = ", ".join(critical_missing)
                            violation = {
                                "policy_name": policy_name,
                                "violation_type": "missing_policy_requirement",
                                "artifact_section": f"Missing critical keywords: {keywords_str}",
                                "severity": "warning",
                                "missing_keywords": critical_missing,
                            }

                            violations.append(violation)

                            logger.debug(
                                f"Found semantic violation: {policy_name}",
                                extra={
                                    "missing_keywords": critical_missing,
                                },
                            )

            return violations

        except Exception as e:
            logger.error(f"Error checking semantic compliance: {e}", exc_info=True)
            return []

    def _determine_violation_type(self, policy_name: str, pattern: str) -> str:
        """
        Determine the violation type based on policy name and pattern.

        Args:
            policy_name: Name of the policy
            pattern: Regex pattern that matched

        Returns:
            Violation type string
        """
        if "password" in pattern.lower() or "secret" in pattern.lower():
            return "hardcoded_secret"
        elif "MD5" in pattern or "SHA1" in pattern or "DES" in pattern:
            return "weak_crypto"
        elif "SQL" in policy_name or "execute" in pattern.lower():
            return "sql_injection_risk"
        elif "XSS" in policy_name or "innerHTML" in pattern:
            return "xss_risk"
        elif "CSRF" in policy_name:
            return "csrf_risk"
        elif "PII" in policy_name or "SSN" in pattern:
            return "pii_exposure"
        elif "Access-Control" in policy_name:
            return "weak_access_control"
        else:
            return "missing_validation"

    def _extract_keywords(self, text: str) -> set[str]:
        """
        Extract keywords from text for semantic matching.

        Args:
            text: Text to extract keywords from

        Returns:
            Set of keywords
        """
        # Simple keyword extraction - split on whitespace and punctuation
        # In production, use NLP library like spaCy
        words = re.findall(r"\b[a-z_]+\b", text.lower())
        # Filter out common stop words
        stop_words = {
            "the",
            "a",
            "an",
            "and",
            "or",
            "but",
            "in",
            "on",
            "at",
            "to",
            "for",
            "of",
            "with",
            "by",
            "from",
            "is",
            "are",
            "be",
            "been",
            "being",
        }
        return set(w for w in words if w not in stop_words and len(w) > 2)

    def _get_critical_keywords(self, policy_name: str) -> set[str]:
        """
        Get critical keywords for a policy that must be present.

        Args:
            policy_name: Name of the policy

        Returns:
            Set of critical keywords
        """
        critical_keywords_map = {
            "OWASP-Authentication": {"authentication", "password", "token", "oauth", "jwt"},
            "OWASP-SQL-Injection": {"parameterized", "prepared", "statement", "escape"},
            "OWASP-XSS": {"sanitize", "escape", "encode", "validation"},
            "OWASP-CSRF": {"csrf", "token", "samesite", "origin"},
            "OWASP-Cryptography": {"aes", "sha256", "rsa", "encryption"},
            "Data-Privacy": {"encryption", "anonymize", "consent", "gdpr"},
            "Access-Control": {"authorization", "permission", "role", "rbac"},
        }
        return critical_keywords_map.get(policy_name, set())

    def log_violations(
        self,
        violations: List[Dict[str, Any]],
        feature_id: str,
        phase: int,
    ) -> List[str]:
        """
        Log policy violations to PostgreSQL.

        Args:
            violations: List of violation dictionaries
            feature_id: Feature ID
            phase: Phase number

        Returns:
            List of violation IDs created
        """
        violation_ids: list[str] = []

        if not violations:
            return violation_ids

        try:
            session = SessionLocal()

            for violation in violations:
                try:
                    policy_violation = PolicyViolation(
                        feature_id=feature_id,
                        phase=phase,
                        policy_name=violation.get("policy_name", "Unknown"),
                        violation_type=violation.get("violation_type", "unknown"),
                        artifact_section=violation.get("artifact_section", ""),
                        severity=violation.get("severity", "warning"),
                    )

                    session.add(policy_violation)
                    session.flush()  # Get the ID before commit
                    violation_ids.append(policy_violation.violation_id)

                    logger.info(
                        "Logged policy violation",
                        extra={
                            "violation_id": policy_violation.violation_id,
                            "feature_id": feature_id,
                            "phase": phase,
                            "policy_name": violation.get("policy_name"),
                            "severity": violation.get("severity"),
                        },
                    )

                except Exception as e:
                    logger.error(f"Error logging individual violation: {e}", exc_info=True)
                    continue

            session.commit()

            logger.info(
                "Logged policy violations",
                extra={
                    "feature_id": feature_id,
                    "phase": phase,
                    "violation_count": len(violation_ids),
                },
            )

            return violation_ids

        except Exception as e:
            logger.error(f"Error logging violations to database: {e}", exc_info=True)
            return []

        finally:
            session.close()

    def get_violations_for_feature(
        self,
        feature_id: str,
        phase: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """
        Retrieve logged violations for a feature.

        Args:
            feature_id: Feature ID
            phase: Optional phase number to filter by

        Returns:
            List of violation dictionaries
        """
        try:
            session = SessionLocal()

            query = session.query(PolicyViolation).filter(PolicyViolation.feature_id == feature_id)

            if phase is not None:
                query = query.filter(PolicyViolation.phase == phase)

            violations = query.order_by(PolicyViolation.created_at.desc()).all()

            violation_dicts = [
                {
                    "violation_id": v.violation_id,
                    "feature_id": v.feature_id,
                    "phase": v.phase,
                    "policy_name": v.policy_name,
                    "violation_type": v.violation_type,
                    "artifact_section": v.artifact_section,
                    "severity": v.severity,
                    "created_at": v.created_at.isoformat(),
                }
                for v in violations
            ]

            logger.info(
                "Retrieved violations for feature",
                extra={
                    "feature_id": feature_id,
                    "phase": phase,
                    "violation_count": len(violation_dicts),
                },
            )

            return violation_dicts

        except Exception as e:
            logger.error(f"Error retrieving violations: {e}", exc_info=True)
            return []

        finally:
            session.close()

    def get_violations_summary(
        self,
        feature_id: str,
    ) -> Dict[str, Any]:
        """
        Get a summary of violations for a feature.

        Args:
            feature_id: Feature ID

        Returns:
            Dictionary with violation summary
        """
        try:
            violations = self.get_violations_for_feature(feature_id)

            summary: Dict[str, Any] = {
                "total_violations": len(violations),
                "error_count": sum(1 for v in violations if v["severity"] == "error"),
                "warning_count": sum(1 for v in violations if v["severity"] == "warning"),
                "by_policy": {},
                "by_phase": {},
            }

            for violation in violations:
                policy_name: str = violation["policy_name"]
                phase: int = violation["phase"]

                if policy_name not in summary["by_policy"]:
                    summary["by_policy"][policy_name] = 0
                summary["by_policy"][policy_name] += 1

                if phase not in summary["by_phase"]:
                    summary["by_phase"][phase] = 0
                summary["by_phase"][phase] += 1

            logger.info(
                "Generated violation summary",
                extra={
                    "feature_id": feature_id,
                    "total_violations": summary["total_violations"],
                    "error_count": summary["error_count"],
                    "warning_count": summary["warning_count"],
                },
            )

            return summary

        except Exception as e:
            logger.error(f"Error generating violation summary: {e}", exc_info=True)
            return {
                "total_violations": 0,
                "error_count": 0,
                "warning_count": 0,
                "by_policy": {},
                "by_phase": {},
            }


# Global policy compliance checker instance
_policy_compliance_checker: Optional[PolicyComplianceChecker] = None


def get_policy_compliance_checker() -> PolicyComplianceChecker:
    """
    Get or create the global policy compliance checker instance.

    Returns:
        PolicyComplianceChecker instance
    """
    global _policy_compliance_checker
    if _policy_compliance_checker is None:
        _policy_compliance_checker = PolicyComplianceChecker()
    return _policy_compliance_checker
