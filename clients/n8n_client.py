"""
n8n Client for orchestration integration
Handles webhook credentials, workflow management, and execution
"""

import logging
import httpx
from typing import Optional, Dict, Any
from core.config import get_settings

logger = logging.getLogger(__name__)


class N8nClient:
    """Client for interacting with n8n orchestration engine"""

    def __init__(self):
        """Initialize n8n client with configuration"""
        self.settings = get_settings()
        self.base_url = self.settings.n8n.webhook_url.rstrip("/")
        self.api_key = self.settings.n8n.api_key
        self.timeout = 30

    def trigger_feature_creation_webhook(
        self,
        feature_id: str,
        feature_name: str,
        feature_description: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Trigger n8n workflow for feature creation
        
        Args:
            feature_id: Unique feature identifier
            feature_name: Feature name
            feature_description: Feature description
            context: Optional context data
            
        Returns:
            Response from n8n webhook
            
        Raises:
            httpx.HTTPError: If webhook call fails
        """
        try:
            payload = {
                "feature_id": feature_id,
                "feature_name": feature_name,
                "feature_description": feature_description,
                "context": context or {},
            }

            logger.info(
                f"Triggering n8n feature creation webhook: feature_id={feature_id}"
            )

            with httpx.Client(timeout=self.timeout) as client:
                response = client.post(
                    f"{self.base_url}/feature-created",
                    json=payload,
                    headers={"Content-Type": "application/json"},
                )
                response.raise_for_status()

            result = response.json()
            logger.info(
                f"n8n feature creation webhook triggered successfully: {result}"
            )
            return result

        except httpx.HTTPError as e:
            logger.error(
                f"Failed to trigger n8n feature creation webhook: {e}",
                exc_info=True,
            )
            raise
        except Exception as e:
            logger.error(
                f"Unexpected error triggering n8n webhook: {e}",
                exc_info=True,
            )
            raise

    def trigger_phase_approval_webhook(
        self,
        feature_id: str,
        phase: int,
        approved_by: str,
        notes: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Trigger n8n webhook for phase approval
        
        Args:
            feature_id: Unique feature identifier
            phase: Phase number (1-7)
            approved_by: User ID who approved
            notes: Optional approval notes
            
        Returns:
            Response from n8n webhook
            
        Raises:
            httpx.HTTPError: If webhook call fails
        """
        try:
            payload = {
                "feature_id": feature_id,
                "phase": phase,
                "approved_by": approved_by,
                "status": "approved",
                "notes": notes or "",
            }

            logger.info(
                f"Triggering n8n phase approval webhook: "
                f"feature_id={feature_id}, phase={phase}"
            )

            with httpx.Client(timeout=self.timeout) as client:
                response = client.post(
                    f"{self.base_url}/phase-approved",
                    json=payload,
                    headers={"Content-Type": "application/json"},
                )
                response.raise_for_status()

            result = response.json()
            logger.info(
                f"n8n phase approval webhook triggered successfully: {result}"
            )
            return result

        except httpx.HTTPError as e:
            logger.error(
                f"Failed to trigger n8n phase approval webhook: {e}",
                exc_info=True,
            )
            raise
        except Exception as e:
            logger.error(
                f"Unexpected error triggering n8n approval webhook: {e}",
                exc_info=True,
            )
            raise

    def trigger_phase_rejection_webhook(
        self,
        feature_id: str,
        phase: int,
        rejected_by: str,
        reason: str,
    ) -> Dict[str, Any]:
        """
        Trigger n8n webhook for phase rejection
        
        Args:
            feature_id: Unique feature identifier
            phase: Phase number (1-7)
            rejected_by: User ID who rejected
            reason: Rejection reason
            
        Returns:
            Response from n8n webhook
            
        Raises:
            httpx.HTTPError: If webhook call fails
        """
        try:
            payload = {
                "feature_id": feature_id,
                "phase": phase,
                "rejected_by": rejected_by,
                "status": "rejected",
                "reason": reason,
            }

            logger.info(
                f"Triggering n8n phase rejection webhook: "
                f"feature_id={feature_id}, phase={phase}"
            )

            with httpx.Client(timeout=self.timeout) as client:
                response = client.post(
                    f"{self.base_url}/phase-rejected",
                    json=payload,
                    headers={"Content-Type": "application/json"},
                )
                response.raise_for_status()

            result = response.json()
            logger.info(
                f"n8n phase rejection webhook triggered successfully: {result}"
            )
            return result

        except httpx.HTTPError as e:
            logger.error(
                f"Failed to trigger n8n phase rejection webhook: {e}",
                exc_info=True,
            )
            raise
        except Exception as e:
            logger.error(
                f"Unexpected error triggering n8n rejection webhook: {e}",
                exc_info=True,
            )
            raise

    def get_workflow_status(self, workflow_id: str) -> Dict[str, Any]:
        """
        Get status of n8n workflow execution
        
        Args:
            workflow_id: n8n workflow ID
            
        Returns:
            Workflow status information
            
        Raises:
            httpx.HTTPError: If API call fails
        """
        try:
            logger.info(f"Getting n8n workflow status: workflow_id={workflow_id}")

            with httpx.Client(timeout=self.timeout) as client:
                response = client.get(
                    f"{self.base_url}/workflows/{workflow_id}",
                    headers={
                        "X-N8N-API-KEY": self.api_key,
                        "Content-Type": "application/json",
                    },
                )
                response.raise_for_status()

            result = response.json()
            logger.info(f"n8n workflow status retrieved: {result}")
            return result

        except httpx.HTTPError as e:
            logger.error(
                f"Failed to get n8n workflow status: {e}",
                exc_info=True,
            )
            raise
        except Exception as e:
            logger.error(
                f"Unexpected error getting n8n workflow status: {e}",
                exc_info=True,
            )
            raise

    def test_webhook_connectivity(self) -> bool:
        """
        Test connectivity to n8n webhook endpoint
        
        Returns:
            True if webhook is reachable, False otherwise
        """
        try:
            logger.info("Testing n8n webhook connectivity...")

            with httpx.Client(timeout=self.timeout) as client:
                response = client.get(
                    self.base_url,
                    headers={"Content-Type": "application/json"},
                )

            is_reachable = response.status_code < 500
            logger.info(
                f"n8n webhook connectivity test: "
                f"{'OK' if is_reachable else 'FAILED'} "
                f"(status={response.status_code})"
            )
            return is_reachable

        except Exception as e:
            logger.error(
                f"n8n webhook connectivity test failed: {e}",
                exc_info=True,
            )
            return False


# Global n8n client instance
_n8n_client: Optional[N8nClient] = None


def get_n8n_client() -> N8nClient:
    """
    Get or create n8n client instance
    
    Returns:
        N8nClient instance
    """
    global _n8n_client
    if _n8n_client is None:
        _n8n_client = N8nClient()
    return _n8n_client


def init_n8n() -> bool:
    """
    Initialize n8n client and test connectivity
    
    Returns:
        True if initialization successful, False otherwise
    """
    try:
        logger.info("Initializing n8n client...")
        client = get_n8n_client()

        # Test connectivity
        if client.test_webhook_connectivity():
            logger.info("n8n client initialized successfully")
            return True
        else:
            logger.warning("n8n webhook is not reachable")
            return False

    except Exception as e:
        logger.error(f"Failed to initialize n8n client: {e}", exc_info=True)
        return False
