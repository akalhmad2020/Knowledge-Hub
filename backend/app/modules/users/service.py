from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.security import hash_password
from app.modules.users.models import User
from app.modules.users.repository import UserRepository


class UserService:
    def __init__(
        self,
        session: AsyncSession,
    ):
        self.session = session
        self.repository = UserRepository(session)

    async def create_user(
        self,
        email: str,
        password: str,
    ) -> User:

        existing_user = await self.repository.get_by_email(
            email=email,
        )

        if existing_user is not None:
            raise ValueError(
                "User with this email already exists"
            )

        user = User(
            id=uuid4(),
            email=email,
            password_hash=hash_password(password),
            is_active=True,
        )

        try:
            user = await self.repository.create(user)

            await self.session.commit()

            return user

        except IntegrityError:
            await self.session.rollback()

            raise ValueError(
                "Could not create user"
            ) from None

    async def get_user_by_id(
        self,
        user_id: UUID,
    ) -> User | None:

        return await self.repository.get_by_id(
            user_id=user_id,
        )

    async def get_user_by_email(
        self,
        email: str,
    ) -> User | None:

        return await self.repository.get_by_email(
            email=email,
        )