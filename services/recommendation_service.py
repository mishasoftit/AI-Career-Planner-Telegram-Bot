"""
Recommendation service for generating personalized learning recommendations
"""
import json
from typing import Optional, List, Dict, Any, Tuple
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, desc, func
from sqlalchemy.orm import selectinload
from loguru import logger
import openai

from models.database import (
    User, UserRecommendation, LearningResource, UserSkill, Goal, 
    LearningProgress, Skill
)
from services.user_service import UserService
from config.settings import settings
from database.connection import cache_manager


class RecommendationService:
    """Service for generating and managing learning recommendations"""
    
    def __init__(self):
        self.user_service = UserService()
        self.openai_client = openai.AsyncOpenAI(api_key=settings.openai_api_key)
    
    async def generate_recommendations(
        self,
        session: AsyncSession,
        telegram_id: str,
        limit: int = 10,
        force_refresh: bool = False
    ) -> List[UserRecommendation]:
        """Generate personalized recommendations for user"""
        try:
            user = await self.user_service.get_user_by_telegram_id(session, telegram_id)
            if not user:
                return []
            
            # Check if we have recent recommendations and don't need refresh
            if not force_refresh:
                recent_recs = await self._get_recent_recommendations(session, user.id, limit)
                if recent_recs:
                    return recent_recs
            
            # Get user context for recommendations
            user_context = await self._build_user_context(session, user)
            
            # Generate recommendations using different strategies
            recommendations = []
            
            # 1. Skill gap recommendations
            skill_recs = await self._generate_skill_gap_recommendations(
                session, user, user_context, limit // 3
            )
            recommendations.extend(skill_recs)
            
            # 2. Goal-based recommendations
            goal_recs = await self._generate_goal_based_recommendations(
                session, user, user_context, limit // 3
            )
            recommendations.extend(goal_recs)
            
            # 3. Trending/Popular recommendations
            trending_recs = await self._generate_trending_recommendations(
                session, user, user_context, limit // 3
            )
            recommendations.extend(trending_recs)
            
            # Remove duplicates and sort by relevance
            unique_recs = self._deduplicate_recommendations(recommendations)
            sorted_recs = sorted(unique_recs, key=lambda x: x.relevance_score, reverse=True)
            
            # Save recommendations to database
            saved_recs = await self._save_recommendations(session, user.id, sorted_recs[:limit])
            
            return saved_recs
            
        except Exception as e:
            logger.error(f"Error generating recommendations for {telegram_id}: {e}")
            return []
    
    async def get_user_recommendations(
        self,
        session: AsyncSession,
        telegram_id: str,
        limit: int = 5,
        recommendation_type: Optional[str] = None
    ) -> List[UserRecommendation]:
        """Get user's current recommendations"""
        try:
            user = await self.user_service.get_user_by_telegram_id(session, telegram_id)
            if not user:
                return []
            
            # Build query
            stmt = (
                select(UserRecommendation)
                .options(selectinload(UserRecommendation.resource))
                .where(
                    and_(
                        UserRecommendation.user_id == user.id,
                        UserRecommendation.dismissed == False,
                        or_(
                            UserRecommendation.expires_at.is_(None),
                            UserRecommendation.expires_at > datetime.utcnow()
                        )
                    )
                )
            )
            
            if recommendation_type:
                stmt = stmt.where(UserRecommendation.recommendation_type == recommendation_type)
            
            stmt = stmt.order_by(desc(UserRecommendation.relevance_score)).limit(limit)
            
            result = await session.execute(stmt)
            return result.scalars().all()
            
        except Exception as e:
            logger.error(f"Error getting recommendations for {telegram_id}: {e}")
            return []
    
    async def mark_recommendation_viewed(
        self,
        session: AsyncSession,
        recommendation_id: str,
        telegram_id: str
    ) -> bool:
        """Mark recommendation as viewed"""
        try:
            user = await self.user_service.get_user_by_telegram_id(session, telegram_id)
            if not user:
                return False
            
            stmt = (
                select(UserRecommendation)
                .where(
                    and_(
                        UserRecommendation.id == recommendation_id,
                        UserRecommendation.user_id == user.id
                    )
                )
            )
            result = await session.execute(stmt)
            recommendation = result.scalar_one_or_none()
            
            if recommendation:
                recommendation.viewed = True
                await session.commit()
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error marking recommendation as viewed: {e}")
            await session.rollback()
            return False
    
    async def dismiss_recommendation(
        self,
        session: AsyncSession,
        recommendation_id: str,
        telegram_id: str
    ) -> bool:
        """Dismiss a recommendation"""
        try:
            user = await self.user_service.get_user_by_telegram_id(session, telegram_id)
            if not user:
                return False
            
            stmt = (
                select(UserRecommendation)
                .where(
                    and_(
                        UserRecommendation.id == recommendation_id,
                        UserRecommendation.user_id == user.id
                    )
                )
            )
            result = await session.execute(stmt)
            recommendation = result.scalar_one_or_none()
            
            if recommendation:
                recommendation.dismissed = True
                await session.commit()
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error dismissing recommendation: {e}")
            await session.rollback()
            return False
    
    async def rate_recommendation(
        self,
        session: AsyncSession,
        recommendation_id: str,
        telegram_id: str,
        rating: int
    ) -> bool:
        """Rate a recommendation (1-5 stars)"""
        try:
            if rating < 1 or rating > 5:
                return False
            
            user = await self.user_service.get_user_by_telegram_id(session, telegram_id)
            if not user:
                return False
            
            stmt = (
                select(UserRecommendation)
                .where(
                    and_(
                        UserRecommendation.id == recommendation_id,
                        UserRecommendation.user_id == user.id
                    )
                )
            )
            result = await session.execute(stmt)
            recommendation = result.scalar_one_or_none()
            
            if recommendation:
                recommendation.user_feedback = rating
                await session.commit()
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error rating recommendation: {e}")
            await session.rollback()
            return False
    
    async def _build_user_context(self, session: AsyncSession, user: User) -> Dict[str, Any]:
        """Build comprehensive user context for recommendations"""
        try:
            # Get user skills
            user_skills = await self.user_service.get_user_skills(session, user.telegram_id)
            skills_data = [
                {
                    'name': us.skill.name,
                    'category': us.skill.category,
                    'proficiency': us.proficiency_level,
                    'target_level': us.target_level
                }
                for us in user_skills
            ]
            
            # Get user goals
            from services.goal_service import GoalService
            goal_service = GoalService()
            goals = await goal_service.get_user_goals(session, user.telegram_id, status='active')
            goals_data = [
                {
                    'title': goal.title,
                    'category': goal.category,
                    'deadline': goal.time_bound_deadline.isoformat(),
                    'progress': goal.progress_percentage
                }
                for goal in goals
            ]
            
            # Get learning progress
            progress_stmt = (
                select(LearningProgress)
                .options(selectinload(LearningProgress.resource))
                .where(LearningProgress.user_id == user.id)
                .order_by(desc(LearningProgress.last_accessed))
                .limit(10)
            )
            progress_result = await session.execute(progress_stmt)
            learning_progress = progress_result.scalars().all()
            
            progress_data = [
                {
                    'resource_title': lp.resource.title,
                    'resource_type': lp.resource.resource_type,
                    'status': lp.status,
                    'progress': lp.progress_percentage,
                    'skills': lp.resource.skills
                }
                for lp in learning_progress
            ]
            
            return {
                'user_profile': {
                    'current_role': user.current_role,
                    'industry': user.industry,
                    'experience_level': user.experience_level,
                    'location': user.location
                },
                'skills': skills_data,
                'goals': goals_data,
                'learning_progress': progress_data,
                'preferences': user.preferences
            }
            
        except Exception as e:
            logger.error(f"Error building user context: {e}")
            return {}
    
    async def _generate_skill_gap_recommendations(
        self,
        session: AsyncSession,
        user: User,
        context: Dict[str, Any],
        limit: int
    ) -> List[Dict[str, Any]]:
        """Generate recommendations based on skill gaps"""
        try:
            recommendations = []
            
            # Identify skill gaps
            skills = context.get('skills', [])
            skill_gaps = [
                skill for skill in skills 
                if skill['proficiency'] < skill.get('target_level', 8)
            ]
            
            # Get resources for skill gaps
            for skill_gap in skill_gaps[:limit]:
                skill_name = skill_gap['name']
                
                # Find relevant resources
                stmt = (
                    select(LearningResource)
                    .where(
                        and_(
                            LearningResource.skills.contains([skill_name]),
                            LearningResource.difficulty_level == self._get_appropriate_difficulty(
                                skill_gap['proficiency']
                            )
                        )
                    )
                    .order_by(desc(LearningResource.rating))
                    .limit(2)
                )
                result = await session.execute(stmt)
                resources = result.scalars().all()
                
                for resource in resources:
                    relevance_score = self._calculate_skill_gap_relevance(skill_gap, resource)
                    
                    recommendations.append({
                        'resource': resource,
                        'relevance_score': relevance_score,
                        'confidence_score': 0.8,
                        'recommendation_type': 'skill_gap',
                        'recommendation_reason': f"Improve {skill_name} from level {skill_gap['proficiency']} to {skill_gap.get('target_level', 8)}",
                        'generated_by': 'skill_gap_analysis'
                    })
            
            return recommendations
            
        except Exception as e:
            logger.error(f"Error generating skill gap recommendations: {e}")
            return []
    
    async def _generate_goal_based_recommendations(
        self,
        session: AsyncSession,
        user: User,
        context: Dict[str, Any],
        limit: int
    ) -> List[Dict[str, Any]]:
        """Generate recommendations based on user goals"""
        try:
            recommendations = []
            goals = context.get('goals', [])
            
            for goal in goals[:limit]:
                # Use AI to analyze goal and suggest resources
                goal_analysis = await self._analyze_goal_for_resources(goal, context)
                
                if goal_analysis:
                    # Find resources matching the analysis
                    search_terms = goal_analysis.get('skills', []) + goal_analysis.get('topics', [])
                    
                    for term in search_terms[:2]:  # Limit to avoid too many queries
                        stmt = (
                            select(LearningResource)
                            .where(
                                or_(
                                    LearningResource.skills.contains([term]),
                                    LearningResource.topics.contains([term]),
                                    LearningResource.title.ilike(f'%{term}%')
                                )
                            )
                            .order_by(desc(LearningResource.popularity_score))
                            .limit(2)
                        )
                        result = await session.execute(stmt)
                        resources = result.scalars().all()
                        
                        for resource in resources:
                            relevance_score = self._calculate_goal_relevance(goal, resource, goal_analysis)
                            
                            recommendations.append({
                                'resource': resource,
                                'relevance_score': relevance_score,
                                'confidence_score': 0.7,
                                'recommendation_type': 'career_goal',
                                'recommendation_reason': f"Supports your goal: {goal['title']}",
                                'generated_by': 'goal_analysis'
                            })
            
            return recommendations
            
        except Exception as e:
            logger.error(f"Error generating goal-based recommendations: {e}")
            return []
    
    async def _generate_trending_recommendations(
        self,
        session: AsyncSession,
        user: User,
        context: Dict[str, Any],
        limit: int
    ) -> List[Dict[str, Any]]:
        """Generate trending/popular recommendations"""
        try:
            recommendations = []
            
            # Get trending resources in user's industry
            industry = context.get('user_profile', {}).get('industry')
            
            stmt = (
                select(LearningResource)
                .where(
                    and_(
                        LearningResource.industry == industry if industry else True,
                        LearningResource.rating >= 4.0,
                        LearningResource.review_count >= 10
                    )
                )
                .order_by(desc(LearningResource.popularity_score))
                .limit(limit)
            )
            result = await session.execute(stmt)
            resources = result.scalars().all()
            
            for resource in resources:
                relevance_score = self._calculate_trending_relevance(resource, context)
                
                recommendations.append({
                    'resource': resource,
                    'relevance_score': relevance_score,
                    'confidence_score': 0.6,
                    'recommendation_type': 'trending',
                    'recommendation_reason': f"Popular in {industry or 'your field'}",
                    'generated_by': 'trending_analysis'
                })
            
            return recommendations
            
        except Exception as e:
            logger.error(f"Error generating trending recommendations: {e}")
            return []
    
    async def _analyze_goal_for_resources(
        self,
        goal: Dict[str, Any],
        context: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Use AI to analyze goal and suggest relevant skills/topics"""
        try:
            analysis_prompt = f"""
            Analyze this career goal and suggest relevant skills and learning topics:
            
            Goal: {goal['title']}
            Category: {goal['category']}
            User Context: {context.get('user_profile', {})}
            
            Respond in JSON format:
            {{
                "skills": ["skill1", "skill2", "skill3"],
                "topics": ["topic1", "topic2"],
                "difficulty_level": "beginner|intermediate|advanced",
                "priority": "high|medium|low"
            }}
            """
            
            response = await self.openai_client.chat.completions.create(
                model=settings.openai_model,
                messages=[{"role": "user", "content": analysis_prompt}],
                max_tokens=300,
                temperature=0.3
            )
            
            return json.loads(response.choices[0].message.content)
            
        except Exception as e:
            logger.error(f"Error analyzing goal for resources: {e}")
            return None
    
    def _get_appropriate_difficulty(self, proficiency_level: int) -> str:
        """Get appropriate difficulty level based on proficiency"""
        if proficiency_level <= 3:
            return "beginner"
        elif proficiency_level <= 6:
            return "intermediate"
        else:
            return "advanced"
    
    def _calculate_skill_gap_relevance(self, skill_gap: Dict[str, Any], resource: LearningResource) -> float:
        """Calculate relevance score for skill gap recommendations"""
        base_score = 0.7
        
        # Boost if exact skill match
        if skill_gap['name'].lower() in [s.lower() for s in resource.skills]:
            base_score += 0.2
        
        # Boost based on rating
        if resource.rating:
            base_score += (resource.rating - 3.0) * 0.1
        
        # Adjust based on difficulty appropriateness
        expected_difficulty = self._get_appropriate_difficulty(skill_gap['proficiency'])
        if resource.difficulty_level == expected_difficulty:
            base_score += 0.1
        
        return min(1.0, base_score)
    
    def _calculate_goal_relevance(
        self,
        goal: Dict[str, Any],
        resource: LearningResource,
        analysis: Dict[str, Any]
    ) -> float:
        """Calculate relevance score for goal-based recommendations"""
        base_score = 0.6
        
        # Check skill overlap
        suggested_skills = analysis.get('skills', [])
        skill_overlap = len(set(suggested_skills) & set(resource.skills))
        base_score += skill_overlap * 0.1
        
        # Check topic overlap
        suggested_topics = analysis.get('topics', [])
        topic_overlap = len(set(suggested_topics) & set(resource.topics))
        base_score += topic_overlap * 0.1
        
        # Boost based on priority
        if analysis.get('priority') == 'high':
            base_score += 0.1
        
        return min(1.0, base_score)
    
    def _calculate_trending_relevance(
        self,
        resource: LearningResource,
        context: Dict[str, Any]
    ) -> float:
        """Calculate relevance score for trending recommendations"""
        base_score = 0.5
        
        # Boost based on user's skills
        user_skills = [s['name'] for s in context.get('skills', [])]
        skill_overlap = len(set(user_skills) & set(resource.skills))
        base_score += skill_overlap * 0.1
        
        # Boost based on popularity
        if resource.popularity_score:
            base_score += min(0.2, resource.popularity_score / 100)
        
        return min(1.0, base_score)
    
    def _deduplicate_recommendations(
        self,
        recommendations: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Remove duplicate recommendations"""
        seen_resources = set()
        unique_recs = []
        
        for rec in recommendations:
            resource_id = rec['resource'].id
            if resource_id not in seen_resources:
                seen_resources.add(resource_id)
                unique_recs.append(rec)
        
        return unique_recs
    
    async def _save_recommendations(
        self,
        session: AsyncSession,
        user_id: str,
        recommendations: List[Dict[str, Any]]
    ) -> List[UserRecommendation]:
        """Save recommendations to database"""
        try:
            saved_recs = []
            expires_at = datetime.utcnow() + timedelta(hours=settings.recommendation_refresh_hours)
            
            for rec_data in recommendations:
                recommendation = UserRecommendation(
                    user_id=user_id,
                    resource_id=rec_data['resource'].id,
                    relevance_score=rec_data['relevance_score'],
                    confidence_score=rec_data['confidence_score'],
                    recommendation_type=rec_data['recommendation_type'],
                    recommendation_reason=rec_data['recommendation_reason'],
                    generated_by=rec_data['generated_by'],
                    expires_at=expires_at
                )
                
                session.add(recommendation)
                saved_recs.append(recommendation)
            
            await session.commit()
            
            # Refresh to get the resource relationships
            for rec in saved_recs:
                await session.refresh(rec)
            
            return saved_recs
            
        except Exception as e:
            logger.error(f"Error saving recommendations: {e}")
            await session.rollback()
            return []
    
    async def _get_recent_recommendations(
        self,
        session: AsyncSession,
        user_id: str,
        limit: int
    ) -> List[UserRecommendation]:
        """Get recent non-expired recommendations"""
        try:
            cutoff_time = datetime.utcnow() - timedelta(hours=settings.recommendation_refresh_hours)
            
            stmt = (
                select(UserRecommendation)
                .options(selectinload(UserRecommendation.resource))
                .where(
                    and_(
                        UserRecommendation.user_id == user_id,
                        UserRecommendation.created_at > cutoff_time,
                        UserRecommendation.dismissed == False
                    )
                )
                .order_by(desc(UserRecommendation.relevance_score))
                .limit(limit)
            )
            result = await session.execute(stmt)
            return result.scalars().all()
            
        except Exception as e:
            logger.error(f"Error getting recent recommendations: {e}")
            return []