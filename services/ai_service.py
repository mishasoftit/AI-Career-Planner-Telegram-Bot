"""
AI service for advanced AI/ML features including career insights and predictions
"""
import json
import asyncio
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from loguru import logger
import openai
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from config.settings import settings
from services.user_service import UserService
from services.goal_service import GoalService
from models.database import User, Goal, UserSkill, LearningResource, ConversationHistory
from database.connection import cache_manager


class AIService:
    """Service for AI-powered features and insights"""
    
    def __init__(self):
        self.user_service = UserService()
        self.goal_service = GoalService()
        self.openai_client = openai.AsyncOpenAI(api_key=settings.openai_api_key)
        self.vectorizer = TfidfVectorizer(max_features=1000, stop_words='english')
    
    async def generate_career_insights(
        self,
        session: AsyncSession,
        telegram_id: str
    ) -> Dict[str, Any]:
        """Generate personalized career insights using AI"""
        try:
            user = await self.user_service.get_user_profile(session, telegram_id)
            if not user:
                return {'error': 'User not found'}
            
            # Get user context
            context = await self._build_comprehensive_context(session, user)
            
            # Generate insights using OpenAI
            insights_prompt = f"""
            As an AI career coach, analyze this user's profile and provide personalized career insights:
            
            User Profile:
            - Role: {user.current_role}
            - Industry: {user.industry}
            - Experience: {user.experience_level}
            - Skills: {[skill.skill.name for skill in user.skills[:10]]}
            
            Goals: {context.get('goals', [])}
            Recent Activity: {context.get('recent_activity', 'None')}
            
            Provide insights in JSON format:
            {{
                "career_trajectory": "Analysis of career path and potential directions",
                "skill_gaps": ["skill1", "skill2", "skill3"],
                "market_trends": "Relevant industry trends and opportunities",
                "recommendations": ["actionable recommendation 1", "recommendation 2"],
                "growth_potential": "Assessment of growth opportunities",
                "risk_factors": ["potential challenge 1", "challenge 2"],
                "next_steps": ["immediate action 1", "action 2", "action 3"]
            }}
            """
            
            response = await self.openai_client.chat.completions.create(
                model=settings.openai_model,
                messages=[{"role": "user", "content": insights_prompt}],
                max_tokens=1000,
                temperature=0.7
            )
            
            insights = json.loads(response.choices[0].message.content)
            
            # Add metadata
            insights['generated_at'] = datetime.utcnow().isoformat()
            insights['user_id'] = telegram_id
            
            # Cache insights
            cache_key = f"career_insights:{telegram_id}"
            await cache_manager.set(cache_key, json.dumps(insights), ttl=86400)  # 24 hours
            
            return insights
            
        except Exception as e:
            logger.error(f"Error generating career insights for {telegram_id}: {e}")
            return {'error': 'Failed to generate insights'}
    
    async def predict_goal_success(
        self,
        session: AsyncSession,
        goal_id: str,
        telegram_id: str
    ) -> Dict[str, Any]:
        """Predict the likelihood of goal success using AI"""
        try:
            goal = await self.goal_service.get_goal_by_id(session, goal_id, telegram_id)
            if not goal:
                return {'error': 'Goal not found'}
            
            user = await self.user_service.get_user_by_telegram_id(session, telegram_id)
            context = await self._build_comprehensive_context(session, user)
            
            # Analyze goal using AI
            prediction_prompt = f"""
            Analyze this career goal and predict success likelihood:
            
            Goal: {goal.title}
            Description: {goal.description}
            Deadline: {goal.time_bound_deadline}
            Current Progress: {goal.progress_percentage}%
            
            User Context:
            - Experience Level: {user.experience_level}
            - Current Role: {user.current_role}
            - Skills: {[skill.skill.name for skill in user.skills[:5]]}
            - Previous Goals: {len(context.get('completed_goals', []))} completed
            
            Provide analysis in JSON format:
            {{
                "success_probability": 0.85,
                "confidence_level": "high",
                "key_factors": {{
                    "positive": ["factor1", "factor2"],
                    "negative": ["challenge1", "challenge2"]
                }},
                "recommendations": ["suggestion1", "suggestion2"],
                "timeline_assessment": "realistic|optimistic|challenging",
                "required_resources": ["resource1", "resource2"],
                "milestone_suggestions": ["milestone1", "milestone2"]
            }}
            """
            
            response = await self.openai_client.chat.completions.create(
                model=settings.openai_model,
                messages=[{"role": "user", "content": prediction_prompt}],
                max_tokens=800,
                temperature=0.3
            )
            
            prediction = json.loads(response.choices[0].message.content)
            
            # Update goal with AI insights
            await self.goal_service.update_goal(
                session, goal_id, telegram_id, {
                    'success_probability': prediction['success_probability'],
                    'difficulty_score': 1.0 - prediction['success_probability']
                }
            )
            
            return prediction
            
        except Exception as e:
            logger.error(f"Error predicting goal success for {goal_id}: {e}")
            return {'error': 'Failed to predict goal success'}
    
    async def generate_learning_path(
        self,
        session: AsyncSession,
        telegram_id: str,
        target_skill: str,
        current_level: int = 1,
        target_level: int = 8
    ) -> Dict[str, Any]:
        """Generate personalized learning path for a skill"""
        try:
            user = await self.user_service.get_user_by_telegram_id(session, telegram_id)
            if not user:
                return {'error': 'User not found'}
            
            # Generate learning path using AI
            path_prompt = f"""
            Create a personalized learning path for this skill:
            
            Target Skill: {target_skill}
            Current Level: {current_level}/10
            Target Level: {target_level}/10
            
            User Context:
            - Role: {user.current_role}
            - Experience: {user.experience_level}
            - Industry: {user.industry}
            
            Create a structured learning path in JSON format:
            {{
                "skill": "{target_skill}",
                "duration_weeks": 12,
                "phases": [
                    {{
                        "phase": 1,
                        "title": "Foundation",
                        "duration_weeks": 4,
                        "objectives": ["objective1", "objective2"],
                        "resources": ["resource1", "resource2"],
                        "milestones": ["milestone1", "milestone2"]
                    }}
                ],
                "prerequisites": ["prereq1", "prereq2"],
                "difficulty_progression": "gradual|steep|mixed",
                "time_commitment": "5-10 hours per week",
                "success_metrics": ["metric1", "metric2"]
            }}
            """
            
            response = await self.openai_client.chat.completions.create(
                model=settings.openai_model,
                messages=[{"role": "user", "content": path_prompt}],
                max_tokens=1200,
                temperature=0.5
            )
            
            learning_path = json.loads(response.choices[0].message.content)
            
            # Cache the learning path
            cache_key = f"learning_path:{telegram_id}:{target_skill}"
            await cache_manager.set(cache_key, json.dumps(learning_path), ttl=604800)  # 7 days
            
            return learning_path
            
        except Exception as e:
            logger.error(f"Error generating learning path for {target_skill}: {e}")
            return {'error': 'Failed to generate learning path'}
    
    async def analyze_conversation_sentiment(
        self,
        session: AsyncSession,
        telegram_id: str,
        days: int = 7
    ) -> Dict[str, Any]:
        """Analyze user's conversation sentiment over time"""
        try:
            user = await self.user_service.get_user_by_telegram_id(session, telegram_id)
            if not user:
                return {'error': 'User not found'}
            
            # Get recent conversations
            cutoff_date = datetime.utcnow() - timedelta(days=days)
            stmt = (
                select(ConversationHistory)
                .where(
                    ConversationHistory.user_id == user.id,
                    ConversationHistory.created_at >= cutoff_date
                )
                .order_by(ConversationHistory.created_at)
            )
            result = await session.execute(stmt)
            conversations = result.scalars().all()
            
            if not conversations:
                return {'sentiment': 'neutral', 'confidence': 0.0, 'trend': 'stable'}
            
            # Analyze sentiment using AI
            messages = [conv.message_text for conv in conversations[-20:]]  # Last 20 messages
            combined_text = " ".join(messages)
            
            sentiment_prompt = f"""
            Analyze the sentiment and emotional tone of these user messages from a career coaching context:
            
            Messages: {combined_text}
            
            Provide analysis in JSON format:
            {{
                "overall_sentiment": "positive|neutral|negative",
                "confidence": 0.85,
                "emotional_indicators": {{
                    "motivation": "high|medium|low",
                    "frustration": "high|medium|low",
                    "confidence": "high|medium|low",
                    "engagement": "high|medium|low"
                }},
                "trend": "improving|stable|declining",
                "key_themes": ["theme1", "theme2"],
                "recommendations": ["suggestion1", "suggestion2"]
            }}
            """
            
            response = await self.openai_client.chat.completions.create(
                model=settings.openai_model,
                messages=[{"role": "user", "content": sentiment_prompt}],
                max_tokens=500,
                temperature=0.3
            )
            
            sentiment_analysis = json.loads(response.choices[0].message.content)
            
            return sentiment_analysis
            
        except Exception as e:
            logger.error(f"Error analyzing conversation sentiment for {telegram_id}: {e}")
            return {'error': 'Failed to analyze sentiment'}
    
    async def generate_market_insights(
        self,
        session: AsyncSession,
        industry: str,
        role: str = None
    ) -> Dict[str, Any]:
        """Generate market insights for specific industry/role"""
        try:
            # Check cache first
            cache_key = f"market_insights:{industry}:{role or 'general'}"
            cached_insights = await cache_manager.get(cache_key)
            if cached_insights:
                return json.loads(cached_insights)
            
            # Generate insights using AI
            insights_prompt = f"""
            Provide current market insights and trends for:
            Industry: {industry}
            Role: {role or 'General roles'}
            
            Include information about:
            - Job market trends
            - In-demand skills
            - Salary trends
            - Growth opportunities
            - Emerging technologies
            - Future outlook
            
            Respond in JSON format:
            {{
                "industry": "{industry}",
                "market_health": "strong|moderate|weak",
                "growth_rate": "high|medium|low",
                "in_demand_skills": ["skill1", "skill2", "skill3"],
                "salary_trends": {{
                    "direction": "increasing|stable|decreasing",
                    "percentage_change": "+5%"
                }},
                "opportunities": ["opportunity1", "opportunity2"],
                "challenges": ["challenge1", "challenge2"],
                "emerging_trends": ["trend1", "trend2"],
                "future_outlook": "positive|neutral|concerning",
                "recommendations": ["recommendation1", "recommendation2"]
            }}
            """
            
            response = await self.openai_client.chat.completions.create(
                model=settings.openai_model,
                messages=[{"role": "user", "content": insights_prompt}],
                max_tokens=1000,
                temperature=0.4
            )
            
            insights = json.loads(response.choices[0].message.content)
            insights['generated_at'] = datetime.utcnow().isoformat()
            
            # Cache for 24 hours
            await cache_manager.set(cache_key, json.dumps(insights), ttl=86400)
            
            return insights
            
        except Exception as e:
            logger.error(f"Error generating market insights for {industry}: {e}")
            return {'error': 'Failed to generate market insights'}
    
    async def calculate_skill_similarity(
        self,
        session: AsyncSession,
        user_skills: List[str],
        target_skills: List[str]
    ) -> float:
        """Calculate similarity between user skills and target skills"""
        try:
            if not user_skills or not target_skills:
                return 0.0
            
            # Create skill vectors
            all_skills = list(set(user_skills + target_skills))
            
            if len(all_skills) < 2:
                return 1.0 if user_skills == target_skills else 0.0
            
            # Simple Jaccard similarity
            user_set = set(user_skills)
            target_set = set(target_skills)
            
            intersection = len(user_set.intersection(target_set))
            union = len(user_set.union(target_set))
            
            return intersection / union if union > 0 else 0.0
            
        except Exception as e:
            logger.error(f"Error calculating skill similarity: {e}")
            return 0.0
    
    async def _build_comprehensive_context(
        self,
        session: AsyncSession,
        user: User
    ) -> Dict[str, Any]:
        """Build comprehensive user context for AI analysis"""
        try:
            # Get goals
            goals = await self.goal_service.get_user_goals(session, user.telegram_id)
            completed_goals = [g for g in goals if g.status == 'completed']
            active_goals = [g for g in goals if g.status == 'active']
            
            # Get recent conversation activity
            recent_convs_stmt = (
                select(ConversationHistory)
                .where(ConversationHistory.user_id == user.id)
                .order_by(desc(ConversationHistory.created_at))
                .limit(5)
            )
            result = await session.execute(recent_convs_stmt)
            recent_conversations = result.scalars().all()
            
            return {
                'goals': [{'title': g.title, 'progress': g.progress_percentage} for g in active_goals],
                'completed_goals': [{'title': g.title} for g in completed_goals],
                'recent_activity': [conv.intent for conv in recent_conversations if conv.intent],
                'skill_count': len(user.skills),
                'onboarding_completed': user.onboarding_completed,
                'last_interaction': user.last_interaction.isoformat() if user.last_interaction else None
            }
            
        except Exception as e:
            logger.error(f"Error building comprehensive context: {e}")
            return {}
    
    async def generate_motivational_message(
        self,
        session: AsyncSession,
        telegram_id: str,
        context: str = "general"
    ) -> str:
        """Generate personalized motivational message"""
        try:
            user = await self.user_service.get_user_by_telegram_id(session, telegram_id)
            if not user:
                return "Keep pushing forward! Every step counts toward your success! 💪"
            
            user_context = await self._build_comprehensive_context(session, user)
            
            motivation_prompt = f"""
            Generate a personalized, encouraging message for this user:
            
            Context: {context}
            User: {user.first_name}
            Role: {user.current_role}
            Active Goals: {len(user_context.get('goals', []))}
            Completed Goals: {len(user_context.get('completed_goals', []))}
            
            Create a motivational message that is:
            - Personal and encouraging
            - Relevant to their career journey
            - Action-oriented
            - Positive and uplifting
            - 1-2 sentences max
            
            Include appropriate emojis.
            """
            
            response = await self.openai_client.chat.completions.create(
                model=settings.openai_model,
                messages=[{"role": "user", "content": motivation_prompt}],
                max_tokens=150,
                temperature=0.8
            )
            
            return response.choices[0].message.content.strip()
            
        except Exception as e:
            logger.error(f"Error generating motivational message: {e}")
            return "You're doing great! Keep up the excellent work on your career journey! 🌟"