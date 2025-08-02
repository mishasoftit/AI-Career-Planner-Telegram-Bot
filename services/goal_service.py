"""
Goal service for managing SMART goals and milestones
"""
from typing import Optional, List, Dict, Any
from datetime import datetime, date, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, and_, or_
from sqlalchemy.orm import selectinload
from loguru import logger

from models.database import Goal, Milestone, User, GoalStatus, GoalPriority
from services.user_service import UserService
from database.connection import cache_manager


class GoalService:
    """Service for goal-related operations"""
    
    def __init__(self):
        self.user_service = UserService()
    
    async def create_goal(
        self,
        session: AsyncSession,
        telegram_id: str,
        goal_data: Dict[str, Any]
    ) -> Optional[Goal]:
        """Create a new SMART goal"""
        try:
            user = await self.user_service.get_user_by_telegram_id(session, telegram_id)
            if not user:
                return None
            
            # Create goal
            goal = Goal(
                user_id=user.id,
                title=goal_data['title'],
                description=goal_data.get('description', ''),
                specific_outcome=goal_data['specific_outcome'],
                measurable_criteria=goal_data['measurable_criteria'],
                achievable_plan=goal_data['achievable_plan'],
                relevant_reason=goal_data['relevant_reason'],
                time_bound_deadline=goal_data['time_bound_deadline'],
                category=goal_data.get('category', 'career'),
                priority=goal_data.get('priority', GoalPriority.MEDIUM)
            )
            
            session.add(goal)
            await session.flush()
            
            # Create initial milestones if provided
            if 'milestones' in goal_data:
                for i, milestone_data in enumerate(goal_data['milestones']):
                    milestone = Milestone(
                        goal_id=goal.id,
                        title=milestone_data['title'],
                        description=milestone_data.get('description', ''),
                        target_date=milestone_data['target_date'],
                        completion_criteria=milestone_data['completion_criteria'],
                        sequence_order=i + 1
                    )
                    session.add(milestone)
            
            await session.commit()
            await session.refresh(goal)
            
            # Clear cache
            await cache_manager.delete(f"user_goals:{telegram_id}")
            
            logger.info(f"Created goal '{goal.title}' for user {telegram_id}")
            return goal
            
        except Exception as e:
            logger.error(f"Error creating goal for {telegram_id}: {e}")
            await session.rollback()
            return None
    
    async def get_user_goals(
        self,
        session: AsyncSession,
        telegram_id: str,
        status: Optional[str] = None,
        limit: Optional[int] = None
    ) -> List[Goal]:
        """Get user's goals with optional filtering"""
        try:
            user = await self.user_service.get_user_by_telegram_id(session, telegram_id)
            if not user:
                return []
            
            # Check cache first
            cache_key = f"user_goals:{telegram_id}:{status}:{limit}"
            cached_goals = await cache_manager.get(cache_key)
            if cached_goals:
                return eval(cached_goals)  # Note: In production, use proper serialization
            
            # Build query
            stmt = (
                select(Goal)
                .options(selectinload(Goal.milestones))
                .where(Goal.user_id == user.id)
            )
            
            if status:
                stmt = stmt.where(Goal.status == status)
            
            stmt = stmt.order_by(Goal.priority.desc(), Goal.created_at.desc())
            
            if limit:
                stmt = stmt.limit(limit)
            
            result = await session.execute(stmt)
            goals = result.scalars().all()
            
            # Cache results
            await cache_manager.set(cache_key, str(goals), ttl=300)  # 5 minutes
            
            return goals
            
        except Exception as e:
            logger.error(f"Error getting goals for {telegram_id}: {e}")
            return []
    
    async def get_goal_by_id(
        self,
        session: AsyncSession,
        goal_id: str,
        telegram_id: str
    ) -> Optional[Goal]:
        """Get specific goal by ID (with user verification)"""
        try:
            user = await self.user_service.get_user_by_telegram_id(session, telegram_id)
            if not user:
                return None
            
            stmt = (
                select(Goal)
                .options(selectinload(Goal.milestones))
                .where(and_(Goal.id == goal_id, Goal.user_id == user.id))
            )
            result = await session.execute(stmt)
            return result.scalar_one_or_none()
            
        except Exception as e:
            logger.error(f"Error getting goal {goal_id} for {telegram_id}: {e}")
            return None
    
    async def update_goal(
        self,
        session: AsyncSession,
        goal_id: str,
        telegram_id: str,
        updates: Dict[str, Any]
    ) -> bool:
        """Update goal information"""
        try:
            user = await self.user_service.get_user_by_telegram_id(session, telegram_id)
            if not user:
                return False
            
            # Add updated timestamp
            updates['updated_at'] = datetime.utcnow()
            
            stmt = (
                update(Goal)
                .where(and_(Goal.id == goal_id, Goal.user_id == user.id))
                .values(**updates)
            )
            result = await session.execute(stmt)
            await session.commit()
            
            # Clear cache
            await cache_manager.delete(f"user_goals:{telegram_id}")
            
            return result.rowcount > 0
            
        except Exception as e:
            logger.error(f"Error updating goal {goal_id} for {telegram_id}: {e}")
            await session.rollback()
            return False
    
    async def update_goal_progress(
        self,
        session: AsyncSession,
        goal_id: str,
        telegram_id: str,
        progress_percentage: float,
        notes: Optional[str] = None
    ) -> bool:
        """Update goal progress"""
        try:
            updates = {
                'progress_percentage': min(100.0, max(0.0, progress_percentage)),
                'updated_at': datetime.utcnow()
            }
            
            # Mark as completed if 100%
            if progress_percentage >= 100.0:
                updates['status'] = GoalStatus.COMPLETED
                updates['completed_at'] = datetime.utcnow()
            
            success = await self.update_goal(session, goal_id, telegram_id, updates)
            
            if success:
                logger.info(f"Updated progress for goal {goal_id}: {progress_percentage}%")
            
            return success
            
        except Exception as e:
            logger.error(f"Error updating goal progress: {e}")
            return False
    
    async def complete_goal(
        self,
        session: AsyncSession,
        goal_id: str,
        telegram_id: str,
        completion_notes: Optional[str] = None
    ) -> bool:
        """Mark goal as completed"""
        try:
            updates = {
                'status': GoalStatus.COMPLETED,
                'progress_percentage': 100.0,
                'completed_at': datetime.utcnow()
            }
            
            if completion_notes:
                updates['description'] = f"{updates.get('description', '')}\n\nCompletion Notes: {completion_notes}"
            
            return await self.update_goal(session, goal_id, telegram_id, updates)
            
        except Exception as e:
            logger.error(f"Error completing goal {goal_id}: {e}")
            return False
    
    async def delete_goal(
        self,
        session: AsyncSession,
        goal_id: str,
        telegram_id: str
    ) -> bool:
        """Delete a goal and its milestones"""
        try:
            user = await self.user_service.get_user_by_telegram_id(session, telegram_id)
            if not user:
                return False
            
            # Delete milestones first (cascade should handle this, but being explicit)
            milestone_stmt = delete(Milestone).where(Milestone.goal_id == goal_id)
            await session.execute(milestone_stmt)
            
            # Delete goal
            goal_stmt = delete(Goal).where(
                and_(Goal.id == goal_id, Goal.user_id == user.id)
            )
            result = await session.execute(goal_stmt)
            await session.commit()
            
            # Clear cache
            await cache_manager.delete(f"user_goals:{telegram_id}")
            
            return result.rowcount > 0
            
        except Exception as e:
            logger.error(f"Error deleting goal {goal_id} for {telegram_id}: {e}")
            await session.rollback()
            return False
    
    async def add_milestone(
        self,
        session: AsyncSession,
        goal_id: str,
        telegram_id: str,
        milestone_data: Dict[str, Any]
    ) -> Optional[Milestone]:
        """Add milestone to a goal"""
        try:
            # Verify goal ownership
            goal = await self.get_goal_by_id(session, goal_id, telegram_id)
            if not goal:
                return None
            
            # Get next sequence order
            max_order_stmt = (
                select(Milestone.sequence_order)
                .where(Milestone.goal_id == goal_id)
                .order_by(Milestone.sequence_order.desc())
                .limit(1)
            )
            result = await session.execute(max_order_stmt)
            max_order = result.scalar_one_or_none() or 0
            
            milestone = Milestone(
                goal_id=goal_id,
                title=milestone_data['title'],
                description=milestone_data.get('description', ''),
                target_date=milestone_data['target_date'],
                completion_criteria=milestone_data['completion_criteria'],
                sequence_order=max_order + 1
            )
            
            session.add(milestone)
            await session.commit()
            await session.refresh(milestone)
            
            return milestone
            
        except Exception as e:
            logger.error(f"Error adding milestone to goal {goal_id}: {e}")
            await session.rollback()
            return None
    
    async def complete_milestone(
        self,
        session: AsyncSession,
        milestone_id: str,
        telegram_id: str,
        completion_notes: Optional[str] = None
    ) -> bool:
        """Mark milestone as completed"""
        try:
            # Get milestone and verify ownership through goal
            milestone_stmt = (
                select(Milestone)
                .join(Goal)
                .join(User)
                .where(
                    and_(
                        Milestone.id == milestone_id,
                        User.telegram_id == telegram_id
                    )
                )
            )
            result = await session.execute(milestone_stmt)
            milestone = result.scalar_one_or_none()
            
            if not milestone:
                return False
            
            # Update milestone
            milestone.is_completed = True
            milestone.completion_date = date.today()
            if completion_notes:
                milestone.completion_notes = completion_notes
            milestone.updated_at = datetime.utcnow()
            
            await session.commit()
            
            # Update goal progress based on completed milestones
            await self._update_goal_progress_from_milestones(session, milestone.goal_id)
            
            return True
            
        except Exception as e:
            logger.error(f"Error completing milestone {milestone_id}: {e}")
            await session.rollback()
            return False
    
    async def _update_goal_progress_from_milestones(
        self,
        session: AsyncSession,
        goal_id: str
    ):
        """Update goal progress based on completed milestones"""
        try:
            # Get all milestones for the goal
            stmt = select(Milestone).where(Milestone.goal_id == goal_id)
            result = await session.execute(stmt)
            milestones = result.scalars().all()
            
            if not milestones:
                return
            
            # Calculate progress percentage
            completed_count = sum(1 for m in milestones if m.is_completed)
            progress_percentage = (completed_count / len(milestones)) * 100
            
            # Update goal
            goal_stmt = (
                update(Goal)
                .where(Goal.id == goal_id)
                .values(
                    progress_percentage=progress_percentage,
                    updated_at=datetime.utcnow()
                )
            )
            await session.execute(goal_stmt)
            await session.commit()
            
        except Exception as e:
            logger.error(f"Error updating goal progress from milestones: {e}")
    
    async def get_overdue_goals(
        self,
        session: AsyncSession,
        telegram_id: str
    ) -> List[Goal]:
        """Get goals that are past their deadline"""
        try:
            user = await self.user_service.get_user_by_telegram_id(session, telegram_id)
            if not user:
                return []
            
            today = date.today()
            stmt = (
                select(Goal)
                .where(
                    and_(
                        Goal.user_id == user.id,
                        Goal.status == GoalStatus.ACTIVE,
                        Goal.time_bound_deadline < today
                    )
                )
                .order_by(Goal.time_bound_deadline)
            )
            result = await session.execute(stmt)
            return result.scalars().all()
            
        except Exception as e:
            logger.error(f"Error getting overdue goals for {telegram_id}: {e}")
            return []
    
    async def get_upcoming_deadlines(
        self,
        session: AsyncSession,
        telegram_id: str,
        days_ahead: int = 7
    ) -> List[Goal]:
        """Get goals with deadlines in the next N days"""
        try:
            user = await self.user_service.get_user_by_telegram_id(session, telegram_id)
            if not user:
                return []
            
            today = date.today()
            future_date = today + timedelta(days=days_ahead)
            
            stmt = (
                select(Goal)
                .where(
                    and_(
                        Goal.user_id == user.id,
                        Goal.status == GoalStatus.ACTIVE,
                        Goal.time_bound_deadline.between(today, future_date)
                    )
                )
                .order_by(Goal.time_bound_deadline)
            )
            result = await session.execute(stmt)
            return result.scalars().all()
            
        except Exception as e:
            logger.error(f"Error getting upcoming deadlines for {telegram_id}: {e}")
            return []
    
    async def get_goal_statistics(
        self,
        session: AsyncSession,
        telegram_id: str
    ) -> Dict[str, Any]:
        """Get goal statistics for user"""
        try:
            user = await self.user_service.get_user_by_telegram_id(session, telegram_id)
            if not user:
                return {}
            
            # Get all goals
            all_goals = await self.get_user_goals(session, telegram_id)
            
            if not all_goals:
                return {
                    'total_goals': 0,
                    'completed_goals': 0,
                    'active_goals': 0,
                    'completion_rate': 0.0,
                    'average_progress': 0.0
                }
            
            # Calculate statistics
            total_goals = len(all_goals)
            completed_goals = len([g for g in all_goals if g.status == GoalStatus.COMPLETED])
            active_goals = len([g for g in all_goals if g.status == GoalStatus.ACTIVE])
            completion_rate = (completed_goals / total_goals) * 100 if total_goals > 0 else 0
            average_progress = sum(g.progress_percentage for g in all_goals) / total_goals if total_goals > 0 else 0
            
            return {
                'total_goals': total_goals,
                'completed_goals': completed_goals,
                'active_goals': active_goals,
                'completion_rate': round(completion_rate, 1),
                'average_progress': round(average_progress, 1)
            }
            
        except Exception as e:
            logger.error(f"Error getting goal statistics for {telegram_id}: {e}")
            return {}