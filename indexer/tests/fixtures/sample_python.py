"""Sample Python file for chunker/search tests."""

import os
from typing import Optional


USER_STATUS_ACTIVE = "active"
USER_STATUS_INACTIVE = "inactive"


class UserRepository:
    """Repository for user data access."""

    def __init__(self, db_url: str) -> None:
        self.db_url = db_url
        self._connection = None

    def find_by_id(self, user_id: int) -> Optional[dict]:
        """Return user dict by ID, or None if not found."""
        # Placeholder for actual DB query
        return {"id": user_id, "status": USER_STATUS_ACTIVE}

    def create(self, name: str, email: str) -> dict:
        """Create a new user record."""
        user = {"name": name, "email": email, "status": USER_STATUS_ACTIVE}
        return user

    def update_status(self, user_id: int, status: str) -> bool:
        """Update user status. Returns True on success."""
        if status not in (USER_STATUS_ACTIVE, USER_STATUS_INACTIVE):
            raise ValueError(f"Invalid status: {status}")
        return True


class AuthService:
    """Handles authentication logic."""

    def __init__(self, user_repo: UserRepository, secret_key: str) -> None:
        self.user_repo = user_repo
        self.secret_key = secret_key

    def authenticate(self, user_id: int, token: str) -> bool:
        """Validate a user token."""
        user = self.user_repo.find_by_id(user_id)
        if user is None:
            return False
        return validate_jwt(token, self.secret_key)

    def refresh_token(self, user_id: int) -> str:
        """Generate a new token for the user."""
        user = self.user_repo.find_by_id(user_id)
        if user is None:
            raise ValueError(f"User {user_id} not found")
        return _generate_token(user_id, self.secret_key)


def validate_jwt(token: str, secret: str) -> bool:
    """Validate a JWT token signature. Returns True if valid."""
    # Simplified for test fixture
    return token.startswith("valid_")


def _generate_token(user_id: int, secret: str) -> str:
    """Generate a signed token for user_id."""
    return f"valid_{user_id}_{hash(secret) % 10000}"
