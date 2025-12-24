"""
Tests for n8n client
"""

import pytest
from unittest.mock import patch, MagicMock
from n8n_client import N8nClient, get_n8n_client, init_n8n


class TestN8nClient:
    """Test cases for N8nClient"""

    @pytest.fixture
    def client(self):
        """Create n8n client instance"""
        return N8nClient()

    def test_trigger_feature_creation_webhook_success(self, client):
        """Test successful feature creation webhook trigger"""
        with patch("httpx.Client.post") as mock_post:
            # Mock successful response
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "status": "ok",
                "message": "Webhook triggered",
                "feature_id": "test-feature-id",
            }
            mock_post.return_value = mock_response

            result = client.trigger_feature_creation_webhook(
                feature_id="test-feature-id",
                feature_name="Test Feature",
                feature_description="Test description",
                context={"key": "value"},
            )

            assert result["status"] == "ok"
            assert result["feature_id"] == "test-feature-id"
            mock_post.assert_called_once()

    def test_trigger_feature_creation_webhook_failure(self, client):
        """Test feature creation webhook trigger failure"""
        with patch("httpx.Client.post") as mock_post:
            # Mock failed response
            mock_response = MagicMock()
            mock_response.status_code = 500
            mock_response.raise_for_status.side_effect = Exception("Server error")
            mock_post.return_value = mock_response

            with pytest.raises(Exception):
                client.trigger_feature_creation_webhook(
                    feature_id="test-feature-id",
                    feature_name="Test Feature",
                    feature_description="Test description",
                )

    def test_trigger_phase_approval_webhook_success(self, client):
        """Test successful phase approval webhook trigger"""
        with patch("httpx.Client.post") as mock_post:
            # Mock successful response
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "status": "ok",
                "message": "Approval webhook triggered",
                "feature_id": "test-feature-id",
                "phase": 1,
            }
            mock_post.return_value = mock_response

            result = client.trigger_phase_approval_webhook(
                feature_id="test-feature-id",
                phase=1,
                approved_by="user-123",
                notes="Looks good",
            )

            assert result["status"] == "ok"
            assert result["phase"] == 1
            mock_post.assert_called_once()

    def test_trigger_phase_rejection_webhook_success(self, client):
        """Test successful phase rejection webhook trigger"""
        with patch("httpx.Client.post") as mock_post:
            # Mock successful response
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "status": "ok",
                "message": "Rejection webhook triggered",
                "feature_id": "test-feature-id",
                "phase": 1,
            }
            mock_post.return_value = mock_response

            result = client.trigger_phase_rejection_webhook(
                feature_id="test-feature-id",
                phase=1,
                rejected_by="user-123",
                reason="Needs more details",
            )

            assert result["status"] == "ok"
            assert result["phase"] == 1
            mock_post.assert_called_once()

    def test_test_webhook_connectivity_success(self, client):
        """Test successful webhook connectivity test"""
        with patch("httpx.Client.get") as mock_get:
            # Mock successful response
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_get.return_value = mock_response

            result = client.test_webhook_connectivity()

            assert result is True
            mock_get.assert_called_once()

    def test_test_webhook_connectivity_failure(self, client):
        """Test failed webhook connectivity test"""
        with patch("httpx.Client.get") as mock_get:
            # Mock failed response
            mock_response = MagicMock()
            mock_response.status_code = 500
            mock_get.return_value = mock_response

            result = client.test_webhook_connectivity()

            assert result is False

    def test_test_webhook_connectivity_exception(self, client):
        """Test webhook connectivity test with exception"""
        with patch("httpx.Client.get") as mock_get:
            # Mock exception
            mock_get.side_effect = Exception("Connection error")

            result = client.test_webhook_connectivity()

            assert result is False

    def test_get_n8n_client_singleton(self):
        """Test that get_n8n_client returns singleton instance"""
        client1 = get_n8n_client()
        client2 = get_n8n_client()

        assert client1 is client2

    def test_init_n8n_success(self):
        """Test successful n8n initialization"""
        with patch("n8n_client.N8nClient.test_webhook_connectivity") as mock_test:
            mock_test.return_value = True

            result = init_n8n()

            assert result is True

    def test_init_n8n_failure(self):
        """Test failed n8n initialization"""
        with patch("n8n_client.N8nClient.test_webhook_connectivity") as mock_test:
            mock_test.return_value = False

            result = init_n8n()

            assert result is False

    def test_trigger_feature_creation_webhook_with_empty_context(self, client):
        """Test feature creation webhook with empty context"""
        with patch("httpx.Client.post") as mock_post:
            # Mock successful response
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "status": "ok",
                "feature_id": "test-feature-id",
            }
            mock_post.return_value = mock_response

            result = client.trigger_feature_creation_webhook(
                feature_id="test-feature-id",
                feature_name="Test Feature",
                feature_description="Test description",
            )

            assert result["status"] == "ok"
            # Verify context was set to empty dict
            call_args = mock_post.call_args
            assert call_args[1]["json"]["context"] == {}

    def test_trigger_phase_approval_webhook_with_empty_notes(self, client):
        """Test phase approval webhook with empty notes"""
        with patch("httpx.Client.post") as mock_post:
            # Mock successful response
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "status": "ok",
                "feature_id": "test-feature-id",
            }
            mock_post.return_value = mock_response

            result = client.trigger_phase_approval_webhook(
                feature_id="test-feature-id",
                phase=1,
                approved_by="user-123",
            )

            assert result["status"] == "ok"
            # Verify notes was set to empty string
            call_args = mock_post.call_args
            assert call_args[1]["json"]["notes"] == ""
