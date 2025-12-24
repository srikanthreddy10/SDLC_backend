"""Base repository class for data access operations.

Single Responsibility: Provide common database operations interface.
"""

from typing import Any, Generic, List, Optional, Type, TypeVar

from sqlalchemy.orm import Session

from log_config import get_logger

logger = get_logger(__name__)

T = TypeVar("T")


class BaseRepository(Generic[T]):
    """Base repository class for common database operations.
    
    Single Responsibility: Provide common CRUD operations and transaction management.
    """

    def __init__(self, db: Session, model: Type[T]):
        """Initialize base repository.

        Args:
            db: Database session
            model: SQLAlchemy model class
        """
        self.db = db
        self.model = model

    def create(self, **kwargs) -> T:
        """Create a new record.

        Args:
            **kwargs: Model attributes

        Returns:
            Created model instance

        Raises:
            Exception: If creation fails
        """
        try:
            instance = self.model(**kwargs)
            self.db.add(instance)
            self.db.flush()

            logger.debug(
                f"Created {self.model.__name__}",
                extra={"context": {"model": self.model.__name__}},
            )

            return instance
        except Exception as e:
            logger.error(
                f"Failed to create {self.model.__name__}",
                extra={"context": {"error": str(e)}},
            )
            raise

    def get_by_id(self, id: Any) -> Optional[T]:
        """Get record by ID.

        Args:
            id: Record ID

        Returns:
            Model instance or None if not found
        """
        try:
            instance = self.db.query(self.model).filter(self.model.id == id).first()

            if instance:
                logger.debug(
                    f"Retrieved {self.model.__name__} by ID",
                    extra={"context": {"id": str(id)}},
                )
            else:
                logger.debug(
                    f"{self.model.__name__} not found",
                    extra={"context": {"id": str(id)}},
                )

            return instance
        except Exception as e:
            logger.error(
                f"Failed to retrieve {self.model.__name__}",
                extra={"context": {"error": str(e), "id": str(id)}},
            )
            raise

    def get_all(self, skip: int = 0, limit: int = 100) -> List[T]:
        """Get all records with pagination.

        Args:
            skip: Number of records to skip
            limit: Maximum number of records to return

        Returns:
            List of model instances
        """
        try:
            instances = (
                self.db.query(self.model).offset(skip).limit(limit).all()
            )

            logger.debug(
                f"Retrieved {len(instances)} {self.model.__name__} records",
                extra={"context": {"skip": skip, "limit": limit}},
            )

            return instances
        except Exception as e:
            logger.error(
                f"Failed to retrieve {self.model.__name__} records",
                extra={"context": {"error": str(e)}},
            )
            raise

    def update(self, id: Any, **kwargs) -> Optional[T]:
        """Update a record.

        Args:
            id: Record ID
            **kwargs: Attributes to update

        Returns:
            Updated model instance or None if not found

        Raises:
            Exception: If update fails
        """
        try:
            instance = self.get_by_id(id)
            if not instance:
                logger.warning(
                    f"{self.model.__name__} not found for update",
                    extra={"context": {"id": str(id)}},
                )
                return None

            for key, value in kwargs.items():
                setattr(instance, key, value)

            self.db.flush()

            logger.debug(
                f"Updated {self.model.__name__}",
                extra={"context": {"id": str(id), "fields": list(kwargs.keys())}},
            )

            return instance
        except Exception as e:
            logger.error(
                f"Failed to update {self.model.__name__}",
                extra={"context": {"error": str(e), "id": str(id)}},
            )
            raise

    def delete(self, id: Any) -> bool:
        """Delete a record.

        Args:
            id: Record ID

        Returns:
            True if deleted, False if not found

        Raises:
            Exception: If deletion fails
        """
        try:
            instance = self.get_by_id(id)
            if not instance:
                logger.warning(
                    f"{self.model.__name__} not found for deletion",
                    extra={"context": {"id": str(id)}},
                )
                return False

            self.db.delete(instance)
            self.db.flush()

            logger.debug(
                f"Deleted {self.model.__name__}",
                extra={"context": {"id": str(id)}},
            )

            return True
        except Exception as e:
            logger.error(
                f"Failed to delete {self.model.__name__}",
                extra={"context": {"error": str(e), "id": str(id)}},
            )
            raise

    def commit(self) -> None:
        """Commit transaction.

        Raises:
            Exception: If commit fails
        """
        try:
            self.db.commit()
            logger.debug("Transaction committed")
        except Exception as e:
            logger.error(
                "Failed to commit transaction",
                extra={"context": {"error": str(e)}},
            )
            raise

    def rollback(self) -> None:
        """Rollback transaction.

        Raises:
            Exception: If rollback fails
        """
        try:
            self.db.rollback()
            logger.debug("Transaction rolled back")
        except Exception as e:
            logger.error(
                "Failed to rollback transaction",
                extra={"context": {"error": str(e)}},
            )
            raise

    def flush(self) -> None:
        """Flush session to get IDs without committing.

        Raises:
            Exception: If flush fails
        """
        try:
            self.db.flush()
            logger.debug("Session flushed")
        except Exception as e:
            logger.error(
                "Failed to flush session",
                extra={"context": {"error": str(e)}},
            )
            raise
