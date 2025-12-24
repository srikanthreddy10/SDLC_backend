"""
Tests for policy compliance checker.

Tests:
- Regex-based violation detection
- Semantic compliance checking
- Violation logging to PostgreSQL
- Violation retrieval and summary
"""

from datetime import datetime
from unittest.mock import MagicMock, patch

import pytest
from policy_compliance_checker import (
    PolicyComplianceChecker,
    get_policy_compliance_checker,
)


class TestPolicyComplianceChecker:
    """Test suite for PolicyComplianceChecker"""

    @pytest.fixture
    def checker(self):
        """Create a policy compliance checker instance"""
        return PolicyComplianceChecker()

    @pytest.fixture
    def sample_policies(self):
        """Sample policies for testing"""
        return [
            (
                "Use strong authentication mechanisms like OAuth 2.0 or JWT tokens.",
                0.85,
                {
                    "policy_name": "OWASP-Authentication",
                    "category": "security",
                    "version": "1.0",
                },
            ),
            (
                "Always use parameterized queries to prevent SQL injection.",
                0.90,
                {
                    "policy_name": "OWASP-SQL-Injection",
                    "category": "security",
                    "version": "1.0",
                },
            ),
        ]

    def test_check_regex_patterns_hardcoded_password(self, checker):
        """Test detection of hardcoded passwords"""
        artifact = """
        def connect_to_db():
            password = "super_secret_123"
            return connect(password)
        """

        violations = checker._check_regex_patterns(artifact)

        assert len(violations) > 0
        assert any(v["policy_name"] == "OWASP-Authentication" for v in violations)
        assert any(v["severity"] == "error" for v in violations)

    def test_check_regex_patterns_hardcoded_api_key(self, checker):
        """Test detection of hardcoded API keys"""
        artifact = """
        config = {
            api_key = "sk-1234567890abcdef"
        }
        """

        violations = checker._check_regex_patterns(artifact)

        assert len(violations) > 0
        assert any(v["policy_name"] == "OWASP-Authentication" for v in violations)

    def test_check_regex_patterns_sql_injection_risk(self, checker):
        """Test detection of SQL injection risks"""
        artifact = """
        query = "SELECT * FROM users WHERE id = " + user_id
        execute(query)
        """

        violations = checker._check_regex_patterns(artifact)

        assert len(violations) > 0
        assert any(v["violation_type"] == "sql_injection_risk" for v in violations)

    def test_check_regex_patterns_xss_risk(self, checker):
        """Test detection of XSS risks"""
        artifact = """
        document.getElementById('content').innerHTML = userInput
        """

        violations = checker._check_regex_patterns(artifact)

        assert len(violations) > 0
        assert any(v["violation_type"] == "xss_risk" for v in violations)

    def test_check_regex_patterns_weak_crypto(self, checker):
        """Test detection of weak cryptographic algorithms"""
        artifact = """
        import hashlib
        hash_value = hashlib.md5(password.encode()).hexdigest()
        """

        violations = checker._check_regex_patterns(artifact)

        assert len(violations) > 0
        assert any(v["violation_type"] == "weak_crypto" for v in violations)

    def test_check_regex_patterns_no_violations(self, checker):
        """Test artifact with no violations"""
        artifact = """
        def authenticate_user(username, password):
            # Use bcrypt for password hashing
            hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt())
            return verify_password(username, hashed)
        """

        violations = checker._check_regex_patterns(artifact)

        # Should have no violations (or very few)
        assert len(violations) == 0

    def test_check_semantic_compliance_missing_keywords(self, checker, sample_policies):
        """Test semantic compliance checking for missing keywords"""
        artifact = """
        def login():
            # Simple login without proper authentication
            return True
        """

        violations = checker._check_semantic_compliance(artifact, sample_policies)

        # Should detect missing authentication keywords
        assert len(violations) > 0

    def test_check_semantic_compliance_with_keywords(self, checker, sample_policies):
        """Test semantic compliance with proper keywords"""
        artifact = """
        def authenticate_user(username, password):
            # Use OAuth 2.0 for authentication
            token = oauth.authenticate(username, password)
            return jwt.encode(token)
        """

        violations = checker._check_semantic_compliance(artifact, sample_policies)

        # Should have fewer violations due to proper keywords
        assert len(violations) <= len(sample_policies)

    def test_check_artifact_compliance_combined(self, checker, sample_policies):
        """Test combined compliance checking"""
        artifact = """
        def connect():
            password = "hardcoded_pass"
            query = "SELECT * FROM users WHERE id = " + user_id
            execute(query)
        """

        violations = checker.check_artifact_compliance(
            artifact_content=artifact,
            feature_id="test-feature-1",
            phase=1,
            policies=sample_policies,
        )

        assert len(violations) > 0
        assert any(v["severity"] == "error" for v in violations)

    def test_determine_violation_type_hardcoded_secret(self, checker):
        """Test violation type determination for hardcoded secrets"""
        violation_type = checker._determine_violation_type(
            "OWASP-Authentication",
            r"password\s*=\s*['\"]",
        )
        assert violation_type == "hardcoded_secret"

    def test_determine_violation_type_weak_crypto(self, checker):
        """Test violation type determination for weak crypto"""
        violation_type = checker._determine_violation_type(
            "OWASP-Cryptography",
            "MD5",
        )
        assert violation_type == "weak_crypto"

    def test_determine_violation_type_sql_injection(self, checker):
        """Test violation type determination for SQL injection"""
        violation_type = checker._determine_violation_type(
            "OWASP-SQL-Injection",
            r"execute\s*\(\s*['\"].*\+.*['\"]",
        )
        assert violation_type == "sql_injection_risk"

    def test_extract_keywords(self, checker):
        """Test keyword extraction"""
        text = "Use strong authentication with OAuth 2.0 tokens"
        keywords = checker._extract_keywords(text)

        assert "authentication" in keywords
        assert "oauth" in keywords
        assert "tokens" in keywords
        # Stop words should be filtered
        assert "the" not in keywords
        assert "with" not in keywords

    def test_get_critical_keywords(self, checker):
        """Test critical keywords retrieval"""
        keywords = checker._get_critical_keywords("OWASP-Authentication")

        assert "authentication" in keywords
        assert "password" in keywords
        assert "token" in keywords

    @patch("policy_compliance_checker.SessionLocal")
    def test_log_violations(self, mock_session_local, checker):
        """Test logging violations to database"""
        mock_session = MagicMock()
        mock_session_local.return_value = mock_session

        violations = [
            {
                "policy_name": "OWASP-Authentication",
                "violation_type": "hardcoded_secret",
                "artifact_section": "password = 'secret'",
                "severity": "error",
            },
        ]

        violation_ids = checker.log_violations(
            violations=violations,
            feature_id="test-feature-1",
            phase=1,
        )

        assert len(violation_ids) > 0
        mock_session.add.assert_called()
        mock_session.commit.assert_called()

    @patch("policy_compliance_checker.SessionLocal")
    def test_log_violations_empty_list(self, mock_session_local, checker):
        """Test logging empty violations list"""
        mock_session = MagicMock()
        mock_session_local.return_value = mock_session

        violation_ids = checker.log_violations(
            violations=[],
            feature_id="test-feature-1",
            phase=1,
        )

        assert len(violation_ids) == 0
        mock_session.add.assert_not_called()

    @patch("policy_compliance_checker.SessionLocal")
    def test_get_violations_for_feature(self, mock_session_local, checker):
        """Test retrieving violations for a feature"""
        mock_session = MagicMock()
        mock_session_local.return_value = mock_session

        # Mock violation objects
        mock_violation = MagicMock()
        mock_violation.violation_id = "violation-1"
        mock_violation.feature_id = "test-feature-1"
        mock_violation.phase = 1
        mock_violation.policy_name = "OWASP-Authentication"
        mock_violation.violation_type = "hardcoded_secret"
        mock_violation.artifact_section = "password = 'secret'"
        mock_violation.severity = "error"
        mock_violation.created_at = datetime.utcnow()

        mock_query = MagicMock()
        mock_query.filter.return_value = mock_query
        mock_query.order_by.return_value.all.return_value = [mock_violation]
        mock_session.query.return_value = mock_query

        violations = checker.get_violations_for_feature(
            feature_id="test-feature-1",
            phase=1,
        )

        assert len(violations) == 1
        assert violations[0]["violation_id"] == "violation-1"
        assert violations[0]["policy_name"] == "OWASP-Authentication"

    @patch("policy_compliance_checker.SessionLocal")
    def test_get_violations_summary(self, mock_session_local, checker):
        """Test generating violation summary"""
        mock_session = MagicMock()
        mock_session_local.return_value = mock_session

        # Mock violation objects
        mock_violation1 = MagicMock()
        mock_violation1.violation_id = "violation-1"
        mock_violation1.feature_id = "test-feature-1"
        mock_violation1.phase = 1
        mock_violation1.policy_name = "OWASP-Authentication"
        mock_violation1.violation_type = "hardcoded_secret"
        mock_violation1.artifact_section = "password = 'secret'"
        mock_violation1.severity = "error"
        mock_violation1.created_at = datetime.utcnow()

        mock_violation2 = MagicMock()
        mock_violation2.violation_id = "violation-2"
        mock_violation2.feature_id = "test-feature-1"
        mock_violation2.phase = 1
        mock_violation2.policy_name = "OWASP-SQL-Injection"
        mock_violation2.violation_type = "sql_injection_risk"
        mock_violation2.artifact_section = "SELECT * FROM users WHERE id = user_id"
        mock_violation2.severity = "error"
        mock_violation2.created_at = datetime.utcnow()

        mock_query = MagicMock()
        mock_query.filter.return_value = mock_query
        mock_query.order_by.return_value.all.return_value = [mock_violation1, mock_violation2]
        mock_session.query.return_value = mock_query

        summary = checker.get_violations_summary(feature_id="test-feature-1")

        assert summary["total_violations"] == 2
        assert summary["error_count"] == 2
        assert summary["warning_count"] == 0
        assert "OWASP-Authentication" in summary["by_policy"]
        assert "OWASP-SQL-Injection" in summary["by_policy"]

    def test_get_policy_compliance_checker_singleton(self):
        """Test that get_policy_compliance_checker returns singleton"""
        checker1 = get_policy_compliance_checker()
        checker2 = get_policy_compliance_checker()

        assert checker1 is checker2

    def test_violation_severity_mapping(self, checker):
        """Test violation severity mapping"""
        assert checker.VIOLATION_SEVERITY["hardcoded_secret"] == "error"
        assert checker.VIOLATION_SEVERITY["weak_crypto"] == "error"
        assert checker.VIOLATION_SEVERITY["sql_injection_risk"] == "error"
        assert checker.VIOLATION_SEVERITY["xss_risk"] == "error"
        assert checker.VIOLATION_SEVERITY["csrf_risk"] == "warning"
        assert checker.VIOLATION_SEVERITY["pii_exposure"] == "error"

    def test_policy_patterns_coverage(self, checker):
        """Test that all major policies have patterns"""
        expected_policies = [
            "OWASP-Authentication",
            "OWASP-SQL-Injection",
            "OWASP-XSS",
            "OWASP-CSRF",
            "OWASP-Cryptography",
            "Data-Privacy",
            "Access-Control",
        ]

        for policy in expected_policies:
            assert policy in checker.POLICY_PATTERNS
            assert len(checker.POLICY_PATTERNS[policy]) > 0

    def test_check_regex_patterns_multiple_violations(self, checker):
        """Test detection of multiple violations in single artifact"""
        artifact = """
        def insecure_code():
            password = "secret123"
            api_key = "key_abc123"
            query = "SELECT * FROM users WHERE id = " + user_id
            execute(query)
        """

        violations = checker._check_regex_patterns(artifact)

        assert len(violations) >= 3
        violation_types = {v["violation_type"] for v in violations}
        assert "hardcoded_secret" in violation_types
        assert "sql_injection_risk" in violation_types

    def test_check_regex_patterns_case_insensitive(self, checker):
        """Test that regex patterns are case-insensitive"""
        artifact = """
        PASSWORD = "secret123"
        API_KEY = "key_abc123"
        """

        violations = checker._check_regex_patterns(artifact)

        assert len(violations) > 0

    def test_artifact_section_context(self, checker):
        """Test that artifact section includes context"""
        artifact = """line 1
line 2
password = "secret"
line 4
line 5"""

        violations = checker._check_regex_patterns(artifact)

        assert len(violations) > 0
        # Check that context includes surrounding lines
        assert (
            "line 2" in violations[0]["artifact_section"]
            or "line 4" in violations[0]["artifact_section"]
        )
