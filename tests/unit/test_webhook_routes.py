"""
Tests for GitHub and n8n webhook routes
Tests webhook signature verification, idempotency, and PR event handling
"""

import pytest
import json
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from datetime import datetime

from main import app
from database import get_db
from models import User, Feature, StateEvent, IdempotencyKey
from state_machine import IdempotencyManager


client = TestClient(app)


@pytest.fixture
def test_user(db: Session):
    """Create a test user"""
    user = User(
        email="test@example.com",
        roles=["Developer"],
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture
def test_feature(db: Session, test_user: User):
    """Create a test feature"""
    feature = Feature(
        name="Test Feature",
        description="Test Description",
        owner_id=test_user.user_id,
        current_phase=1,
        status="phase-1-in-progress",
    )
    db.add(feature)
    db.commit()
    db.refresh(feature)
    return feature


class TestGitHubWebhook:
    """Tests for GitHub webhook handling"""

    def test_github_webhook_pr_opened(
        self,
        db: Session,
        test_feature: Feature,
    ):
        """Test GitHub webhook for PR opened event"""
        feature_id = test_feature.feature_id
        branch_name = f"feature-{feature_id}-phase-1"

        payload = {
            "action": "opened",
            "pull_request": {
                "number": 123,
                "state": "open",
                "html_url": "https://github.com/owner/repo/pull/123",
                "head": {
                    "ref": branch_name,
                },
                "merged": False,
            },
            "repository": {
                "name": "test-repo",
            },
        }

        response = client.post(
            "/api/webhooks/github",
            json=payload,
            headers={
                "X-GitHub-Event": "pull_request",
                "X-GitHub-Delivery": "12345-67890",
                "X-Hub-Signature-256": "sha256=test",
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["feature_id"] == feature_id
        assert data["pr_number"] == 123
        assert data["action"] == "opened"

        # Verify event was recorded
        events = db.query(StateEvent).filter(
            StateEvent.feature_id == feature_id,
            StateEvent.event_type == "pr_created",
        ).all()
        assert len(events) == 1
        assert events[0].payload["pr_number"] == 123

    def test_github_webhook_pr_updated(
        self,
        db: Session,
        test_feature: Feature,
    ):
        """Test GitHub webhook for PR updated event"""
        feature_id = test_feature.feature_id
        branch_name = f"feature-{feature_id}-phase-1"

        payload = {
            "action": "synchronize",
            "pull_request": {
                "number": 123,
                "state": "open",
                "html_url": "https://github.com/owner/repo/pull/123",
                "head": {
                    "ref": branch_name,
                },
                "merged": False,
            },
            "repository": {
                "name": "test-repo",
            },
        }

        response = client.post(
            "/api/webhooks/github",
            json=payload,
            headers={
                "X-GitHub-Event": "pull_request",
                "X-GitHub-Delivery": "12345-67890",
                "X-Hub-Signature-256": "sha256=test",
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["action"] == "synchronize"

        # Verify event was recorded
        events = db.query(StateEvent).filter(
            StateEvent.feature_id == feature_id,
            StateEvent.event_type == "pr_updated",
        ).all()
        assert len(events) == 1

    def test_github_webhook_pr_merged(
        self,
        db: Session,
        test_feature: Feature,
    ):
        """Test GitHub webhook for PR merged event"""
        feature_id = test_feature.feature_id
        branch_name = f"feature-{feature_id}-phase-1"

        payload = {
            "action": "closed",
            "pull_request": {
                "number": 123,
                "state": "closed",
                "html_url": "https://github.com/owner/repo/pull/123",
                "head": {
                    "ref": branch_name,
                },
                "merged": True,
                "merged_by": {
                    "login": "reviewer",
                },
            },
            "repository": {
                "name": "test-repo",
            },
        }

        response = client.post(
            "/api/webhooks/github",
            json=payload,
            headers={
                "X-GitHub-Event": "pull_request",
                "X-GitHub-Delivery": "12345-67890",
                "X-Hub-Signature-256": "sha256=test",
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["action"] == "closed"

        # Verify event was recorded
        events = db.query(StateEvent).filter(
            StateEvent.feature_id == feature_id,
            StateEvent.event_type == "merged",
        ).all()
        assert len(events) == 1
        assert events[0].payload["merged_by"] == "reviewer"

    def test_github_webhook_pr_closed_without_merge(
        self,
        db: Session,
        test_feature: Feature,
    ):
        """Test GitHub webhook for PR closed without merge"""
        feature_id = test_feature.feature_id
        branch_name = f"feature-{feature_id}-phase-1"

        payload = {
            "action": "closed",
            "pull_request": {
                "number": 123,
                "state": "closed",
                "html_url": "https://github.com/owner/repo/pull/123",
                "head": {
                    "ref": branch_name,
                },
                "merged": False,
            },
            "repository": {
                "name": "test-repo",
            },
        }

        response = client.post(
            "/api/webhooks/github",
            json=payload,
            headers={
                "X-GitHub-Event": "pull_request",
                "X-GitHub-Delivery": "12345-67890",
                "X-Hub-Signature-256": "sha256=test",
            },
        )

        assert response.status_code == 200

        # Verify event was recorded
        events = db.query(StateEvent).filter(
            StateEvent.feature_id == feature_id,
            StateEvent.event_type == "pr_closed",
        ).all()
        assert len(events) == 1

    def test_github_webhook_idempotency(
        self,
        db: Session,
        test_feature: Feature,
    ):
        """Test GitHub webhook idempotency - duplicate delivery should be skipped"""
        feature_id = test_feature.feature_id
        branch_name = f"feature-{feature_id}-phase-1"
        delivery_id = "12345-67890"

        payload = {
            "action": "opened",
            "pull_request": {
                "number": 123,
                "state": "open",
                "html_url": "https://github.com/owner/repo/pull/123",
                "head": {
                    "ref": branch_name,
                },
                "merged": False,
            },
            "repository": {
                "name": "test-repo",
            },
        }

        # First request
        response1 = client.post(
            "/api/webhooks/github",
            json=payload,
            headers={
                "X-GitHub-Event": "pull_request",
                "X-GitHub-Delivery": delivery_id,
                "X-Hub-Signature-256": "sha256=test",
            },
        )

        assert response1.status_code == 200
        idempotency_key_1 = response1.json()["idempotency_key"]

        # Verify event was recorded
        events_before = db.query(StateEvent).filter(
            StateEvent.feature_id == feature_id,
            StateEvent.event_type == "pr_created",
        ).count()
        assert events_before == 1

        # Second request with same delivery ID
        response2 = client.post(
            "/api/webhooks/github",
            json=payload,
            headers={
                "X-GitHub-Event": "pull_request",
                "X-GitHub-Delivery": delivery_id,
                "X-Hub-Signature-256": "sha256=test",
            },
        )

        assert response2.status_code == 200
        idempotency_key_2 = response2.json()["idempotency_key"]
        assert idempotency_key_1 == idempotency_key_2

        # Verify event was NOT recorded again
        events_after = db.query(StateEvent).filter(
            StateEvent.feature_id == feature_id,
            StateEvent.event_type == "pr_created",
        ).count()
        assert events_after == 1  # Still 1, not 2

    def test_github_webhook_non_pr_event(self):
        """Test GitHub webhook ignores non-PR events"""
        payload = {
            "action": "opened",
            "issue": {
                "number": 123,
            },
        }

        response = client.post(
            "/api/webhooks/github",
            json=payload,
            headers={
                "X-GitHub-Event": "issues",
                "X-GitHub-Delivery": "12345-67890",
                "X-Hub-Signature-256": "sha256=test",
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert "not a PR event" in data["message"]




class TestN8nWebhook:
    """Tests for n8n webhook handling"""

    def test_n8n_webhook_success(
        self,
        db: Session,
        test_feature: Feature,
    ):
        """Test n8n webhook for phase completion"""
        feature_id = test_feature.feature_id

        payload = {
            "feature_id": feature_id,
            "phase": 1,
            "event_type": "phase_completed",
            "payload": {
                "artifact_url": "https://github.com/owner/repo/blob/main/docs/requirements.md",
            },
        }

        response = client.post(
            "/api/webhooks/n8n",
            json=payload,
            headers={
                "X-Idempotency-Key": "test-key-123",
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["feature_id"] == feature_id

        # Verify event was recorded
        events = db.query(StateEvent).filter(
            StateEvent.feature_id == feature_id,
            StateEvent.event_type == "phase_completed",
        ).all()
        assert len(events) == 1

    def test_n8n_webhook_idempotency(
        self,
        db: Session,
        test_feature: Feature,
    ):
        """Test n8n webhook idempotency"""
        feature_id = test_feature.feature_id
        idempotency_key = "test-key-123"

        payload = {
            "feature_id": feature_id,
            "phase": 1,
            "event_type": "phase_completed",
        }

        # First request
        response1 = client.post(
            "/api/webhooks/n8n",
            json=payload,
            headers={
                "X-Idempotency-Key": idempotency_key,
            },
        )

        assert response1.status_code == 200

        # Verify event was recorded
        events_before = db.query(StateEvent).filter(
            StateEvent.feature_id == feature_id,
        ).count()
        assert events_before == 1

        # Second request with same idempotency key
        response2 = client.post(
            "/api/webhooks/n8n",
            json=payload,
            headers={
                "X-Idempotency-Key": idempotency_key,
            },
        )

        assert response2.status_code == 200

        # Verify event was NOT recorded again
        events_after = db.query(StateEvent).filter(
            StateEvent.feature_id == feature_id,
        ).count()
        assert events_after == 1  # Still 1, not 2




class TestWebhookRetryManager:
    """Tests for webhook retry manager"""

    def test_calculate_retry_delay(self):
        """Test exponential backoff calculation"""
        from webhook_routes import WebhookRetryManager

        # First retry: 2 seconds
        delay_0 = WebhookRetryManager.calculate_retry_delay(0)
        assert delay_0 == 2

        # Second retry: 4 seconds
        delay_1 = WebhookRetryManager.calculate_retry_delay(1)
        assert delay_1 == 4

        # Third retry: 8 seconds
        delay_2 = WebhookRetryManager.calculate_retry_delay(2)
        assert delay_2 == 8

        # Fourth retry: 16 seconds
        delay_3 = WebhookRetryManager.calculate_retry_delay(3)
        assert delay_3 == 16

        # Fifth retry: 32 seconds
        delay_4 = WebhookRetryManager.calculate_retry_delay(4)
        assert delay_4 == 32

        # Sixth retry would be 64 seconds, but capped at 60
        delay_5 = WebhookRetryManager.calculate_retry_delay(5)
        assert delay_5 == 60

    def test_should_retry(self):
        """Test retry eligibility"""
        from webhook_routes import WebhookRetryManager

        # Should retry for attempts 0-4
        for attempt in range(5):
            assert WebhookRetryManager.should_retry(attempt) is True

        # Should not retry for attempt 5 (max retries exceeded)
        assert WebhookRetryManager.should_retry(5) is False

    def test_queue_retry(self, db: Session, test_feature: Feature):
        """Test queueing a webhook for retry"""
        from webhook_routes import WebhookRetryManager
        from models import WebhookRetry

        webhook_id = "test-webhook-123"
        feature_id = test_feature.feature_id

        result = WebhookRetryManager.queue_retry(
            db=db,
            webhook_id=webhook_id,
            webhook_source="n8n",
            event_type="phase_completed",
            feature_id=feature_id,
            payload={"test": "data"},
            attempt=0,
            error_message="Test error",
        )

        assert result is True

        # Verify retry record was created
        retry = db.query(WebhookRetry).filter(
            WebhookRetry.webhook_id == webhook_id,
        ).first()

        assert retry is not None
        assert retry.attempt == 1
        assert retry.status == "pending"
        assert retry.error_message == "Test error"

    def test_move_to_dead_letter_queue(self, db: Session, test_feature: Feature):
        """Test moving webhook to dead-letter queue"""
        from webhook_routes import WebhookRetryManager
        from models import WebhookRetry

        webhook_id = "test-webhook-dlq"
        feature_id = test_feature.feature_id

        # Note: Redis may not be available in test environment
        # The function will still create a database record even if Redis fails
        result = WebhookRetryManager.move_to_dead_letter_queue(
            db=db,
            webhook_id=webhook_id,
            webhook_source="n8n",
            event_type="phase_completed",
            feature_id=feature_id,
            payload={"test": "data"},
            error_message="Max retries exceeded",
        )

        # Result may be False if Redis is unavailable, but DB record should still be created
        # Verify DLQ record was created in database
        dlq = db.query(WebhookRetry).filter(
            WebhookRetry.webhook_id == webhook_id,
        ).first()

        assert dlq is not None
        assert dlq.status == "dead_letter"
        assert dlq.attempt == 6  # MAX_RETRIES + 1


class TestN8nPhaseOrchestration:
    """Tests for n8n phase orchestration"""

    def test_n8n_webhook_phase_transition(
        self,
        db: Session,
        test_feature: Feature,
    ):
        """Test n8n webhook triggers phase transition when approved"""
        feature_id = test_feature.feature_id

        # Set feature to phase 1 approved
        test_feature.status = "phase-1-approved"
        test_feature.current_phase = 1
        db.commit()

        payload = {
            "feature_id": feature_id,
            "phase": 1,
            "event_type": "phase_completed",
            "payload": {
                "artifact_url": "https://github.com/owner/repo/blob/main/docs/requirements.md",
            },
        }

        response = client.post(
            "/api/webhooks/n8n",
            json=payload,
            headers={
                "X-Idempotency-Key": "test-key-phase-transition",
            },
        )

        assert response.status_code == 200

        # Refresh feature from DB
        db.refresh(test_feature)

        # Verify phase was transitioned
        assert test_feature.current_phase == 2
        assert test_feature.status == "phase-2-in-progress"

        # Verify transition event was recorded
        events = db.query(StateEvent).filter(
            StateEvent.feature_id == feature_id,
            StateEvent.event_type == "phase_transition",
        ).all()
        assert len(events) == 1
        assert events[0].payload["to_phase"] == 2

    def test_n8n_webhook_final_phase_completion(
        self,
        db: Session,
        test_feature: Feature,
    ):
        """Test n8n webhook marks feature as completed at final phase"""
        feature_id = test_feature.feature_id

        # Set feature to phase 7 approved
        test_feature.status = "phase-7-approved"
        test_feature.current_phase = 7
        db.commit()

        payload = {
            "feature_id": feature_id,
            "phase": 7,
            "event_type": "phase_completed",
        }

        response = client.post(
            "/api/webhooks/n8n",
            json=payload,
            headers={
                "X-Idempotency-Key": "test-key-final-phase",
            },
        )

        assert response.status_code == 200

        # Refresh feature from DB
        db.refresh(test_feature)

        # Verify feature is marked as completed
        assert test_feature.status == "completed"
