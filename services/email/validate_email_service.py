"""
Validation script for email service implementation
Tests basic functionality without external dependencies
"""

import sys
import asyncio
from services.email.email_service import (
    EmailTemplate,
    EmailTemplateManager,
    EmailNotificationService,
    template_manager,
)


def test_email_template():
    """Test email template rendering"""
    print("Testing EmailTemplate...")
    
    template = EmailTemplate(
        subject="Hello {{name}}",
        body="Welcome {{name}}, your email is {{email}}",
    )
    
    variables = {"name": "John", "email": "john@example.com"}
    subject, body, html_body = template.render(variables)
    
    assert subject == "Hello John", f"Expected 'Hello John', got '{subject}'"
    assert "john@example.com" in body, f"Email not found in body: {body}"
    assert "john@example.com" in html_body, f"Email not found in HTML: {html_body}"
    
    print("✓ EmailTemplate tests passed")


def test_template_manager():
    """Test template manager"""
    print("Testing EmailTemplateManager...")
    
    manager = EmailTemplateManager()
    
    # Check default templates exist
    assert len(manager.templates) > 0, "No default templates found"
    assert "pr_created" in manager.templates, "pr_created template not found"
    assert "phase_approved" in manager.templates, "phase_approved template not found"
    
    # Test getting template
    template = manager.get_template("pr_created")
    assert template is not None, "Failed to get pr_created template"
    
    # Test nonexistent template
    template = manager.get_template("nonexistent")
    assert template is None, "Should return None for nonexistent template"
    
    # Test adding custom template
    custom = EmailTemplate("Custom", "Custom body")
    manager.add_template("custom", custom)
    assert manager.get_template("custom") == custom, "Failed to add custom template"
    
    print("✓ EmailTemplateManager tests passed")


def test_email_service_initialization():
    """Test email service initialization"""
    print("Testing EmailNotificationService initialization...")
    
    service = EmailNotificationService()
    
    assert service.max_retries == 3, f"Expected max_retries=3, got {service.max_retries}"
    assert service.retry_delays == [2, 4, 8], f"Unexpected retry_delays: {service.retry_delays}"
    assert service.queue is not None, "Queue not initialized"
    
    print("✓ EmailNotificationService initialization tests passed")


def test_queue_stats():
    """Test queue statistics"""
    print("Testing queue statistics...")
    
    service = EmailNotificationService()
    stats = service.get_queue_stats()
    
    assert "queued" in stats, "Missing 'queued' in stats"
    assert "processing" in stats, "Missing 'processing' in stats"
    assert "completed" in stats, "Missing 'completed' in stats"
    assert isinstance(stats["queued"], int), "queued should be int"
    assert isinstance(stats["processing"], int), "processing should be int"
    assert isinstance(stats["completed"], int), "completed should be int"
    
    print(f"✓ Queue stats: {stats}")


async def test_send_notification():
    """Test send_notification method"""
    print("Testing send_notification...")
    
    service = EmailNotificationService()
    
    try:
        task_id = await service.send_notification(
            to_address="test@example.com",
            event_type="pr_created",
            variables={
                "feature_name": "Test Feature",
                "phase_name": "Requirements",
                "reviewer_name": "John",
                "pr_link": "https://github.com/test/pr/1",
                "artifact_summary": "Test summary",
                "feature_link": "https://app.example.com/features/123",
            },
        )
        
        assert task_id is not None, "Task ID should not be None"
        assert len(task_id) > 0, "Task ID should not be empty"
        
        print(f"✓ Notification queued with task ID: {task_id}")
    except Exception as e:
        print(f"✗ Failed to send notification: {e}")
        raise


async def test_invalid_event_type():
    """Test send_notification with invalid event type"""
    print("Testing invalid event type handling...")
    
    service = EmailNotificationService()
    
    try:
        await service.send_notification(
            to_address="test@example.com",
            event_type="invalid_event",
            variables={},
        )
        print("✗ Should have raised ValueError for invalid event type")
        sys.exit(1)
    except ValueError as e:
        print(f"✓ Correctly raised ValueError: {e}")


def test_template_variables():
    """Test that all default templates have required variables"""
    print("Testing template variables...")
    
    manager = EmailTemplateManager()
    
    for event_type, template in manager.templates.items():
        # Check for feature_name and feature_link
        has_feature_name = "{{feature_name}}" in template.subject or "{{feature_name}}" in template.body
        has_feature_link = "{{feature_link}}" in template.body
        
        assert has_feature_name, f"{event_type} missing {{{{feature_name}}}}"
        assert has_feature_link, f"{event_type} missing {{{{feature_link}}}}"
    
    print(f"✓ All {len(manager.templates)} templates have required variables")


async def main():
    """Run all validation tests"""
    print("=" * 60)
    print("Email Service Validation Tests")
    print("=" * 60)
    
    try:
        # Synchronous tests
        test_email_template()
        test_template_manager()
        test_email_service_initialization()
        test_queue_stats()
        test_template_variables()
        
        # Async tests
        await test_send_notification()
        await test_invalid_event_type()
        
        print("\n" + "=" * 60)
        print("✓ All validation tests passed!")
        print("=" * 60)
        return 0
    except Exception as e:
        print(f"\n✗ Validation failed: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
