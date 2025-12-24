#!/usr/bin/env python
"""Test persistence logic without database - verify code structure."""

import sys
import os

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["LLM_PROVIDER"] = "openai"
os.environ["OPENAI_API_KEY"] = "test-key"

sys.path.insert(0, os.path.dirname(__file__))

from unittest.mock import MagicMock, patch
from uuid import uuid4

def test_persistence_service_commits_on_success():
    """Test that PersistenceService calls commit on success"""
    print("\n" + "="*70)
    print("TEST: PersistenceService commits on success")
    print("="*70)
    
    try:
        from services.user_stories.persistence_service import PersistenceService
        
        # Create mock database session
        mock_db = MagicMock()
        mock_db.commit = MagicMock()
        mock_db.rollback = MagicMock()
        
        # Create mock repository
        with patch('services.user_stories.persistence_service.UserStoryRepository') as MockRepo:
            mock_repo_instance = MagicMock()
            MockRepo.return_value = mock_repo_instance
            
            # Mock the save_generation_result to return valid records
            from unittest.mock import MagicMock as MM
            mock_feedback = MM()
            mock_feedback.id = uuid4()
            mock_quality = MM()
            mock_quality.id = uuid4()
            mock_repo_instance.save_generation_result.return_value = (mock_feedback, mock_quality)
            
            # Create service and call store_generation_result
            service = PersistenceService(mock_db)
            result = service.store_generation_result(
                requirement_text="Test requirement",
                user_story="As a user, I want to test",
                quality_scores={
                    "ears_compliance_score": 0.8,
                    "semantic_coherence_score": 0.9,
                    "specificity_score": 0.7,
                    "completeness_score": 0.8,
                    "confidence_score": 0.85,
                    "overall_quality_score": 0.8,
                },
                user_id=uuid4(),
                domain="auth",
                complexity="simple",
                requirement_type="feature",
                model_version="gpt-4",
            )
            
            # Verify commit was called
            assert mock_db.commit.called, "commit() was not called"
            assert not mock_db.rollback.called, "rollback() should not be called on success"
            
            print("✅ commit() was called on success")
            print("✅ rollback() was NOT called")
            print("✅ PASSED: PersistenceService correctly commits on success")
            return True
            
    except Exception as e:
        print(f"❌ FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_persistence_service_rollsback_on_error():
    """Test that PersistenceService calls rollback on error"""
    print("\n" + "="*70)
    print("TEST: PersistenceService rollsback on error")
    print("="*70)
    
    try:
        from services.user_stories.persistence_service import PersistenceService
        
        # Create mock database session
        mock_db = MagicMock()
        mock_db.commit = MagicMock()
        mock_db.rollback = MagicMock()
        
        # Create mock repository that raises an error
        with patch('services.user_stories.persistence_service.UserStoryRepository') as MockRepo:
            mock_repo_instance = MagicMock()
            MockRepo.return_value = mock_repo_instance
            
            # Make save_generation_result raise an exception
            mock_repo_instance.save_generation_result.side_effect = Exception("Database error")
            
            # Create service and call store_generation_result
            service = PersistenceService(mock_db)
            
            try:
                result = service.store_generation_result(
                    requirement_text="Test requirement",
                    user_story="As a user, I want to test",
                    quality_scores={
                        "ears_compliance_score": 0.8,
                        "semantic_coherence_score": 0.9,
                        "specificity_score": 0.7,
                        "completeness_score": 0.8,
                        "confidence_score": 0.85,
                        "overall_quality_score": 0.8,
                    },
                    user_id=uuid4(),
                    domain="auth",
                    complexity="simple",
                    requirement_type="feature",
                    model_version="gpt-4",
                )
                print("❌ FAILED: Should have raised an exception")
                return False
            except Exception as e:
                # Verify rollback was called
                assert mock_db.rollback.called, "rollback() was not called"
                assert not mock_db.commit.called, "commit() should not be called on error"
                
                print("✅ rollback() was called on error")
                print("✅ commit() was NOT called")
                print("✅ PASSED: PersistenceService correctly rollsback on error")
                return True
            
    except Exception as e:
        print(f"❌ FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_generation_service_has_validate_input():
    """Test that UserStoryGenerationService has _validate_input method"""
    print("\n" + "="*70)
    print("TEST: UserStoryGenerationService has _validate_input method")
    print("="*70)
    
    try:
        from services.user_stories.user_story_generation_service import UserStoryGenerationService
        
        # Create service with mocked dependencies
        with patch('services.user_stories.user_story_generation_service.LLMChainService'):
            with patch('services.user_stories.user_story_generation_service.QualityScoringService'):
                with patch('services.user_stories.user_story_generation_service.InputValidatorService'):
                    with patch('services.user_stories.user_story_generation_service.MetadataService'):
                        with patch('services.user_stories.user_story_generation_service.MLFlowTrackingService'):
                            service = UserStoryGenerationService()
                            
                            # Check method exists
                            assert hasattr(service, '_validate_input'), "_validate_input method not found"
                            assert callable(getattr(service, '_validate_input')), "_validate_input is not callable"
                            
                            print("✅ _validate_input method exists")
                            print("✅ _validate_input is callable")
                            print("✅ PASSED: UserStoryGenerationService has _validate_input method")
                            return True
            
    except Exception as e:
        print(f"❌ FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_generation_service_catches_persistence_errors():
    """Test that UserStoryGenerationService catches persistence errors"""
    print("\n" + "="*70)
    print("TEST: UserStoryGenerationService catches persistence errors")
    print("="*70)
    
    try:
        from services.user_stories.user_story_generation_service import UserStoryGenerationService
        
        # Create service with mocked dependencies
        with patch('services.user_stories.user_story_generation_service.LLMChainService'):
            with patch('services.user_stories.user_story_generation_service.QualityScoringService'):
                with patch('services.user_stories.user_story_generation_service.InputValidatorService'):
                    with patch('services.user_stories.user_story_generation_service.MetadataService'):
                        with patch('services.user_stories.user_story_generation_service.MLFlowTrackingService'):
                            service = UserStoryGenerationService()
                            
                            # Create mock database that will fail
                            mock_db = MagicMock()
                            mock_db.commit.side_effect = Exception("Database error")
                            mock_db.rollback = MagicMock()
                            
                            # Call _persist_generation_result - should NOT raise
                            try:
                                service._persist_generation_result(
                                    db=mock_db,
                                    requirement_text="Test requirement",
                                    user_story="As a user, I want to test",
                                    quality_scores={
                                        "ears_compliance_score": 0.8,
                                        "semantic_coherence_score": 0.9,
                                        "specificity_score": 0.7,
                                        "completeness_score": 0.8,
                                        "confidence_score": 0.85,
                                        "overall_quality_score": 0.8,
                                    },
                                    user_id=uuid4(),
                                    domain="auth",
                                    complexity="simple",
                                    requirement_type="feature",
                                    model_version="gpt-4",
                                )
                                
                                # Verify rollback was called
                                assert mock_db.rollback.called, "rollback() was not called"
                                
                                print("✅ _persist_generation_result caught the error")
                                print("✅ rollback() was called")
                                print("✅ No exception was raised (generation succeeds despite persistence failure)")
                                print("✅ PASSED: UserStoryGenerationService correctly handles persistence errors")
                                return True
                                
                            except Exception as e:
                                print(f"❌ FAILED: Exception was raised: {e}")
                                return False
            
    except Exception as e:
        print(f"❌ FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    print("\n" + "="*70)
    print("PERSISTENCE LAYER LOGIC TESTS")
    print("="*70)
    
    results = []
    results.append(("PersistenceService commits on success", test_persistence_service_commits_on_success()))
    results.append(("PersistenceService rollsback on error", test_persistence_service_rollsback_on_error()))
    results.append(("GenerationService has _validate_input", test_generation_service_has_validate_input()))
    results.append(("GenerationService catches persistence errors", test_generation_service_catches_persistence_errors()))
    
    print("\n" + "="*70)
    print("TEST SUMMARY")
    print("="*70)
    
    for name, passed in results:
        status = "✅ PASSED" if passed else "❌ FAILED"
        print(f"{status}: {name}")
    
    total_passed = sum(1 for _, p in results if p)
    total_tests = len(results)
    
    print(f"\nTotal: {total_passed}/{total_tests} tests passed")
    
    if total_passed == total_tests:
        print("\n🎉 ALL TESTS PASSED!")
        sys.exit(0)
    else:
        print(f"\n❌ {total_tests - total_passed} test(s) failed")
        sys.exit(1)
