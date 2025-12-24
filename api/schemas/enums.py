"""Enums for API request validation.

Single Responsibility: Define valid enum values for API parameters.
"""

from enum import Enum


class DomainEnum(str, Enum):
    """Valid requirement domains."""

    AUTH = "auth"
    PAYMENT = "payment"
    REPORTING = "reporting"
    USER_MANAGEMENT = "user-management"
    ANALYTICS = "analytics"
    OTHER = "other"

    @classmethod
    def default(cls) -> "DomainEnum":
        """Get default domain value.

        Returns:
            Default domain (OTHER)
        """
        return cls.OTHER


class ComplexityEnum(str, Enum):
    """Valid requirement complexity levels."""

    SIMPLE = "simple"
    MEDIUM = "medium"
    COMPLEX = "complex"

    @classmethod
    def default(cls) -> "ComplexityEnum":
        """Get default complexity value.

        Returns:
            Default complexity (MEDIUM)
        """
        return cls.MEDIUM


class RequirementTypeEnum(str, Enum):
    """Valid requirement types."""

    FEATURE = "feature"
    BUG = "bug"
    IMPROVEMENT = "improvement"

    @classmethod
    def default(cls) -> "RequirementTypeEnum":
        """Get default requirement type.

        Returns:
            Default type (FEATURE)
        """
        return cls.FEATURE


class PriorityEnum(str, Enum):
    """Valid priority levels."""

    P0 = "P0"
    P1 = "P1"
    P2 = "P2"

    @classmethod
    def default(cls) -> "PriorityEnum":
        """Get default priority value.

        Returns:
            Default priority (P1)
        """
        return cls.P1
