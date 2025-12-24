"""Artifact Versioning Service"""
import logging
from typing import Optional, Dict, Any, List
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import desc
from difflib import unified_diff
from core.models import Feature, ArtifactVersion, User
from utils.state_machine import StateEventRecorder
from errors.error_handler import APIError, ErrorCode

logger = logging.getLogger(__name__)

class ArtifactVersioningError(APIError):
    def __init__(self, message: str, error_code: ErrorCode = ErrorCode.INTERNAL_SERVER_ERROR, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, error_code, details)

class ArtifactVersioningService:
    def __init__(self):
        self.state_recorder = StateEventRecorder()
    
    def store_artifact_version(self, db: Session, feature: Feature, phase: int, artifact_content: str, artifact_type: str, regeneration_reason: Optional[str] = None) -> ArtifactVersion:
        try:
            latest = db.query(ArtifactVersion).filter(ArtifactVersion.feature_id == feature.feature_id, ArtifactVersion.phase == phase).order_by(desc(ArtifactVersion.version_number)).first()
            next_ver = (latest.version_number + 1) if latest else 1
            av = ArtifactVersion(feature_id=feature.feature_id, phase=phase, artifact_content=artifact_content, artifact_type=artifact_type, version_number=next_ver, regeneration_reason=regeneration_reason, created_at=datetime.utcnow())
            db.add(av)
            db.commit()
            return av
        except Exception as e:
            db.rollback()
            raise ArtifactVersioningError(f"Failed to store: {str(e)}", ErrorCode.DATABASE_ERROR)
    
    def get_artifact_version(self, db: Session, feature_id: str, phase: int, version_number: Optional[int] = None) -> Optional[ArtifactVersion]:
        try:
            q = db.query(ArtifactVersion).filter(ArtifactVersion.feature_id == feature_id, ArtifactVersion.phase == phase)
            if version_number:
                q = q.filter(ArtifactVersion.version_number == version_number)
            else:
                q = q.order_by(desc(ArtifactVersion.version_number))
            return q.first()
        except Exception as e:
            raise ArtifactVersioningError(f"Failed to retrieve: {str(e)}", ErrorCode.DATABASE_ERROR)
    
    def get_all_artifact_versions(self, db: Session, feature_id: str, phase: int) -> List[ArtifactVersion]:
        try:
            return db.query(ArtifactVersion).filter(ArtifactVersion.feature_id == feature_id, ArtifactVersion.phase == phase).order_by(ArtifactVersion.version_number).all()
        except Exception as e:
            raise ArtifactVersioningError(f"Failed to retrieve versions: {str(e)}", ErrorCode.DATABASE_ERROR)
    
    def compare_artifact_versions(self, version1: ArtifactVersion, version2: ArtifactVersion) -> Dict[str, Any]:
        try:
            lines1 = version1.artifact_content.splitlines(keepends=True)
            lines2 = version2.artifact_content.splitlines(keepends=True)
            diff_lines = list(unified_diff(lines1, lines2, fromfile=f"v{version1.version_number}", tofile=f"v{version2.version_number}", lineterm=""))
            adds = sum(1 for line in diff_lines if line.startswith("+"))
            dels = sum(1 for line in diff_lines if line.startswith("-"))
            return {"version1": version1.version_number, "version2": version2.version_number, "diff": "\n".join(diff_lines), "additions": adds, "deletions": dels, "total_changes": adds + dels}
        except Exception as e:
            raise ArtifactVersioningError(f"Failed to compare: {str(e)}", ErrorCode.INTERNAL_SERVER_ERROR)
    
    def rollback_to_version(self, db: Session, feature: Feature, phase: int, target_version_number: int, user_id: str, rollback_reason: str) -> ArtifactVersion:
        try:
            target = self.get_artifact_version(db, feature.feature_id, phase, target_version_number)
            if not target:
                raise ArtifactVersioningError(f"Version {target_version_number} not found", ErrorCode.NOT_FOUND)
            new_ver = self.store_artifact_version(db, feature, phase, target.artifact_content, target.artifact_type, f"Rollback to v{target_version_number}: {rollback_reason}")
            self.state_recorder.record_event(db, feature.feature_id, phase, "rollback", user_id, {"from_version": target_version_number, "to_version": new_ver.version_number, "reason": rollback_reason})
            return new_ver
        except ArtifactVersioningError:
            raise
        except Exception as e:
            db.rollback()
            raise ArtifactVersioningError(f"Failed to rollback: {str(e)}", ErrorCode.INTERNAL_SERVER_ERROR)
    
    def get_version_history(self, db: Session, feature_id: str, phase: int) -> List[Dict[str, Any]]:
        try:
            versions = self.get_all_artifact_versions(db, feature_id, phase)
            return [{"version_number": v.version_number, "artifact_type": v.artifact_type, "created_at": v.created_at.isoformat(), "regeneration_reason": v.regeneration_reason, "content_length": len(v.artifact_content)} for v in versions]
        except Exception as e:
            raise ArtifactVersioningError(f"Failed to get history: {str(e)}", ErrorCode.DATABASE_ERROR)

_artifact_versioning_service: Optional[ArtifactVersioningService] = None

def get_artifact_versioning_service() -> ArtifactVersioningService:
    global _artifact_versioning_service
    if _artifact_versioning_service is None:
        _artifact_versioning_service = ArtifactVersioningService()
    return _artifact_versioning_service

def reset_artifact_versioning_service() -> None:
    global _artifact_versioning_service
    _artifact_versioning_service = None
