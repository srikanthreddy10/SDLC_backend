"""
Tests for Review & Approval API endpoints
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from datetime import datetime
import json

from main import app
from database import get_db
from models import Feature, User, ArtifactVersion, StateEvent
from auth_routes import create_access_token


@pytest.fixture
def client():
    """Create test client"""
    return TestClient(app)


@pytest.fixture
def test_user(db: Session):
    """Create test user"""
    user = User(
        user_id="test-user-1",
        email="test@example.com",
        roles=["PM", "Architect"],
        is_active=True,
    )
    db.add(user)
    db.commit()
    return user


@pytest.fixture
def test_feature(db: Session, test_user: User):
    """Create test feature"""
    feature = Feature(
        feature_id="test-feature-1",
        name="Test Feature",
        description="A test feature",
        owner_id=test_user.user_id,
        current_phase=1,
        status="phase-1-in-progress",
    )
    db.add(feature)
    db.commit()
    return feature


@pytest.fixture
def test_artifact(db: Session, test_feature: Feature):
    """Create test artifact"""
    artifact = ArtifactVersion(
        feature_id=test_feature.feature_id,
        phase=1,
        artifact_content="# Requirements\n\nThis is a test requirement.",
        artifact_type="markdown",
        version_number=1,
    )
    db.add(artifact)
    db.commit()
    return artifact


@pytest.fixture
def auth_headers(test_user: User):
    """Create authorization headers"""
    token = create_access_token(test_user.user_id, test_user.email, test_user.roles)
    return {"Authorization": f"Bearer {token.access_token}"}


class TestGetPhaseArtifact:
    """Tests for GET /api/features/{feature_id}/phases/{phase}"""

    def test_get_phase_artifact_success(
        self,
        client: TestClient,
        test_feature: Feature,
        test_artifact: ArtifactVersion,
        auth_headers: dict,
    ):
        """Test successful artifact retrieval"""
        response = client.get(
            f"/api/features/{test_feature.feature_id}/phases/1",
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["feature_id"] == test_feature.feature_id
        assert data["phase"] == 1
        assert data["phase_name"] == "Requirements"
        assert data["artifact_type"] == "markdown"
        assert "# Requirements" in data["artifact_content"]

    def test_get_phase_artifact_not_found(
        self,
        client: TestClient,
        test_feature: Feature,
        auth_headers: dict,
    ):
        """Test artifact not found"""
        response = client.get(
            f"/api/features/{test_feature.feature_id}/phases/2",
            headers=auth_headers,
        )
        assert response.status_code == 404
        data = response.json()
        assert "not found" in data["message"].lower()

    def test_get_phase_artifact_feature_not_found(
        self,
        client: TestClient,
        auth_headers: dict,
    ):
        """Test feature not found"""
        response = client.get(
            "/api/features/nonexistent/phases/1",
            headers=auth_headers,
        )
        assert response.status_code == 404

    def test_get_phase_artifact_invalid_phase(
        self,
        client: TestClient,
        test_feature: Feature,
        auth_headers: dict,
    ):
        """Test invalid phase number"""
        response = client.get(
            f"/api/features/{test_feature.feature_id}/phases/8",
            headers=auth_headers,
        )
        assert response.status_code == 422  # Validation error

    def test_get_phase_artifact_unauthorized(
        self,
        client: TestClient,
        test_feature: Feature,
    ):
        """Test unauthorized access"""
        response = client.get(
            f"/api/features/{test_feature.feature_id}/phases/1",
        )
        assert response.status_code == 401


class TestApprovePhase:
    """Tests for POST /api/features/{feature_id}/phases/{phase}/approve"""

    def test_approve_phase_success(
        self,
        client: TestClient,
        test_feature: Feature,
        test_artifact: ArtifactVersion,
        auth_headers: dict,
        db: Session,
    ):
        """Test successful phase approval"""
        response = client.post(
            f"/api/features/{test_feature.feature_id}/phases/1/approve",
            headers=auth_headers,
            json={},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["feature_id"] == test_feature.feature_id
        assert data["phase"] == 1
        assert "approved" in data["message"].lower()
        assert data["next_phase"] == 2
        assert data["next_phase_name"] == "Architecture"

        # Verify feature status updated
        db.refresh(test_feature)
        assert test_feature.status == "phase-1-approved"

    def test_approve_phase_wrong_phase(
        self,
        client: TestClient,
        test_feature: Feature,
        auth_headers: dict,
    ):
        """Test approval of wrong phase"""
        response = client.post(
            f"/api/features/{test_feature.feature_id}/phases/2/approve",
            headers=auth_headers,
            json={},
        )
        assert response.status_code == 400
        data = response.json()
        assert "phase" in data["message"].lower()

    def test_approve_phase_feature_not_found(
        self,
        client: TestClient,
        auth_headers: dict,
    ):
        """Test approval of nonexistent feature"""
        response = client.post(
            "/api/features/nonexistent/phases/1/approve",
            headers=auth_headers,
            json={},
        )
        assert response.status_code == 404

    def test_approve_phase_unauthorized(
        self,
        client: TestClient,
        test_feature: Feature,
    ):
        """Test unauthorized approval"""
        response = client.post(
            f"/api/features/{test_feature.feature_id}/phases/1/approve",
            json={},
        )
        assert response.status_code == 401

    def test_approve_phase_forbidden(
        self,
        client: TestClient,
        test_feature: Feature,
        db: Session,
    ):
        """Test forbidden approval (different user)"""
        # Create another user
        other_user = User(
            user_id="other-user",
            email="other@example.com",
            roles=["PM"],
            is_active=True,
        )
        db.add(other_user)
        db.commit()

        token = create_access_token(other_user.user_id)
        headers = {"Authorization": f"Bearer {token}"}

        response = client.post(
            f"/api/features/{test_feature.feature_id}/phases/1/approve",
            headers=headers,
            json={},
        )
        assert response.status_code == 403


class TestRequestChange:
    """Tests for POST /api/features/{feature_id}/phases/{phase}/request-change"""

    def test_request_change_success(
        self,
        client: TestClient,
        test_feature: Feature,
        test_artifact: ArtifactVersion,
        auth_headers: dict,
        db: Session,
    ):
        """Test successful change request"""
        feedback = "Please add more details to the requirements"
        response = client.post(
            f"/api/features/{test_feature.feature_id}/phases/1/request-change",
            headers=auth_headers,
            json={"feedback": feedback},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["feature_id"] == test_feature.feature_id
        assert data["phase"] == 1
        assert "changes requested" in data["message"].lower()
        assert data["feedback"] == feedback

        # Verify state event recorded
        events = db.query(StateEvent).filter(
            StateEvent.feature_id == test_feature.feature_id,
            StateEvent.event_type == "rejected",
        ).all()
        assert len(events) > 0
        assert events[0].payload["feedback"] == feedback

    def test_request_change_empty_feedback(
        self,
        client: TestClient,
        test_feature: Feature,
        auth_headers: dict,
    ):
        """Test change request with empty feedback"""
        response = client.post(
            f"/api/features/{test_feature.feature_id}/phases/1/request-change",
            headers=auth_headers,
            json={"feedback": ""},
        )
        assert response.status_code == 400
        data = response.json()
        assert "feedback" in data["message"].lower()

    def test_request_change_feedback_too_long(
        self,
        client: TestClient,
        test_feature: Feature,
        auth_headers: dict,
    ):
        """Test change request with feedback exceeding limit"""
        feedback = "x" * 5001
        response = client.post(
            f"/api/features/{test_feature.feature_id}/phases/1/request-change",
            headers=auth_headers,
            json={"feedback": feedback},
        )
        assert response.status_code == 400
        data = response.json()
        assert "5000" in data["message"]

    def test_request_change_wrong_phase(
        self,
        client: TestClient,
        test_feature: Feature,
        auth_headers: dict,
    ):
        """Test change request for wrong phase"""
        response = client.post(
            f"/api/features/{test_feature.feature_id}/phases/2/request-change",
            headers=auth_headers,
            json={"feedback": "Please revise"},
        )
        assert response.status_code == 400
        data = response.json()
        assert "phase" in data["message"].lower()

    def test_request_change_feature_not_found(
        self,
        client: TestClient,
        auth_headers: dict,
    ):
        """Test change request for nonexistent feature"""
        response = client.post(
            "/api/features/nonexistent/phases/1/request-change",
            headers=auth_headers,
            json={"feedback": "Please revise"},
        )
        assert response.status_code == 404

    def test_request_change_unauthorized(
        self,
        client: TestClient,
        test_feature: Feature,
    ):
        """Test unauthorized change request"""
        response = client.post(
            f"/api/features/{test_feature.feature_id}/phases/1/request-change",
            json={"feedback": "Please revise"},
        )
        assert response.status_code == 401

    def test_request_change_forbidden(
        self,
        client: TestClient,
        test_feature: Feature,
        db: Session,
    ):
        """Test forbidden change request (different user)"""
        # Create another user
        other_user = User(
            user_id="other-user",
            email="other@example.com",
            roles=["PM"],
            is_active=True,
        )
        db.add(other_user)
        db.commit()

        token = create_access_token(other_user.user_id)
        headers = {"Authorization": f"Bearer {token}"}

        response = client.post(
            f"/api/features/{test_feature.feature_id}/phases/1/request-change",
            headers=headers,
            json={"feedback": "Please revise"},
        )
        assert response.status_code == 403


class TestPhaseTransitionFlow:
    """Integration tests for complete phase transition flow"""

    def test_complete_phase_flow(
        self,
        client: TestClient,
        test_feature: Feature,
        test_artifact: ArtifactVersion,
        auth_headers: dict,
        db: Session,
    ):
        """Test complete flow: get artifact -> approve -> verify status"""
        # Step 1: Get artifact
        response = client.get(
            f"/api/features/{test_feature.feature_id}/phases/1",
            headers=auth_headers,
        )
        assert response.status_code == 200
        artifact_data = response.json()
        assert artifact_data["phase"] == 1

        # Step 2: Approve phase
        response = client.post(
            f"/api/features/{test_feature.feature_id}/phases/1/approve",
            headers=auth_headers,
            json={},
        )
        assert response.status_code == 200
        approval_data = response.json()
        assert approval_data["next_phase"] == 2

        # Step 3: Verify feature status
        db.refresh(test_feature)
        assert test_feature.status == "phase-1-approved"
        assert test_feature.current_phase == 1

    def test_request_change_flow(
        self,
        client: TestClient,
        test_feature: Feature,
        test_artifact: ArtifactVersion,
        auth_headers: dict,
        db: Session,
    ):
        """Test flow: get artifact -> request change -> verify status"""
        # Step 1: Get artifact
        response = client.get(
            f"/api/features/{test_feature.feature_id}/phases/1",
            headers=auth_headers,
        )
        assert response.status_code == 200

        # Step 2: Request changes
        feedback = "Add more security considerations"
        response = client.post(
            f"/api/features/{test_feature.feature_id}/phases/1/request-change",
            headers=auth_headers,
            json={"feedback": feedback},
        )
        assert response.status_code == 200
        change_data = response.json()
        assert change_data["feedback"] == feedback

        # Step 3: Verify feature status unchanged
        db.refresh(test_feature)
        assert test_feature.status == "phase-1-in-progress"
        assert test_feature.current_phase == 1

        # Step 4: Verify rejection event recorded
        events = db.query(StateEvent).filter(
            StateEvent.feature_id == test_feature.feature_id,
            StateEvent.event_type == "rejected",
        ).all()
        assert len(events) > 0
