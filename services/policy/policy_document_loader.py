"""
Policy document loader for ingesting policies from files and external sources.

This module provides:
- Loading policy documents from local files
- Loading policy documents from external sources (URLs, APIs)
- Policy document parsing and validation
- Batch ingestion into Pinecone
"""

import logging
import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from pinecone_client import get_pinecone_client

logger = logging.getLogger(__name__)


class PolicyDocumentLoader:
    """
    Loader for policy documents from various sources.

    Supports:
    - Local file system (Markdown, text files)
    - External URLs (HTTP/HTTPS)
    - Predefined policy templates
    """

    def __init__(self) -> None:
        """Initialize policy document loader."""
        self.pinecone_client = get_pinecone_client()
        self.policies_dir = Path(__file__).parent / "policies"

    def load_policies_from_directory(
        self, directory: Optional[str] = None
    ) -> Tuple[int, int]:
        """
        Load all policy documents from a directory.

        Args:
            directory: Directory path (defaults to ./policies)

        Returns:
            Tuple of (successful_count, failed_count)
        """
        if directory:
            policies_dir = Path(directory)
        else:
            policies_dir = self.policies_dir

        if not policies_dir.exists():
            logger.warning(f"Policies directory not found: {policies_dir}")
            return (0, 0)

        policies = []
        for file_path in policies_dir.glob("*.md"):
            policy = self._load_policy_file(file_path)
            if policy:
                policies.append(policy)

        if not policies:
            logger.warning(f"No policy files found in {policies_dir}")
            return (0, 0)

        # Ingest policies into Pinecone
        successful, failed = self.pinecone_client.add_policies_batch(policies)

        logger.info(
            "Loaded policies from directory",
            extra={
                "directory": str(policies_dir),
                "successful": successful,
                "failed": failed,
            },
        )

        return (successful, failed)

    def _load_policy_file(self, file_path: Path) -> Optional[Dict[str, str]]:
        """
        Load a single policy file.

        Args:
            file_path: Path to policy file

        Returns:
            Policy dict or None if loading failed
        """
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()

            # Extract policy metadata from filename
            # Expected format: policy-name_category_version.md
            # Example: owasp-top-10_security_1.0.md
            stem = file_path.stem
            parts = stem.split("_")

            if len(parts) >= 3:
                policy_name = parts[0].replace("-", " ").title()
                category = parts[1].lower()
                version = parts[2]
            else:
                policy_name = stem.replace("-", " ").title()
                category = "general"
                version = "1.0"

            policy = {
                "policy_id": stem,
                "policy_name": policy_name,
                "policy_content": content,
                "category": category,
                "version": version,
            }

            logger.info(
                "Loaded policy file",
                extra={
                    "file": file_path.name,
                    "policy_name": policy_name,
                    "category": category,
                },
            )

            return policy

        except Exception as e:
            logger.error(f"Failed to load policy file {file_path}: {e}", exc_info=True)
            return None

    def load_predefined_policies(self) -> Tuple[int, int]:
        """
        Load predefined policy templates.

        Returns:
            Tuple of (successful_count, failed_count)
        """
        policies = [
            {
                "policy_id": "owasp-top-10_security_1.0",
                "policy_name": "OWASP Top 10",
                "policy_content": self._get_owasp_top_10(),
                "category": "security",
                "version": "1.0",
            },
            {
                "policy_id": "secure-coding_security_1.0",
                "policy_name": "Secure Coding Guidelines",
                "policy_content": self._get_secure_coding_guidelines(),
                "category": "security",
                "version": "1.0",
            },
            {
                "policy_id": "data-protection_compliance_1.0",
                "policy_name": "Data Protection Policy",
                "policy_content": self._get_data_protection_policy(),
                "category": "compliance",
                "version": "1.0",
            },
            {
                "policy_id": "api-security_security_1.0",
                "policy_name": "API Security Guidelines",
                "policy_content": self._get_api_security_guidelines(),
                "category": "security",
                "version": "1.0",
            },
        ]

        successful, failed = self.pinecone_client.add_policies_batch(policies)

        logger.info(
            "Loaded predefined policies",
            extra={"successful": successful, "failed": failed},
        )

        return (successful, failed)

    @staticmethod
    def _get_owasp_top_10() -> str:
        """Get OWASP Top 10 policy content."""
        return """# OWASP Top 10 Security Guidelines

## 1. Broken Access Control
- Enforce principle of least privilege
- Implement role-based access control (RBAC)
- Validate user permissions on every request
- Use strong authentication mechanisms

## 2. Cryptographic Failures
- Use strong encryption algorithms (AES-256, TLS 1.2+)
- Never store passwords in plain text
- Use salted hashing for passwords (bcrypt, scrypt)
- Protect sensitive data in transit and at rest

## 3. Injection
- Use parameterized queries for database operations
- Validate and sanitize all user inputs
- Use prepared statements
- Implement input validation on both client and server

## 4. Insecure Design
- Implement threat modeling
- Use secure design patterns
- Implement security controls by default
- Document security requirements

## 5. Security Misconfiguration
- Keep all software and dependencies updated
- Remove unnecessary features and services
- Use security headers (CSP, X-Frame-Options, etc.)
- Implement proper error handling without exposing sensitive info

## 6. Vulnerable and Outdated Components
- Maintain inventory of all dependencies
- Monitor for security vulnerabilities
- Update dependencies regularly
- Remove unused dependencies

## 7. Authentication Failures
- Implement multi-factor authentication (MFA)
- Use strong password policies
- Implement account lockout after failed attempts
- Use secure session management

## 8. Software and Data Integrity Failures
- Verify software integrity before deployment
- Use code signing and verification
- Implement secure CI/CD pipelines
- Monitor for unauthorized changes

## 9. Logging and Monitoring Failures
- Log all security-relevant events
- Monitor for suspicious activities
- Implement alerting for security incidents
- Retain logs for audit purposes

## 10. Server-Side Request Forgery (SSRF)
- Validate and sanitize URLs
- Implement network segmentation
- Use allowlists for external requests
- Disable unnecessary protocols (FTP, SMTP, etc.)
"""

    @staticmethod
    def _get_secure_coding_guidelines() -> str:
        """Get Secure Coding Guidelines policy content."""
        return """# Secure Coding Guidelines

## Input Validation
- Validate all user inputs
- Use allowlists instead of blocklists
- Implement length and format validation
- Reject invalid input rather than trying to fix it

## Output Encoding
- Encode output based on context (HTML, URL, JavaScript, CSS)
- Use templating engines with auto-escaping
- Avoid string concatenation for dynamic content

## Error Handling
- Implement comprehensive error handling
- Log errors with sufficient context
- Don't expose sensitive information in error messages
- Implement graceful degradation

## Authentication & Authorization
- Implement strong authentication mechanisms
- Use established libraries (OAuth, SAML, etc.)
- Implement proper session management
- Enforce authorization checks on every operation

## Cryptography
- Use well-established cryptographic libraries
- Never implement custom cryptography
- Use appropriate key sizes and algorithms
- Implement secure key management

## Dependency Management
- Keep dependencies up to date
- Monitor for security vulnerabilities
- Use dependency scanning tools
- Remove unused dependencies

## Code Review
- Implement mandatory code reviews
- Review security-critical code thoroughly
- Use automated security scanning tools
- Document security decisions

## Testing
- Implement security testing in CI/CD
- Perform penetration testing
- Implement fuzzing for input validation
- Test error handling paths
"""

    @staticmethod
    def _get_data_protection_policy() -> str:
        """Get Data Protection Policy content."""
        return """# Data Protection Policy

## Personal Data Handling
- Collect only necessary personal data
- Obtain explicit consent before collection
- Implement data minimization principles
- Provide data access and deletion capabilities

## Data Storage
- Encrypt sensitive data at rest
- Use secure storage mechanisms
- Implement access controls
- Maintain data backups

## Data Transmission
- Use TLS/SSL for all data transmission
- Encrypt sensitive data in transit
- Implement certificate pinning for mobile apps
- Validate certificate chains

## Data Retention
- Define retention periods for each data type
- Implement automated deletion of expired data
- Maintain audit trails for data access
- Document data retention policies

## Data Breach Response
- Implement incident response procedures
- Notify affected parties within required timeframes
- Document all breach incidents
- Implement corrective measures

## Third-Party Data Handling
- Implement data processing agreements
- Audit third-party security practices
- Restrict data sharing to necessary parties
- Implement data transfer controls

## Compliance
- Comply with GDPR, CCPA, and other regulations
- Implement privacy by design
- Conduct privacy impact assessments
- Maintain compliance documentation
"""

    @staticmethod
    def _get_api_security_guidelines() -> str:
        """Get API Security Guidelines policy content."""
        return """# API Security Guidelines

## Authentication
- Implement API key management
- Use OAuth 2.0 for delegated access
- Implement mutual TLS for service-to-service communication
- Rotate credentials regularly

## Authorization
- Implement role-based access control (RBAC)
- Validate permissions on every API call
- Implement scope-based authorization
- Use principle of least privilege

## Rate Limiting
- Implement rate limiting per user/API key
- Use exponential backoff for retries
- Implement DDoS protection
- Monitor for abuse patterns

## Input Validation
- Validate all input parameters
- Implement schema validation
- Use type checking
- Reject oversized payloads

## Output Security
- Implement proper error responses
- Don't expose internal system details
- Use consistent response formats
- Implement versioning for API changes

## Logging & Monitoring
- Log all API requests and responses
- Monitor for suspicious patterns
- Implement alerting for security events
- Maintain audit trails

## API Versioning
- Implement API versioning strategy
- Deprecate old API versions gracefully
- Maintain backward compatibility where possible
- Document API changes

## Documentation
- Document all API endpoints
- Provide security guidelines for API consumers
- Include authentication requirements
- Document rate limits and quotas
"""

    def load_policies_from_urls(
        self, urls: List[str]
    ) -> Tuple[int, int]:
        """
        Load policy documents from external URLs.

        Args:
            urls: List of URLs to policy documents

        Returns:
            Tuple of (successful_count, failed_count)
        """
        import httpx

        policies = []

        for url in urls:
            try:
                response = httpx.get(url, timeout=10.0)
                response.raise_for_status()

                # Extract policy metadata from URL
                policy_name = url.split("/")[-1].replace(".md", "").replace("-", " ")
                policy_id = url.split("/")[-1].replace(".md", "")

                policy = {
                    "policy_id": policy_id,
                    "policy_name": policy_name,
                    "policy_content": response.text,
                    "category": "external",
                    "version": "1.0",
                }

                policies.append(policy)

                logger.info(f"Loaded policy from URL: {url}")

            except Exception as e:
                logger.error(f"Failed to load policy from URL {url}: {e}", exc_info=True)

        if not policies:
            logger.warning("No policies loaded from URLs")
            return (0, len(urls))

        # Ingest policies into Pinecone
        successful, failed = self.pinecone_client.add_policies_batch(policies)

        logger.info(
            "Loaded policies from URLs",
            extra={"successful": successful, "failed": failed},
        )

        return (successful, failed)


def load_all_policies() -> Tuple[int, int]:
    """
    Load all policies (predefined + from directory).

    Returns:
        Tuple of (total_successful, total_failed)
    """
    loader = PolicyDocumentLoader()

    # Load predefined policies
    pred_success, pred_failed = loader.load_predefined_policies()

    # Load policies from directory if it exists
    dir_success, dir_failed = loader.load_policies_from_directory()

    total_success = pred_success + dir_success
    total_failed = pred_failed + dir_failed

    logger.info(
        "All policies loaded",
        extra={
            "total_successful": total_success,
            "total_failed": total_failed,
        },
    )

    return (total_success, total_failed)
