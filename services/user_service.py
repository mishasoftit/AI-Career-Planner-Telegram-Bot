"""
User service for managing user data and operations
"""
from typing import Optional, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from sqlalchemy.orm import selectinload
from datetime import datetime
from loguru import logger

from models.database import User, UserSkill, Skill
from database.connection import cache_manager


class UserService:
    """Service for user-related operations"""
    
    async def get_or_create_user(
        self, 
        session: AsyncSession, 
        telegram_id: str, 
        first_name: str, 
        last_name: Optional[str] = None,
        username: Optional[str] = None
    ) -> User:
        """Get existing user or create new one"""
        try:
            # Try to get existing user
            stmt = select(User).where(User.telegram_id == str(telegram_id))
            result = await session.execute(stmt)
            user = result.scalar_one_or_none()
            
            if user:
                # Update last interaction
                user.last_interaction = datetime.utcnow()
                if username and user.username != username:
                    user.username = username
                await session.commit()
                return user
            
            # Create new user
            user = User(
                telegram_id=str(telegram_id),
                first_name=first_name,
                last_name=last_name,
                username=username,
                last_interaction=datetime.utcnow()
            )
            
            session.add(user)
            await session.commit()
            await session.refresh(user)
            
            logger.info(f"Created new user: {telegram_id}")
            return user
            
        except Exception as e:
            logger.error(f"Error in get_or_create_user: {e}")
            await session.rollback()
            raise
    
    async def get_user_by_telegram_id(self, session: AsyncSession, telegram_id: str) -> Optional[User]:
        """Get user by Telegram ID"""
        try:
            stmt = select(User).where(User.telegram_id == str(telegram_id))
            result = await session.execute(stmt)
            return result.scalar_one_or_none()
        except Exception as e:
            logger.error(f"Error getting user by telegram_id {telegram_id}: {e}")
            return None
    
    async def get_user_profile(self, session: AsyncSession, telegram_id: str) -> Optional[User]:
        """Get user profile with related data"""
        try:
            stmt = (
                select(User)
                .options(selectinload(User.skills).selectinload(UserSkill.skill))
                .where(User.telegram_id == str(telegram_id))
            )
            result = await session.execute(stmt)
            return result.scalar_one_or_none()
        except Exception as e:
            logger.error(f"Error getting user profile for {telegram_id}: {e}")
            return None
    
    async def update_user_profile(
        self, 
        session: AsyncSession, 
        telegram_id: str, 
        profile_data: Dict[str, Any]
    ) -> bool:
        """Update user profile information"""
        try:
            stmt = (
                update(User)
                .where(User.telegram_id == str(telegram_id))
                .values(**profile_data, updated_at=datetime.utcnow())
            )
            result = await session.execute(stmt)
            await session.commit()
            
            # Clear cache
            await cache_manager.delete(f"user_profile:{telegram_id}")
            
            return result.rowcount > 0
        except Exception as e:
            logger.error(f"Error updating user profile for {telegram_id}: {e}")
            await session.rollback()
            return False
    
    async def complete_onboarding(self, session: AsyncSession, telegram_id: str) -> bool:
        """Mark user onboarding as completed"""
        try:
            stmt = (
                update(User)
                .where(User.telegram_id == str(telegram_id))
                .values(onboarding_completed=True, updated_at=datetime.utcnow())
            )
            result = await session.execute(stmt)
            await session.commit()
            
            logger.info(f"Completed onboarding for user: {telegram_id}")
            return result.rowcount > 0
        except Exception as e:
            logger.error(f"Error completing onboarding for {telegram_id}: {e}")
            await session.rollback()
            return False
    
    async def update_conversation_context(
        self, 
        session: AsyncSession, 
        telegram_id: str, 
        context: Dict[str, Any]
    ) -> bool:
        """Update user's conversation context"""
        try:
            stmt = (
                update(User)
                .where(User.telegram_id == str(telegram_id))
                .values(
                    conversation_context=context,
                    last_interaction=datetime.utcnow(),
                    updated_at=datetime.utcnow()
                )
            )
            result = await session.execute(stmt)
            await session.commit()
            return result.rowcount > 0
        except Exception as e:
            logger.error(f"Error updating conversation context for {telegram_id}: {e}")
            await session.rollback()
            return False
    
    async def update_user_preferences(
        self, 
        session: AsyncSession, 
        telegram_id: str, 
        preferences: Dict[str, Any]
    ) -> bool:
        """Update user preferences"""
        try:
            stmt = (
                update(User)
                .where(User.telegram_id == str(telegram_id))
                .values(preferences=preferences, updated_at=datetime.utcnow())
            )
            result = await session.execute(stmt)
            await session.commit()
            
            # Clear cache
            await cache_manager.delete(f"user_preferences:{telegram_id}")
            
            return result.rowcount > 0
        except Exception as e:
            logger.error(f"Error updating user preferences for {telegram_id}: {e}")
            await session.rollback()
            return False
    
    async def add_user_skill(
        self, 
        session: AsyncSession, 
        telegram_id: str, 
        skill_name: str, 
        proficiency_level: int,
        category: str = "technical"
    ) -> bool:
        """Add or update user skill"""
        try:
            # Get user
            user = await self.get_user_by_telegram_id(session, telegram_id)
            if not user:
                return False
            
            # Get or create skill
            skill_stmt = select(Skill).where(Skill.name == skill_name)
            skill_result = await session.execute(skill_stmt)
            skill = skill_result.scalar_one_or_none()
            
            if not skill:
                skill = Skill(name=skill_name, category=category)
                session.add(skill)
                await session.flush()
            
            # Check if user already has this skill
            user_skill_stmt = select(UserSkill).where(
                UserSkill.user_id == user.id,
                UserSkill.skill_id == skill.id
            )
            user_skill_result = await session.execute(user_skill_stmt)
            user_skill = user_skill_result.scalar_one_or_none()
            
            if user_skill:
                # Update existing skill
                user_skill.proficiency_level = proficiency_level
                user_skill.updated_at = datetime.utcnow()
            else:
                # Create new user skill
                user_skill = UserSkill(
                    user_id=user.id,
                    skill_id=skill.id,
                    proficiency_level=proficiency_level
                )
                session.add(user_skill)
            
            await session.commit()
            return True
            
        except Exception as e:
            logger.error(f"Error adding user skill for {telegram_id}: {e}")
            await session.rollback()
            return False
    
    async def get_user_skills(self, session: AsyncSession, telegram_id: str) -> list:
        """Get user's skills with details"""
        try:
            user = await self.get_user_by_telegram_id(session, telegram_id)
            if not user:
                return []
            
            stmt = (
                select(UserSkill)
                .options(selectinload(UserSkill.skill))
                .where(UserSkill.user_id == user.id)
                .order_by(UserSkill.proficiency_level.desc())
            )
            result = await session.execute(stmt)
            return result.scalars().all()
            
        except Exception as e:
            logger.error(f"Error getting user skills for {telegram_id}: {e}")
            return []
    
    async def is_user_active(self, session: AsyncSession, telegram_id: str) -> bool:
        """Check if user is active"""
        try:
            user = await self.get_user_by_telegram_id(session, telegram_id)
            return user is not None and user.status == "active"
        except Exception as e:
            logger.error(f"Error checking user active status for {telegram_id}: {e}")
            return False