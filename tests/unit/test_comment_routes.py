"""
Tests for Comment Thread API routes
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from datetime import datetime

from main import app
from database import get_db
from models import User, Feature, Comment
from auth_routes import create_access_token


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
        status="initialized",
    )
    db.add(feature)
    db.commit()
    db.refresh(feature)
    return feature


@pytest.fixture
def auth_headers(test_user: User):
    """Create authorization headers"""
    token_response = create_access_token(test_user.user_id, test_user.email, test_user.roles)
    return {"Authorization": f"Bearer {token_response.access_token}"}


def test_create_comment_success(
    db: Session,
    test_feature: Feature,
    auth_headers: dict,
):
    """Test successful comment creation"""
    feature_id = test_feature.feature_id
    response = client.post(
        f"/api/features/{feature_id}/phases/1/comments",
        json={"content": "This is a test comment"},
        headers=auth_headers,
    )

    assert response.status_code == 201
    data = response.json()
    assert data["content"] == "This is a test comment"
    assert data["phase"] == 1
    assert data["feature_id"] == feature_id


def test_create_comment_empty_content(
    db: Session,
    test_feature: Feature,
    auth_headers: dict,
):
    """Test comment creation with empty content"""
    feature_id = test_feature.feature_id
    response = client.post(
        f"/api/features/{feature_id}/phases/1/comments",
        json={"content": ""},
        headers=auth_headers,
    )

    assert response.status_code == 400
    data = response.json()
    assert "Comment content is required" in data["message"]


def test_create_comment_too_long(
    db: Session,
    test_feature: Feature,
    auth_headers: dict,
):
    """Test comment creation with content too long"""
    feature_id = test_feature.feature_id
    long_content = "x" * 5001
    response = client.post(
        f"/api/features/{feature_id}/phases/1/comments",
        json={"content": long_content},
        headers=auth_headers,
    )

    assert response.status_code == 400
    data = response.json()
    assert "5000 characters" in data["message"]


def test_create_comment_feature_not_found(
    auth_headers: dict,
):
    """Test comment creation on non-existent feature"""
    response = client.post(
        "/api/features/nonexistent/phases/1/comments",
        json={"content": "Test comment"},
        headers=auth_headers,
    )

    assert response.status_code == 404
    data = response.json()
    assert "Feature not found" in data["message"]


def test_get_comments_success(
    db: Session,
    test_feature: Feature,
    test_user: User,
    auth_headers: dict,
):
    """Test successful comment retrieval"""
    feature_id = test_feature.feature_id
    user_id = test_user.user_id
    # Create test comments
    for i in range(3):
        comment = Comment(
            feature_id=feature_id,
            phase=1,
            user_id=user_id,
            content=f"Test comment {i+1}",
        )
        db.add(comment)
    db.commit()

    response = client.get(
        f"/api/features/{feature_id}/phases/1/comments",
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 3
    assert len(data["comments"]) == 3
    assert data["comments"][0]["content"] == "Test comment 1"


def test_get_comments_pagination(
    db: Session,
    test_feature: Feature,
    test_user: User,
    auth_headers: dict,
):
    """Test comment retrieval with pagination"""
    feature_id = test_feature.feature_id
    user_id = test_user.user_id
    # Create 25 test comments
    for i in range(25):
        comment = Comment(
            feature_id=feature_id,
            phase=1,
            user_id=user_id,
            content=f"Test comment {i+1}",
        )
        db.add(comment)
    db.commit()

    # Get first page
    response = client.get(
        f"/api/features/{feature_id}/phases/1/comments?page=1&page_size=10",
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 25
    assert len(data["comments"]) == 10
    assert data["page"] == 1
    assert data["total_pages"] == 3

    # Get second page
    response = client.get(
        f"/api/features/{feature_id}/phases/1/comments?page=2&page_size=10",
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert len(data["comments"]) == 10
    assert data["page"] == 2


def test_get_comments_feature_not_found(
    auth_headers: dict,
):
    """Test comment retrieval on non-existent feature"""
    response = client.get(
        "/api/features/nonexistent/phases/1/comments",
        headers=auth_headers,
    )

    assert response.status_code == 404
    data = response.json()
    assert "Feature not found" in data["message"]


def test_get_comments_forbidden(
    db: Session,
    test_feature: Feature,
    auth_headers: dict,
):
    """Test comment retrieval without access"""
    # Create another user
    other_user = User(
        email="other@example.com",
        roles=["Developer"],
        is_active=True,
    )
    db.add(other_user)
    db.commit()

    # Create feature owned by other user
    other_feature = Feature(
        name="Other Feature",
        description="Other Description",
        owner_id=other_user.user_id,
        current_phase=1,
        status="initialized",
    )
    db.add(other_feature)
    db.commit()

    other_feature_id = other_feature.feature_id
    response = client.get(
        f"/api/features/{other_feature_id}/phases/1/comments",
        headers=auth_headers,
    )

    assert response.status_code == 403
    data = response.json()
    assert "permission" in data["message"].lower()


def test_get_comments_empty(
    db: Session,
    test_feature: Feature,
    auth_headers: dict,
):
    """Test comment retrieval with no comments"""
    feature_id = test_feature.feature_id
    response = client.get(
        f"/api/features/{feature_id}/phases/1/comments",
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 0
    assert len(data["comments"]) == 0
