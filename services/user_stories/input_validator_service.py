"""Input validation service for user story generation."""

from errors import ValidationError
from log_config import get_logger

logger = get_logger(__name__)


class InputValidatorService:
    """Service for validating user story generation inputs.
    
    Single Responsibility: Validate all input parameters.
    """

    # Valid values for enums
    VALID_DOMAINS = ["auth", "payment", "reporting", "user-management", "analytics", "other"]
    VALID_COMPLEXITIES = ["simple", "medium", "complex"]
    VALID_TYPES = ["feature", "bug", "improvement"]
    VALID_PRIORITIES = ["P0", "P1", "P2"]

    # Validation constraints
    MIN_REQUIREMENT_LENGTH = 10
    MAX_REQUIREMENT_LENGTH = 500

    def validate_requirement_text(self, requirement_text: str) -> str:
        """Validate requirement text.

        Args:
            requirement_text: The requirement text to validate

        Returns:
            Normalized requirement text

        Raises:
            ValidationError: If validation fails
        """
        if not requirement_text or not isinstance(requirement_text, str):
            raise ValidationError(
                message="Requirement text is required and must be a string",
                details={"field": "requirement_text"},
            )

        requirement_text = requirement_text.strip()
        if len(requirement_text) < self.MIN_REQUIREMENT_LENGTH or len(
            requirement_text
        ) > self.MAX_REQUIREMENT_LENGTH:
            raise ValidationError(
                message=f"Requirement text must be between {self.MIN_REQUIREMENT_LENGTH} and {self.MAX_REQUIREMENT_LENGTH} characters",
                details={
                    "field": "requirement_text",
                    "min_length": self.MIN_REQUIREMENT_LENGTH,
                    "max_length": self.MAX_REQUIREMENT_LENGTH,
                    "actual_length": len(requirement_text),
                },
            )

        logger.debug("Requirement text validated", extra={"context": {"length": len(requirement_text)}})
        return requirement_text

    def validate_domain(self, domain: str) -> str:
        """Validate requirement domain.

        Args:
            domain: The domain to validate

        Returns:
            Validated domain

        Raises:
            ValidationError: If validation fails
        """
        # Allow predefined domains or custom domain strings
        if domain in self.VALID_DOMAINS:
            logger.debug("Domain validated", extra={"context": {"domain": domain}})
            return domain
        
        # Allow custom domain strings (non-empty, reasonable length)
        if isinstance(domain, str) and domain.strip():
            domain = domain.strip()
            if len(domain) <= 100:  # Reasonable max length for custom domain
                logger.debug("Custom domain validated", extra={"context": {"domain": domain}})
                return domain
        
        raise ValidationError(
            message=f"Domain must be one of: {', '.join(self.VALID_DOMAINS)}, or a custom domain string",
            details={"field": "domain", "valid_values": self.VALID_DOMAINS},
        )

    def validate_complexity(self, complexity: str) -> str:
        """Validate requirement complexity.

        Args:
            complexity: The complexity to validate

        Returns:
            Validated complexity

        Raises:
            ValidationError: If validation fails
        """
        if complexity not in self.VALID_COMPLEXITIES:
            raise ValidationError(
                message=f"Complexity must be one of: {', '.join(self.VALID_COMPLEXITIES)}",
                details={"field": "complexity", "valid_values": self.VALID_COMPLEXITIES},
            )

        logger.debug("Complexity validated", extra={"context": {"complexity": complexity}})
        return complexity

    def validate_requirement_type(self, requirement_type: str) -> str:
        """Validate requirement type.

        Args:
            requirement_type: The type to validate

        Returns:
            Validated type

        Raises:
            ValidationError: If validation fails
        """
        if requirement_type not in self.VALID_TYPES:
            raise ValidationError(
                message=f"Type must be one of: {', '.join(self.VALID_TYPES)}",
                details={"field": "type", "valid_values": self.VALID_TYPES},
            )

        logger.debug("Requirement type validated", extra={"context": {"type": requirement_type}})
        return requirement_type

    def validate_priority(self, priority: str) -> str:
        """Validate requirement priority.

        Args:
            priority: The priority to validate

        Returns:
            Validated priority

        Raises:
            ValidationError: If validation fails
        """
        if priority not in self.VALID_PRIORITIES:
            raise ValidationError(
                message=f"Priority must be one of: {', '.join(self.VALID_PRIORITIES)}",
                details={"field": "priority", "valid_values": self.VALID_PRIORITIES},
            )

        logger.debug("Priority validated", extra={"context": {"priority": priority}})
        return priority

    def validate_all(
        self,
        requirement_text: str,
        domain: str,
        complexity: str,
        requirement_type: str,
        priority: str,
    ) -> dict:
        """Validate all input parameters.

        Args:
            requirement_text: The requirement text
            domain: Requirement domain
            complexity: Requirement complexity
            requirement_type: Requirement type
            priority: Requirement priority

        Returns:
            Dictionary with validated values

        Raises:
            ValidationError: If any validation fails
        """
        logger.info("Starting input validation")

        validated = {
            "requirement_text": self.validate_requirement_text(requirement_text),
            "domain": self.validate_domain(domain),
            "complexity": self.validate_complexity(complexity),
            "requirement_type": self.validate_requirement_type(requirement_type),
            "priority": self.validate_priority(priority),
        }

        logger.info("Input validation completed successfully")
        return validated
