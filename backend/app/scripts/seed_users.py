import asyncio

from sqlalchemy import func, select

from app.core.config import settings
from app.core.security import hash_password
from app.db.models import User
from app.db.session import AsyncSessionLocal

DEMO_USERS = [
    {
        "email": "student@example.com",
        "student_no": "2023010101",
        "password": "Student@123",
        "name": "演示学生",
        "role": "student",
        "major": "软件工程",
        "grade": "2023",
        "class_name": "软件2301",
        "skill_tags": ["Java", "MySQL", "Spring Boot"],
        "target_position_id": None,
    },
    {
        "email": "teacher@example.com",
        "student_no": None,
        "password": "Teacher@123",
        "name": "演示教师",
        "role": "teacher",
        "major": "人工智能学院",
        "grade": None,
        "class_name": "软件2301",
        "skill_tags": [],
        "target_position_id": None,
    },
    {
        "email": "admin@example.com",
        "student_no": None,
        "password": "Admin@123",
        "name": "系统管理员",
        "role": "admin",
        "major": None,
        "grade": None,
        "class_name": None,
        "skill_tags": [],
        "target_position_id": None,
    },
]


async def seed_users() -> None:
    # 演示账号口令是公开已知值，仅在显式开启时创建，默认绝不落库。
    if not settings.seed_demo_accounts:
        print("SEED_DEMO_ACCOUNTS 未开启（默认 false），跳过演示账号创建")
        return
    created = 0
    updated = 0

    async with AsyncSessionLocal() as db:
        for demo in DEMO_USERS:
            user = await db.scalar(
                select(User).where(func.lower(User.email) == demo["email"].lower())
            )
            values = {
                "email": demo["email"].lower(),
                "student_no": demo["student_no"],
                "name": demo["name"],
                "password_hash": hash_password(demo["password"]),
                "role": demo["role"],
                "major": demo["major"],
                "grade": demo["grade"],
                "class_name": demo["class_name"],
                "skill_tags": demo["skill_tags"],
            }

            if user is None:
                db.add(User(**values))
                created += 1
            else:
                for field, value in values.items():
                    setattr(user, field, value)
                updated += 1

        await db.commit()

    print(f"Demo accounts ready: created={created}, updated={updated}")


if __name__ == "__main__":
    asyncio.run(seed_users())
