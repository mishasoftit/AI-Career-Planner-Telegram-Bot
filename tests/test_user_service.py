"""
Tests for UserService
"""
import pytest
import asyncio
from datetime import datetime
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from models.database import Base, User, Skill, UserSkill
from services.user_service import UserService


@pytest.fixture
async def async_session():
    """Create test database session"""
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        poolclass=StaticPool,
        echo=False
    )
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    async_session_factory = sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )
    
    async with async_session_factory() as session:
        yield session
    
    await engine.dispose()


@pytest.fixture
def user_service():
    """Create UserService instance"""
    return UserService()


@pytest.mark.asyncio
async def test_create_user(async_session, user_service):
    """Test user creation"""
    telegram_id = "123456789"
    first_name = "John"
    last_name = "Doe"
    username = "johndoe"
    
    user = await user_service.get_or_create_user(
        async_session, telegram_id, first_name, last_name, username
    )
    
    assert user is not None
    assert user.telegram_id == telegram_id
    assert user.first_name == first_name
    assert user.last_name == last_name
    assert user.username == username
    assert user.onboarding_completed is False


@pytest.mark.asyncio
async def test_get_existing_user(async_session, user_service):
    """Test getting existing user"""
    telegram_id = "123456789"
    first_name = "John"
    
    # Create user first
    user1 = await user_service.get_or_create_user(
        async_session, telegram_id, first_name
    )
    
    # Get same user
    user2 = await user_service.get_or_create_user(
        async_session, telegram_id, first_name
    )
    
    assert user1.id == user2.id
    assert user1.telegram_id == user2.telegram_id


@pytest.mark.asyncio
async def test_update_user_profile(async_session, user_service):
    """Test updating user profile"""
    telegram_id = "123456789"
    
    # Create user
    user = await user_service.get_or_create_user(
        async_session, telegram_id, "John"
    )
    
    # Update profile
    profile_data = {
        "email": "john@example.com",
        "age": 30,
        "location": "New York",
        "current_role": "Software Engineer"
    }
    
    success = await user_service.update_user_profile(
        async_session, telegram_id, profile_data
    )
    
    assert success is True
    
    # Verify update
    updated_user = await user_service.get_user_by_telegram_id(
        async_session, telegram_id
    )
    
    assert updated_user.email == "john@example.com"
    assert updated_user.age == 30
    assert updated_user.location == "New York"
    assert updated_user.current_role == "Software Engineer"


@pytest.mark.asyncio
async def test_complete_onboarding(async_session, user_service):
    """Test completing onboarding"""
    telegram_id = "123456789"
    
    # Create user
    await user_service.get_or_create_user(async_session, telegram_id, "John")
    
    # Complete onboarding
    success = await user_service.complete_onboarding(async_session, telegram_id)
    assert success is True
    
    # Verify onboarding completed
    user = await user_service.get_user_by_telegram_id(async_session, telegram_id)
    assert user.onboarding_completed is True


@pytest.mark.asyncio
async def test_add_user_skill(async_session, user_service):
    """Test adding user skill"""
    telegram_id = "123456789"
    skill_name = "Python"
    proficiency_level = 7
    
    # Create user
    await user_service.get_or_create_user(async_session, telegram_id, "John")
    
    # Add skill
    success = await user_service.add_user_skill(
        async_session, telegram_id, skill_name, proficiency_level
    )
    
    assert success is True
    
    # Verify skill added
    skills = await user_service.get_user_skills(async_session, telegram_id)
    assert len(skills) == 1
    assert skills[0].skill.name == skill_name
    assert skills[0].proficiency_level == proficiency_level


@pytest.mark.asyncio
async def test_update_existing_skill(async_session, user_service):
    """Test updating existing skill"""
    telegram_id = "123456789"
    skill_name = "Python"
    
    # Create user and add skill
    await user_service.get_or_create_user(async_session, telegram_id, "John")
    await user_service.add_user_skill(async_session, telegram_id, skill_name, 5)
    
    # Update skill proficiency
    success = await user_service.add_user_skill(
        async_session, telegram_id, skill_name, 8
    )
    
    assert success is True
    
    # Verify skill updated
    skills = await user_service.get_user_skills(async_session, telegram_id)
    assert len(skills) == 1
    assert skills[0].proficiency_level == 8


@pytest.mark.asyncio
async def test_user_not_found(async_session, user_service):
    """Test operations with non-existent user"""
    telegram_id = "nonexistent"
    
    user = await user_service.get_user_by_telegram_id(async_session, telegram_id)
    assert user is None
    
    success = await user_service.update_user_profile(
        async_session, telegram_id, {"email": "test@example.com"}
    )
    assert success is False


@pytest.mark.asyncio
async def test_is_user_active(async_session, user_service):
    """Test checking if user is active"""
    telegram_id = "123456789"
    
    # Non-existent user
    is_active = await user_service.is_user_active(async_session, telegram_id)
    assert is_active is False
    
    # Create user
    await user_service.get_or_create_user(async_session, telegram_id, "John")
    
    # Active user
    is_active = await user_service.is_user_active(async_session, telegram_id)
    assert is_active is True


if __name__ == "__main__":
    pytest.main([__file__])