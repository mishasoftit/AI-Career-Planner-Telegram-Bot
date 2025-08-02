"""
Conversation service for handling AI-powered conversations
"""
import json
import asyncio
from typing import Optional, Dict, Any, List
from dataclasses import dataclass
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from telegram import InlineKeyboardMarkup
from loguru import logger
import openai

from models.database import User, ConversationHistory
from config.settings import settings
from database.connection import cache_manager
from services.user_service import UserService


@dataclass
class ConversationResponse:
    """Response from conversation processing"""
    text: str
    keyboard: Optional[InlineKeyboardMarkup] = None
    intent: Optional[str] = None
    entities: Optional[Dict[str, Any]] = None
    confidence: Optional[float] = None


class ConversationService:
    """Service for AI-powered conversation handling"""
    
    def __init__(self):
        self.user_service = UserService()
        self.openai_client = openai.AsyncOpenAI(api_key=settings.openai_api_key)
        self.conversation_memory = {}  # In-memory conversation context
    
    async def process_message(
        self, 
        session: AsyncSession, 
        telegram_id: str, 
        message_text: str
    ) -> ConversationResponse:
        """Process user message and generate AI response"""
        try:
            start_time = datetime.utcnow()
            
            # Get user context
            user = await self.user_service.get_user_by_telegram_id(session, telegram_id)
            if not user:
                return ConversationResponse(
                    text="❌ User not found. Please start with /start command."
                )
            
            # Get conversation history
            conversation_history = await self._get_conversation_history(session, telegram_id)
            
            # Analyze message intent and entities
            intent, entities, confidence = await self._analyze_message(message_text, user)
            
            # Generate AI response
            response_text = await self._generate_ai_response(
                message_text, user, conversation_history, intent, entities
            )
            
            # Generate appropriate keyboard if needed
            keyboard = await self._generate_keyboard(intent, entities, user)
            
            # Save conversation to history
            processing_time = (datetime.utcnow() - start_time).total_seconds() * 1000
            await self._save_conversation(
                session, telegram_id, message_text, response_text,
                intent, entities, confidence, int(processing_time)
            )
            
            # Update conversation context
            await self._update_conversation_context(session, telegram_id, intent, entities)
            
            return ConversationResponse(
                text=response_text,
                keyboard=keyboard,
                intent=intent,
                entities=entities,
                confidence=confidence
            )
            
        except Exception as e:
            logger.error(f"Error processing message for {telegram_id}: {e}")
            return ConversationResponse(
                text="❌ Sorry, I encountered an error processing your message. Please try again."
            )
    
    async def _analyze_message(
        self, 
        message_text: str, 
        user: User
    ) -> tuple[Optional[str], Optional[Dict[str, Any]], Optional[float]]:
        """Analyze message to extract intent and entities"""
        try:
            # Create analysis prompt
            analysis_prompt = f"""
            Analyze the following user message and extract:
            1. Intent (goal_setting, skill_assessment, career_advice, progress_check, general_chat, etc.)
            2. Entities (skills, goals, timeframes, etc.)
            3. Confidence score (0-1)
            
            User context:
            - Current role: {user.current_role or 'Not specified'}
            - Industry: {user.industry or 'Not specified'}
            - Experience level: {user.experience_level or 'Not specified'}
            
            Message: "{message_text}"
            
            Respond in JSON format:
            {{
                "intent": "intent_name",
                "entities": {{"entity_type": "entity_value"}},
                "confidence": 0.85
            }}
            """
            
            response = await self.openai_client.chat.completions.create(
                model=settings.openai_model,
                messages=[{"role": "user", "content": analysis_prompt}],
                max_tokens=200,
                temperature=0.3
            )
            
            analysis = json.loads(response.choices[0].message.content)
            return analysis.get("intent"), analysis.get("entities"), analysis.get("confidence")
            
        except Exception as e:
            logger.error(f"Error analyzing message: {e}")
            return "general_chat", {}, 0.5
    
    async def _generate_ai_response(
        self, 
        message_text: str, 
        user: User, 
        conversation_history: List[ConversationHistory],
        intent: Optional[str],
        entities: Optional[Dict[str, Any]]
    ) -> str:
        """Generate AI response using OpenAI"""
        try:
            # Build conversation context
            context_messages = []
            
            # System prompt
            system_prompt = f"""
            You are an AI Career Coach assistant helping users with their professional development.
            
            User Profile:
            - Name: {user.first_name} {user.last_name or ''}
            - Current Role: {user.current_role or 'Not specified'}
            - Industry: {user.industry or 'Not specified'}
            - Experience Level: {user.experience_level or 'Not specified'}
            - Onboarding Completed: {user.onboarding_completed}
            
            Guidelines:
            - Be supportive, encouraging, and professional
            - Provide actionable career advice
            - Ask clarifying questions when needed
            - Use emojis appropriately to make conversations engaging
            - Keep responses concise but informative
            - Focus on SMART goal setting and skill development
            - Suggest specific learning resources when relevant
            
            Current Intent: {intent}
            Extracted Entities: {entities}
            """
            
            context_messages.append({"role": "system", "content": system_prompt})
            
            # Add recent conversation history
            for conv in conversation_history[-5:]:  # Last 5 exchanges
                context_messages.append({"role": "user", "content": conv.message_text})
                context_messages.append({"role": "assistant", "content": conv.response_text})
            
            # Add current message
            context_messages.append({"role": "user", "content": message_text})
            
            # Generate response
            response = await self.openai_client.chat.completions.create(
                model=settings.openai_model,
                messages=context_messages,
                max_tokens=settings.max_tokens,
                temperature=settings.temperature
            )
            
            return response.choices[0].message.content.strip()
            
        except Exception as e:
            logger.error(f"Error generating AI response: {e}")
            return "I'm having trouble processing your request right now. Could you please try again?"
    
    async def _generate_keyboard(
        self, 
        intent: Optional[str], 
        entities: Optional[Dict[str, Any]], 
        user: User
    ) -> Optional[InlineKeyboardMarkup]:
        """Generate appropriate inline keyboard based on intent"""
        from telegram import InlineKeyboardButton, InlineKeyboardMarkup
        
        try:
            if intent == "goal_setting":
                keyboard = InlineKeyboardMarkup([
                    [InlineKeyboardButton("🎯 Create New Goal", callback_data="goal_create")],
                    [InlineKeyboardButton("📊 View My Goals", callback_data="goal_view_all")],
                    [InlineKeyboardButton("🔙 Main Menu", callback_data="main_menu_home")]
                ])
                return keyboard
            
            elif intent == "skill_assessment":
                keyboard = InlineKeyboardMarkup([
                    [InlineKeyboardButton("📝 Assess Skills", callback_data="skill_assess")],
                    [InlineKeyboardButton("📈 View Skill Progress", callback_data="skill_progress")],
                    [InlineKeyboardButton("🔙 Main Menu", callback_data="main_menu_home")]
                ])
                return keyboard
            
            elif intent == "career_advice":
                keyboard = InlineKeyboardMarkup([
                    [InlineKeyboardButton("💡 Get Recommendations", callback_data="rec_refresh")],
                    [InlineKeyboardButton("🎯 Set Career Goal", callback_data="goal_create")],
                    [InlineKeyboardButton("🔙 Main Menu", callback_data="main_menu_home")]
                ])
                return keyboard
            
            elif intent == "progress_check":
                keyboard = InlineKeyboardMarkup([
                    [InlineKeyboardButton("📊 View Progress", callback_data="goal_progress")],
                    [InlineKeyboardButton("🏆 View Achievements", callback_data="achievements")],
                    [InlineKeyboardButton("🔙 Main Menu", callback_data="main_menu_home")]
                ])
                return keyboard
            
            # Default keyboard for general chat
            if not user.onboarding_completed:
                keyboard = InlineKeyboardMarkup([
                    [InlineKeyboardButton("🚀 Complete Onboarding", callback_data="start_onboarding")],
                    [InlineKeyboardButton("❓ Help", callback_data="help")]
                ])
                return keyboard
            
            return None
            
        except Exception as e:
            logger.error(f"Error generating keyboard: {e}")
            return None
    
    async def _get_conversation_history(
        self, 
        session: AsyncSession, 
        telegram_id: str
    ) -> List[ConversationHistory]:
        """Get recent conversation history"""
        try:
            user = await self.user_service.get_user_by_telegram_id(session, telegram_id)
            if not user:
                return []
            
            stmt = (
                select(ConversationHistory)
                .where(ConversationHistory.user_id == user.id)
                .order_by(desc(ConversationHistory.created_at))
                .limit(settings.conversation_memory_limit)
            )
            result = await session.execute(stmt)
            return list(reversed(result.scalars().all()))  # Reverse to get chronological order
            
        except Exception as e:
            logger.error(f"Error getting conversation history: {e}")
            return []
    
    async def _save_conversation(
        self,
        session: AsyncSession,
        telegram_id: str,
        message_text: str,
        response_text: str,
        intent: Optional[str],
        entities: Optional[Dict[str, Any]],
        confidence: Optional[float],
        processing_time_ms: int
    ):
        """Save conversation to database"""
        try:
            user = await self.user_service.get_user_by_telegram_id(session, telegram_id)
            if not user:
                return
            
            # Get next sequence number
            last_conv_stmt = (
                select(ConversationHistory.message_sequence)
                .where(ConversationHistory.user_id == user.id)
                .order_by(desc(ConversationHistory.message_sequence))
                .limit(1)
            )
            result = await session.execute(last_conv_stmt)
            last_sequence = result.scalar_one_or_none() or 0
            
            conversation = ConversationHistory(
                user_id=user.id,
                message_text=message_text,
                response_text=response_text,
                intent=intent,
                entities=entities or {},
                confidence_score=confidence,
                processing_time_ms=processing_time_ms,
                message_sequence=last_sequence + 1,
                conversation_session_id=f"{telegram_id}_{datetime.utcnow().strftime('%Y%m%d')}"
            )
            
            session.add(conversation)
            await session.commit()
            
        except Exception as e:
            logger.error(f"Error saving conversation: {e}")
            await session.rollback()
    
    async def _update_conversation_context(
        self,
        session: AsyncSession,
        telegram_id: str,
        intent: Optional[str],
        entities: Optional[Dict[str, Any]]
    ):
        """Update user's conversation context"""
        try:
            context = {
                "last_intent": intent,
                "last_entities": entities,
                "updated_at": datetime.utcnow().isoformat()
            }
            
            await self.user_service.update_conversation_context(
                session, telegram_id, context
            )
            
        except Exception as e:
            logger.error(f"Error updating conversation context: {e}")
    
    async def get_conversation_summary(
        self, 
        session: AsyncSession, 
        telegram_id: str, 
        days: int = 7
    ) -> Optional[str]:
        """Generate conversation summary for the past N days"""
        try:
            user = await self.user_service.get_user_by_telegram_id(session, telegram_id)
            if not user:
                return None
            
            # Get conversations from the past N days
            from datetime import timedelta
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
                return "No recent conversations found."
            
            # Create summary prompt
            conv_text = "\n".join([
                f"User: {conv.message_text}\nAssistant: {conv.response_text}"
                for conv in conversations[-10:]  # Last 10 exchanges
            ])
            
            summary_prompt = f"""
            Summarize the following conversation history for a career coaching session:
            
            {conv_text}
            
            Provide a brief summary highlighting:
            - Main topics discussed
            - Goals mentioned or set
            - Key insights or advice given
            - Next steps or action items
            
            Keep it concise and professional.
            """
            
            response = await self.openai_client.chat.completions.create(
                model=settings.openai_model,
                messages=[{"role": "user", "content": summary_prompt}],
                max_tokens=300,
                temperature=0.3
            )
            
            return response.choices[0].message.content.strip()
            
        except Exception as e:
            logger.error(f"Error generating conversation summary: {e}")
            return None