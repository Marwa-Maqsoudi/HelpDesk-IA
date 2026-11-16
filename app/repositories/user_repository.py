
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User


class UserRepository:

    def __init__(self, db: Session):
        self.db = db

    # Create User
    def create(self, user_data: dict) -> User:
        user = User(**user_data)

        self.db.add(user)
        self.db.flush()
        self.db.refresh(user)

        return user

    # Get User by ID
    def get_by_id(self, user_id: int) -> User | None:
        return self.db.get(User, user_id)

    # Get User by Email
    def get_by_email(self, email: str) -> User | None:
        statement = select(User).where(User.email == email)

        return self.db.scalar(statement)

    # Get All Users (Active + Inactive)
    def get_all(self) -> list[User]:
        statement = select(User)

        return list(self.db.scalars(statement).all())

    # Get Active Users
    def get_active_users(self) -> list[User]:
        statement = select(User).where(User.is_active == True)

        return list(self.db.scalars(statement).all())

    # Update User
    def update(self, user: User, user_data: dict) -> User:
        allowed_fields = {
            "full_name",
            "email",
            "password_hash"
        }

        for field, value in user_data.items():
            if field in allowed_fields:
                setattr(user, field, value)

        self.db.flush()
        self.db.refresh(user)

        return user

    # Deactivate User (Soft Delete)
    def deactivate(self, user: User) -> User:
        user.is_active = False

        self.db.flush()
        self.db.refresh(user)

        return user

    # Reactivate User
    def activate(self, user: User) -> User:
        user.is_active = True

        self.db.flush()
        self.db.refresh(user)

        return user
