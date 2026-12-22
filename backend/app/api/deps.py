from collections.abc import Callable

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.security import decode_access_token
from app.db.models import User
from app.db.session import get_db

bearer_scheme = HTTPBearer(auto_error=False)
_WWW_AUTH_HEADERS = {"WWW-Authenticate": "Bearer"}


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AppError("UNAUTHORIZED", "请先登录", 401, headers=_WWW_AUTH_HEADERS)

    user_id = decode_access_token(credentials.credentials)
    if user_id is None:
        raise AppError("INVALID_TOKEN", "登录状态已失效，请重新登录", 401, headers=_WWW_AUTH_HEADERS)

    user = await db.get(User, user_id)
    if user is None:
        raise AppError("INVALID_TOKEN", "登录状态已失效，请重新登录", 401, headers=_WWW_AUTH_HEADERS)
    return user


def require_roles(*allowed_roles: str) -> Callable[..., User]:
    async def dependency(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise AppError("FORBIDDEN", "无权访问该资源", 403)
        return current_user

    return dependency
