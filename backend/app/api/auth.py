from fastapi import APIRouter, Depends
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.security import create_access_token, hash_password, verify_password
from app.db.models import User, UserRole
from app.db.session import get_db
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse
from app.schemas.common import UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserOut, status_code=201)
async def register(payload: RegisterRequest, db: AsyncSession = Depends(get_db)) -> User:
    email = payload.email.lower()
    student_no = payload.student_no.upper() if payload.student_no else None

    existing_email = await db.scalar(select(User.id).where(func.lower(User.email) == email))
    if existing_email is not None:
        raise AppError("EMAIL_TAKEN", "该邮箱已注册", 409)

    if student_no:
        existing_student_no = await db.scalar(
            select(User.id).where(func.lower(User.student_no) == student_no.lower())
        )
        if existing_student_no is not None:
            raise AppError("STUDENT_NO_TAKEN", "该学号已注册", 409)

    user = User(
        email=email,
        student_no=student_no,
        name=payload.name,
        password_hash=hash_password(payload.password),
        role=UserRole.student.value,
        major=payload.major,
        grade=payload.grade,
        class_name=payload.class_name,
        skill_tags=[],
    )
    db.add(user)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise AppError("ACCOUNT_TAKEN", "邮箱或学号已注册", 409) from None

    await db.refresh(user)
    return user


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    identifier = payload.account.lower()
    user = await db.scalar(
        select(User).where(
            or_(func.lower(User.email) == identifier, func.lower(User.student_no) == identifier)
        )
    )

    if user is None or not verify_password(payload.password, user.password_hash):
        raise AppError(
            "INVALID_CREDENTIALS",
            "账号或密码错误",
            401,
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token, expires_in = create_access_token(user.id, user.role)
    return TokenResponse(
        access_token=access_token,
        expires_in=expires_in,
        user=UserOut.model_validate(user),
    )
