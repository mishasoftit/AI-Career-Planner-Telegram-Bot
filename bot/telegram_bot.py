"""
Main Telegram Bot implementation for AI Career Planner
"""
import asyncio
from datetime import datetime
from typing import Dict, Any, Optional
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler, CallbackQueryHandler,
    ConversationHandler, filters, ContextTypes
)
from telegram.constants import ParseMode
from loguru import logger

from config.settings import settings
from database.connection import db_manager, get_db_session
from services.user_service import UserService
from services.conversation_service import ConversationService
from services.onboarding_service import OnboardingService
from services.goal_service import GoalService
from services.recommendation_service import RecommendationService
from utils.decorators import rate_limit, error_handler
from utils.keyboards import (
    get_main_menu_keyboard, get_onboarding_keyboard, get_goal_management_keyboard,
    get_recommendation_keyboard, get_progress_keyboard, get_settings_keyboard,
    get_back_keyboard, get_cancel_keyboard, get_confirmation_keyboard
)


class AICareerPlannerBot:
    """Main bot class handling all Telegram interactions"""
    
    def __init__(self):
        self.application = None
        self.user_service = UserService()
        self.conversation_service = ConversationService()
        self.onboarding_service = OnboardingService()
        self.goal_service = GoalService()
        self.recommendation_service = RecommendationService()
        
        # Conversation states
        self.ONBOARDING_STATES = {
            'BASIC_INFO': 1,
            'CAREER_INFO': 2,
            'SKILLS_ASSESSMENT': 3,
            'GOALS_SETUP': 4,
            'PREFERENCES': 5
        }
        
        self.GOAL_STATES = {
            'GOAL_TITLE': 10,
            'GOAL_DESCRIPTION': 11,
            'GOAL_SPECIFIC': 12,
            'GOAL_MEASURABLE': 13,
            'GOAL_ACHIEVABLE': 14,
            'GOAL_RELEVANT': 15,
            'GOAL_TIMEBOUND': 16
        }
    
    async def initialize(self):
        """Initialize the bot application"""
        try:
            # Initialize database
            await db_manager.initialize()
            await db_manager.create_tables()
            
            # Create application
            self.application = Application.builder().token(settings.telegram_bot_token).build()
            
            # Register handlers
            await self._register_handlers()
            
            logger.info("AI Career Planner Bot initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize bot: {e}")
            raise
    
    async def _register_handlers(self):
        """Register all command and message handlers"""
        
        # Command handlers
        self.application.add_handler(CommandHandler("start", self.start_command))
        self.application.add_handler(CommandHandler("help", self.help_command))
        self.application.add_handler(CommandHandler("profile", self.profile_command))
        self.application.add_handler(CommandHandler("goals", self.goals_command))
        self.application.add_handler(CommandHandler("recommendations", self.recommendations_command))
        self.application.add_handler(CommandHandler("progress", self.progress_command))
        self.application.add_handler(CommandHandler("settings", self.settings_command))
        
        # Onboarding conversation handler
        onboarding_handler = ConversationHandler(
            entry_points=[CommandHandler("onboard", self.start_onboarding)],
            states={
                self.ONBOARDING_STATES['BASIC_INFO']: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_basic_info)
                ],
                self.ONBOARDING_STATES['CAREER_INFO']: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_career_info)
                ],
                self.ONBOARDING_STATES['SKILLS_ASSESSMENT']: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_skills_assessment),
                    CallbackQueryHandler(self.handle_skill_rating, pattern=r'^skill_rating_')
                ],
                self.ONBOARDING_STATES['GOALS_SETUP']: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_initial_goals)
                ],
                self.ONBOARDING_STATES['PREFERENCES']: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_preferences)
                ]
            },
            fallbacks=[CommandHandler("cancel", self.cancel_onboarding)]
        )
        self.application.add_handler(onboarding_handler)
        
        # Goal creation conversation handler
        goal_handler = ConversationHandler(
            entry_points=[CommandHandler("create_goal", self.start_goal_creation)],
            states={
                self.GOAL_STATES['GOAL_TITLE']: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_goal_title)
                ],
                self.GOAL_STATES['GOAL_DESCRIPTION']: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_goal_description)
                ],
                self.GOAL_STATES['GOAL_SPECIFIC']: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_goal_specific)
                ],
                self.GOAL_STATES['GOAL_MEASURABLE']: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_goal_measurable)
                ],
                self.GOAL_STATES['GOAL_ACHIEVABLE']: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_goal_achievable)
                ],
                self.GOAL_STATES['GOAL_RELEVANT']: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_goal_relevant)
                ],
                self.GOAL_STATES['GOAL_TIMEBOUND']: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_goal_timebound)
                ]
            },
            fallbacks=[CommandHandler("cancel", self.cancel_goal_creation)]
        )
        self.application.add_handler(goal_handler)
        
        # Callback query handlers
        self.application.add_handler(CallbackQueryHandler(self.handle_main_menu, pattern=r'^main_menu_'))
        self.application.add_handler(CallbackQueryHandler(self.handle_goal_actions, pattern=r'^goal_'))
        self.application.add_handler(CallbackQueryHandler(self.handle_recommendation_actions, pattern=r'^rec_'))
        
        # General message handler for AI conversation
        self.application.add_handler(
            MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_message)
        )
        
        # Error handler
        self.application.add_error_handler(self.error_handler)
    
    @rate_limit
    @error_handler
    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /start command"""
        user = update.effective_user
        
        async with get_db_session() as session:
            # Get or create user
            db_user = await self.user_service.get_or_create_user(
                session, user.id, user.first_name, user.last_name, user.username
            )
            
            if not db_user.onboarding_completed:
                welcome_message = (
                    f"🎯 Welcome to AI Career Planner, {user.first_name}!\n\n"
                    "I'm your personal AI career coach, here to help you:\n"
                    "• 📈 Set and track SMART career goals\n"
                    "• 🎓 Find personalized learning resources\n"
                    "• 💡 Get AI-powered career insights\n"
                    "• 📊 Monitor your professional growth\n\n"
                    "Let's start by getting to know you better!"
                )
                
                keyboard = get_onboarding_keyboard()
                await update.message.reply_text(
                    welcome_message,
                    reply_markup=keyboard,
                    parse_mode=ParseMode.HTML
                )
            else:
                welcome_back_message = (
                    f"👋 Welcome back, {user.first_name}!\n\n"
                    "What would you like to work on today?"
                )
                
                keyboard = get_main_menu_keyboard()
                await update.message.reply_text(
                    welcome_back_message,
                    reply_markup=keyboard,
                    parse_mode=ParseMode.HTML
                )
    
    @rate_limit
    @error_handler
    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /help command"""
        help_text = """
🤖 <b>AI Career Planner - Help</b>

<b>Available Commands:</b>
/start - Start or restart the bot
/help - Show this help message
/profile - View your profile
/goals - Manage your career goals
/recommendations - Get learning recommendations
/progress - View your progress
/settings - Adjust your preferences

<b>Features:</b>
• 🎯 SMART Goal Setting & Tracking
• 🎓 Personalized Learning Recommendations
• 💬 AI-Powered Career Conversations
• 📊 Progress Analytics
• 🔔 Smart Reminders & Notifications
• 📈 Career Insights & Market Trends

<b>Getting Started:</b>
1. Complete your onboarding process
2. Set your first career goal
3. Explore learning recommendations
4. Chat with me about your career!

Need help? Just ask me anything about your career! 💪
        """
        
        await update.message.reply_text(help_text, parse_mode=ParseMode.HTML)
    
    @rate_limit
    @error_handler
    async def profile_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /profile command"""
        user_id = update.effective_user.id
        
        async with get_db_session() as session:
            user_profile = await self.user_service.get_user_profile(session, user_id)
            
            if not user_profile:
                await update.message.reply_text(
                    "❌ Profile not found. Please start with /start to create your profile."
                )
                return
            
            profile_text = await self._format_user_profile(user_profile)
            
            keyboard = InlineKeyboardMarkup([
                [InlineKeyboardButton("✏️ Edit Profile", callback_data="main_menu_edit_profile")],
                [InlineKeyboardButton("🔙 Main Menu", callback_data="main_menu_home")]
            ])
            
            await update.message.reply_text(
                profile_text,
                reply_markup=keyboard,
                parse_mode=ParseMode.HTML
            )
    
    @rate_limit
    @error_handler
    async def goals_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /goals command"""
        user_id = update.effective_user.id
        
        async with get_db_session() as session:
            goals = await self.goal_service.get_user_goals(session, user_id)
            
            if not goals:
                message = (
                    "🎯 <b>Your Goals</b>\n\n"
                    "You haven't set any goals yet! Let's create your first career goal.\n\n"
                    "Goals help you stay focused and track your progress toward success."
                )
                
                keyboard = InlineKeyboardMarkup([
                    [InlineKeyboardButton("➕ Create First Goal", callback_data="goal_create")],
                    [InlineKeyboardButton("🔙 Main Menu", callback_data="main_menu_home")]
                ])
            else:
                goals_text = await self._format_goals_list(goals)
                message = f"🎯 <b>Your Goals</b>\n\n{goals_text}"
                
                keyboard = InlineKeyboardMarkup([
                    [InlineKeyboardButton("➕ Create New Goal", callback_data="goal_create")],
                    [InlineKeyboardButton("📊 View Progress", callback_data="goal_progress")],
                    [InlineKeyboardButton("🔙 Main Menu", callback_data="main_menu_home")]
                ])
            
            await update.message.reply_text(
                message,
                reply_markup=keyboard,
                parse_mode=ParseMode.HTML
            )
    
    @rate_limit
    @error_handler
    async def recommendations_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /recommendations command"""
        user_id = update.effective_user.id
        
        async with get_db_session() as session:
            recommendations = await self.recommendation_service.get_user_recommendations(
                session, user_id, limit=5
            )
            
            if not recommendations:
                message = (
                    "💡 <b>Learning Recommendations</b>\n\n"
                    "No recommendations available yet. Complete your profile and set some goals "
                    "to get personalized learning suggestions!"
                )
                
                keyboard = InlineKeyboardMarkup([
                    [InlineKeyboardButton("🔄 Refresh Recommendations", callback_data="rec_refresh")],
                    [InlineKeyboardButton("🔙 Main Menu", callback_data="main_menu_home")]
                ])
            else:
                rec_text = await self._format_recommendations(recommendations)
                message = f"💡 <b>Learning Recommendations</b>\n\n{rec_text}"
                
                keyboard = InlineKeyboardMarkup([
                    [InlineKeyboardButton("🔄 Refresh", callback_data="rec_refresh")],
                    [InlineKeyboardButton("📚 View All", callback_data="rec_view_all")],
                    [InlineKeyboardButton("🔙 Main Menu", callback_data="main_menu_home")]
                ])
            
            await update.message.reply_text(
                message,
                reply_markup=keyboard,
                parse_mode=ParseMode.HTML
            )
    
    @rate_limit
    @error_handler
    async def handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle general messages with AI conversation"""
        user_id = update.effective_user.id
        message_text = update.message.text
        
        async with get_db_session() as session:
            # Process message with AI conversation service
            response = await self.conversation_service.process_message(
                session, user_id, message_text
            )
            
            # Send response
            await update.message.reply_text(
                response.text,
                parse_mode=ParseMode.HTML,
                reply_markup=response.keyboard if response.keyboard else None
            )
    
    async def _format_user_profile(self, user) -> str:
        """Format user profile for display"""
        profile_lines = [
            f"👤 <b>{user.first_name} {user.last_name or ''}</b>",
            f"📧 {user.email or 'Not provided'}",
            f"📍 {user.location or 'Not provided'}",
            f"🏢 {user.current_role or 'Not provided'}",
            f"🏭 {user.industry or 'Not provided'}",
            f"📊 Experience: {user.experience_level or 'Not provided'}",
            f"🌍 Language: {user.language_preference}",
            f"⏰ Timezone: {user.timezone}",
            f"📅 Joined: {user.created_at.strftime('%B %d, %Y')}"
        ]
        
        return "\n".join(profile_lines)
    
    async def _format_goals_list(self, goals) -> str:
        """Format goals list for display"""
        goal_lines = []
        
        for i, goal in enumerate(goals[:5], 1):
            status_emoji = "✅" if goal.status == "completed" else "🎯"
            progress = f"{goal.progress_percentage:.0f}%"
            
            goal_lines.append(
                f"{status_emoji} <b>{goal.title}</b>\n"
                f"   Progress: {progress} | Due: {goal.time_bound_deadline.strftime('%b %d, %Y')}"
            )
        
        if len(goals) > 5:
            goal_lines.append(f"\n... and {len(goals) - 5} more goals")
        
        return "\n\n".join(goal_lines)
    
    async def _format_recommendations(self, recommendations) -> str:
        """Format recommendations for display"""
        rec_lines = []
        
        for i, rec in enumerate(recommendations, 1):
            resource = rec.resource
            score = f"{rec.relevance_score * 100:.0f}%"
            
            rec_lines.append(
                f"{i}. <b>{resource.title}</b>\n"
                f"   📚 {resource.provider} | ⭐ {score} match\n"
                f"   🕒 {resource.duration_hours}h | 💰 {'Free' if resource.cost == 0 else f'${resource.cost}'}"
            )
        
        return "\n\n".join(rec_lines)
    
    async def error_handler(self, update: object, context: ContextTypes.DEFAULT_TYPE):
        """Handle errors"""
        logger.error(f"Exception while handling an update: {context.error}")
        
        if isinstance(update, Update) and update.effective_message:
            await update.effective_message.reply_text(
                "❌ Sorry, something went wrong. Please try again or contact support."
            )
    
    async def start_bot(self):
        """Start the bot"""
        await self.initialize()
        
        if settings.telegram_webhook_url:
            # Webhook mode for production
            await self.application.run_webhook(
                listen="0.0.0.0",
                port=8000,
                webhook_url=settings.telegram_webhook_url
            )
        else:
            # Polling mode for development
            await self.application.run_polling(drop_pending_updates=True)
    
    async def stop_bot(self):
        """Stop the bot and cleanup"""
        if self.application:
            await self.application.stop()
        
        await db_manager.close()
        logger.info("Bot stopped successfully")


# Onboarding conversation handlers
    @rate_limit
    @error_handler
    async def start_onboarding(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Start onboarding process"""
        user_id = update.effective_user.id
        
        async with get_db_session() as session:
            result = await self.onboarding_service.start_onboarding(session, str(user_id))
            
            if result['success']:
                await update.message.reply_text(
                    result['message'],
                    reply_markup=result.get('keyboard'),
                    parse_mode=ParseMode.HTML
                )
                return result.get('next_state', self.ONBOARDING_STATES['BASIC_INFO'])
            else:
                await update.message.reply_text(result['message'])
                return ConversationHandler.END
    
    @rate_limit
    @error_handler
    async def handle_basic_info(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle basic info during onboarding"""
        user_id = update.effective_user.id
        user_input = update.message.text
        
        async with get_db_session() as session:
            result = await self.onboarding_service.process_basic_info(
                session, str(user_id), user_input
            )
            
            await update.message.reply_text(
                result['message'],
                reply_markup=result.get('keyboard'),
                parse_mode=ParseMode.HTML
            )
            
            if result['success']:
                if result.get('stay_in_state'):
                    return self.ONBOARDING_STATES['BASIC_INFO']
                else:
                    return result.get('next_state', self.ONBOARDING_STATES['CAREER_INFO'])
            else:
                return self.ONBOARDING_STATES['BASIC_INFO']
    
    @rate_limit
    @error_handler
    async def handle_career_info(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle career info during onboarding"""
        user_id = update.effective_user.id
        user_input = update.message.text
        
        async with get_db_session() as session:
            result = await self.onboarding_service.process_career_info(
                session, str(user_id), user_input
            )
            
            await update.message.reply_text(
                result['message'],
                reply_markup=result.get('keyboard'),
                parse_mode=ParseMode.HTML
            )
            
            if result['success']:
                if result.get('stay_in_state'):
                    return self.ONBOARDING_STATES['CAREER_INFO']
                else:
                    return result.get('next_state', self.ONBOARDING_STATES['SKILLS_ASSESSMENT'])
            else:
                return self.ONBOARDING_STATES['CAREER_INFO']
    
    @rate_limit
    @error_handler
    async def handle_skills_assessment(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle skills assessment during onboarding"""
        user_id = update.effective_user.id
        user_input = update.message.text
        
        async with get_db_session() as session:
            result = await self.onboarding_service.process_skills_assessment(
                session, str(user_id), user_input
            )
            
            await update.message.reply_text(
                result['message'],
                reply_markup=result.get('keyboard'),
                parse_mode=ParseMode.HTML
            )
            
            if result['success']:
                return result.get('next_state', self.ONBOARDING_STATES['GOALS_SETUP'])
            else:
                return self.ONBOARDING_STATES['SKILLS_ASSESSMENT']
    
    @rate_limit
    @error_handler
    async def handle_skill_rating(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle skill rating callback"""
        query = update.callback_query
        await query.answer()
        
        # Parse callback data: skill_rating_skillname_rating
        callback_data = query.data
        parts = callback_data.split('_')
        
        if len(parts) >= 4:
            skill_name = '_'.join(parts[2:-1])  # Handle skill names with underscores
            rating = int(parts[-1])
            
            user_id = update.effective_user.id
            
            async with get_db_session() as session:
                success = await self.user_service.add_user_skill(
                    session, str(user_id), skill_name, rating
                )
                
                if success:
                    await query.edit_message_text(
                        f"✅ Skill '{skill_name}' rated as level {rating}/10"
                    )
                else:
                    await query.edit_message_text(
                        "❌ Failed to save skill rating. Please try again."
                    )
        
        return self.ONBOARDING_STATES['SKILLS_ASSESSMENT']
    
    @rate_limit
    @error_handler
    async def handle_initial_goals(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle initial goals setup"""
        user_id = update.effective_user.id
        user_input = update.message.text
        
        async with get_db_session() as session:
            result = await self.onboarding_service.process_initial_goals(
                session, str(user_id), user_input
            )
            
            await update.message.reply_text(
                result['message'],
                reply_markup=result.get('keyboard'),
                parse_mode=ParseMode.HTML
            )
            
            if result['success']:
                return result.get('next_state', self.ONBOARDING_STATES['PREFERENCES'])
            else:
                return self.ONBOARDING_STATES['GOALS_SETUP']
    
    @rate_limit
    @error_handler
    async def handle_preferences(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle preferences setup"""
        user_id = update.effective_user.id
        user_input = update.message.text
        
        async with get_db_session() as session:
            result = await self.onboarding_service.process_preferences(
                session, str(user_id), user_input
            )
            
            await update.message.reply_text(
                result['message'],
                reply_markup=result.get('keyboard'),
                parse_mode=ParseMode.HTML
            )
            
            if result['success'] and result.get('onboarding_complete'):
                return ConversationHandler.END
            else:
                return self.ONBOARDING_STATES['PREFERENCES']
    
    @rate_limit
    @error_handler
    async def cancel_onboarding(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Cancel onboarding process"""
        user_id = update.effective_user.id
        
        async with get_db_session() as session:
            result = await self.onboarding_service.cancel_onboarding(session, str(user_id))
            
            await update.message.reply_text(
                result['message'],
                reply_markup=result.get('keyboard'),
                parse_mode=ParseMode.HTML
            )
        
        return ConversationHandler.END
    
    # Goal creation conversation handlers
    @rate_limit
    @error_handler
    async def start_goal_creation(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Start goal creation process"""
        message = """
🎯 <b>Create a SMART Goal</b>

Let's create a goal that is:
• <b>S</b>pecific - Clear and well-defined
• <b>M</b>easurable - Trackable progress
• <b>A</b>chievable - Realistic and attainable
• <b>R</b>elevant - Aligned with your career
• <b>T</b>ime-bound - Has a deadline

First, what's the title of your goal?
(e.g., "Learn Python Programming", "Get Promoted to Senior Developer")
        """
        
        await update.message.reply_text(
            message.strip(),
            parse_mode=ParseMode.HTML,
            reply_markup=get_cancel_keyboard("cancel_goal_creation")
        )
        
        # Initialize goal creation context
        context.user_data['goal_creation'] = {}
        
        return self.GOAL_STATES['GOAL_TITLE']
    
    @rate_limit
    @error_handler
    async def handle_goal_title(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle goal title input"""
        title = update.message.text.strip()
        
        if len(title) < 5:
            await update.message.reply_text(
                "Please provide a more descriptive title (at least 5 characters)."
            )
            return self.GOAL_STATES['GOAL_TITLE']
        
        context.user_data['goal_creation']['title'] = title
        
        message = f"""
✅ Goal title: "{title}"

Now, provide a brief description of your goal:
(Optional - you can type 'skip' to continue)
        """
        
        await update.message.reply_text(message.strip())
        return self.GOAL_STATES['GOAL_DESCRIPTION']
    
    @rate_limit
    @error_handler
    async def handle_goal_description(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle goal description input"""
        description = update.message.text.strip()
        
        if description.lower() != 'skip':
            context.user_data['goal_creation']['description'] = description
        
        message = """
📋 <b>SPECIFIC Outcome</b>

What specific outcome do you want to achieve?
Be as detailed as possible about what success looks like.

Example: "Complete a Python web development course and build 3 portfolio projects"
        """
        
        await update.message.reply_text(message.strip(), parse_mode=ParseMode.HTML)
        return self.GOAL_STATES['GOAL_SPECIFIC']
    
    @rate_limit
    @error_handler
    async def handle_goal_specific(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle goal specific outcome input"""
        specific_outcome = update.message.text.strip()
        
        if len(specific_outcome) < 10:
            await update.message.reply_text(
                "Please provide more details about your specific outcome (at least 10 characters)."
            )
            return self.GOAL_STATES['GOAL_SPECIFIC']
        
        context.user_data['goal_creation']['specific_outcome'] = specific_outcome
        
        message = """
📊 <b>MEASURABLE Criteria</b>

How will you measure progress toward this goal?
List 2-3 measurable criteria.

Example: "Complete 80% of course modules, Build 3 working projects, Pass final assessment with 85%+"
        """
        
        await update.message.reply_text(message.strip(), parse_mode=ParseMode.HTML)
        return self.GOAL_STATES['GOAL_MEASURABLE']
    
    @rate_limit
    @error_handler
    async def handle_goal_measurable(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle goal measurable criteria input"""
        measurable_text = update.message.text.strip()
        
        # Parse criteria (split by commas or newlines)
        criteria = [c.strip() for c in measurable_text.replace('\n', ',').split(',') if c.strip()]
        
        if len(criteria) < 1:
            await update.message.reply_text(
                "Please provide at least one measurable criterion."
            )
            return self.GOAL_STATES['GOAL_MEASURABLE']
        
        context.user_data['goal_creation']['measurable_criteria'] = criteria
        
        message = """
🎯 <b>ACHIEVABLE Plan</b>

What's your plan to achieve this goal?
Describe the steps you'll take and resources you'll use.

Example: "Dedicate 1 hour daily to studying, use online tutorials, join coding community for support"
        """
        
        await update.message.reply_text(message.strip(), parse_mode=ParseMode.HTML)
        return self.GOAL_STATES['GOAL_ACHIEVABLE']
    
    @rate_limit
    @error_handler
    async def handle_goal_achievable(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle goal achievable plan input"""
        achievable_plan = update.message.text.strip()
        
        if len(achievable_plan) < 10:
            await update.message.reply_text(
                "Please provide more details about your plan (at least 10 characters)."
            )
            return self.GOAL_STATES['GOAL_ACHIEVABLE']
        
        context.user_data['goal_creation']['achievable_plan'] = achievable_plan
        
        message = """
💡 <b>RELEVANT Reason</b>

Why is this goal important to your career?
How does it align with your professional aspirations?

Example: "Python skills will help me transition to data science and increase my job opportunities"
        """
        
        await update.message.reply_text(message.strip(), parse_mode=ParseMode.HTML)
        return self.GOAL_STATES['GOAL_RELEVANT']
    
    @rate_limit
    @error_handler
    async def handle_goal_relevant(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle goal relevant reason input"""
        relevant_reason = update.message.text.strip()
        
        if len(relevant_reason) < 10:
            await update.message.reply_text(
                "Please explain why this goal is relevant to your career (at least 10 characters)."
            )
            return self.GOAL_STATES['GOAL_RELEVANT']
        
        context.user_data['goal_creation']['relevant_reason'] = relevant_reason
        
        message = """
⏰ <b>TIME-BOUND Deadline</b>

When do you want to complete this goal?
Please provide a date in format: YYYY-MM-DD

Example: 2024-06-30 (for June 30, 2024)
        """
        
        await update.message.reply_text(message.strip(), parse_mode=ParseMode.HTML)
        return self.GOAL_STATES['GOAL_TIMEBOUND']
    
    @rate_limit
    @error_handler
    async def handle_goal_timebound(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle goal timebound deadline input"""
        from datetime import datetime, date
        
        date_text = update.message.text.strip()
        
        try:
            # Parse date
            deadline = datetime.strptime(date_text, '%Y-%m-%d').date()
            
            # Check if date is in the future
            if deadline <= date.today():
                await update.message.reply_text(
                    "Please provide a future date for your goal deadline."
                )
                return self.GOAL_STATES['GOAL_TIMEBOUND']
            
        except ValueError:
            await update.message.reply_text(
                "Please provide a valid date in YYYY-MM-DD format (e.g., 2024-06-30)."
            )
            return self.GOAL_STATES['GOAL_TIMEBOUND']
        
        # Save goal
        user_id = update.effective_user.id
        goal_data = context.user_data['goal_creation']
        goal_data['time_bound_deadline'] = deadline
        
        async with get_db_session() as session:
            goal = await self.goal_service.create_goal(session, str(user_id), goal_data)
            
            if goal:
                message = f"""
🎉 <b>Goal Created Successfully!</b>

<b>Title:</b> {goal.title}
<b>Deadline:</b> {goal.time_bound_deadline.strftime('%B %d, %Y')}
<b>Priority:</b> {goal.priority.title()}

Your SMART goal has been saved and you can start tracking your progress!
                """
                
                keyboard = get_goal_management_keyboard(str(goal.id))
                await update.message.reply_text(
                    message.strip(),
                    reply_markup=keyboard,
                    parse_mode=ParseMode.HTML
                )
            else:
                await update.message.reply_text(
                    "❌ Failed to create goal. Please try again."
                )
        
        # Clear context
        context.user_data.pop('goal_creation', None)
        return ConversationHandler.END
    
    @rate_limit
    @error_handler
    async def cancel_goal_creation(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Cancel goal creation process"""
        context.user_data.pop('goal_creation', None)
        
        await update.message.reply_text(
            "❌ Goal creation cancelled. You can start again anytime with /create_goal",
            reply_markup=get_main_menu_keyboard()
        )
        
        return ConversationHandler.END
    
    # Callback query handlers
    @rate_limit
    @error_handler
    async def handle_main_menu(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle main menu callbacks"""
        query = update.callback_query
        await query.answer()
        
        callback_data = query.data
        user_id = update.effective_user.id
        
        if callback_data == "main_menu_home":
            keyboard = get_main_menu_keyboard()
            await query.edit_message_text(
                "🏠 <b>Main Menu</b>\n\nWhat would you like to do?",
                reply_markup=keyboard,
                parse_mode=ParseMode.HTML
            )
        
        elif callback_data == "main_menu_goals":
            await self.goals_command(update, context)
        
        elif callback_data == "main_menu_recommendations":
            await self.recommendations_command(update, context)
        
        elif callback_data == "main_menu_profile":
            await self.profile_command(update, context)
        
        elif callback_data == "main_menu_progress":
            await self.progress_command(update, context)
        
        elif callback_data == "main_menu_settings":
            await self.settings_command(update, context)
        
        elif callback_data == "main_menu_help":
            await self.help_command(update, context)
    
    @rate_limit
    @error_handler
    async def handle_goal_actions(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle goal-related callbacks"""
        query = update.callback_query
        await query.answer()
        
        callback_data = query.data
        user_id = update.effective_user.id
        
        if callback_data == "goal_create":
            # Start goal creation conversation
            await query.message.reply_text(
                "Starting goal creation process..."
            )
            await self.start_goal_creation(update, context)
        
        elif callback_data.startswith("goal_edit_"):
            goal_id = callback_data.split("_", 2)[2]
            await query.edit_message_text(
                "🚧 Goal editing feature coming soon!",
                reply_markup=get_back_keyboard("main_menu_goals")
            )
        
        elif callback_data.startswith("goal_complete_"):
            goal_id = callback_data.split("_", 2)[2]
            
            async with get_db_session() as session:
                success = await self.goal_service.complete_goal(
                    session, goal_id, str(user_id)
                )
                
                if success:
                    await query.edit_message_text(
                        "🎉 Congratulations! Goal marked as completed!",
                        reply_markup=get_main_menu_keyboard()
                    )
                else:
                    await query.edit_message_text(
                        "❌ Failed to complete goal. Please try again.",
                        reply_markup=get_back_keyboard("main_menu_goals")
                    )
        
        elif callback_data.startswith("goal_delete_"):
            goal_id = callback_data.split("_", 2)[2]
            
            # Show confirmation
            keyboard = get_confirmation_keyboard("delete_goal", goal_id)
            await query.edit_message_text(
                "⚠️ Are you sure you want to delete this goal? This action cannot be undone.",
                reply_markup=keyboard
            )
    
    @rate_limit
    @error_handler
    async def handle_recommendation_actions(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle recommendation-related callbacks"""
        query = update.callback_query
        await query.answer()
        
        callback_data = query.data
        user_id = update.effective_user.id
        
        if callback_data == "rec_refresh":
            async with get_db_session() as session:
                recommendations = await self.recommendation_service.generate_recommendations(
                    session, str(user_id), limit=5, force_refresh=True
                )
                
                if recommendations:
                    rec_text = await self._format_recommendations(recommendations)
                    message = f"💡 <b>Fresh Recommendations</b>\n\n{rec_text}"
                    keyboard = get_recommendation_keyboard()
                else:
                    message = "💡 <b>Recommendations</b>\n\nNo recommendations available at the moment. Complete your profile and set goals to get personalized suggestions!"
                    keyboard = get_main_menu_keyboard()
                
                await query.edit_message_text(
                    message,
                    reply_markup=keyboard,
                    parse_mode=ParseMode.HTML
                )
        
        elif callback_data.startswith("rec_like_"):
            rec_id = callback_data.split("_", 2)[2]
            
            async with get_db_session() as session:
                success = await self.recommendation_service.rate_recommendation(
                    session, rec_id, str(user_id), 5
                )
                
                if success:
                    await query.answer("👍 Thanks for your feedback!", show_alert=True)
                else:
                    await query.answer("❌ Failed to save feedback", show_alert=True)
        
        elif callback_data.startswith("rec_dismiss_"):
            rec_id = callback_data.split("_", 2)[2]
            
            async with get_db_session() as session:
                success = await self.recommendation_service.dismiss_recommendation(
                    session, rec_id, str(user_id)
                )
                
                if success:
                    await query.answer("Recommendation dismissed", show_alert=True)
                    # Refresh recommendations view
                    await self.handle_recommendation_actions(update, context)
                else:
                    await query.answer("❌ Failed to dismiss recommendation", show_alert=True)
    
    @rate_limit
    @error_handler
    async def progress_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /progress command"""
        user_id = update.effective_user.id
        
        async with get_db_session() as session:
            # Get goal statistics
            goal_stats = await self.goal_service.get_goal_statistics(session, str(user_id))
            
            if goal_stats:
                message = f"""
📊 <b>Your Progress Overview</b>

🎯 <b>Goals:</b>
• Total Goals: {goal_stats['total_goals']}
• Active Goals: {goal_stats['active_goals']}
• Completed Goals: {goal_stats['completed_goals']}
• Completion Rate: {goal_stats['completion_rate']}%
• Average Progress: {goal_stats['average_progress']}%

Keep up the great work! 💪
                """
            else:
                message = """
📊 <b>Your Progress Overview</b>

No goals found. Create your first goal to start tracking your progress!
                """
            
            keyboard = get_progress_keyboard()
            
            if update.callback_query:
                await update.callback_query.edit_message_text(
                    message.strip(),
                    reply_markup=keyboard,
                    parse_mode=ParseMode.HTML
                )
            else:
                await update.message.reply_text(
                    message.strip(),
                    reply_markup=keyboard,
                    parse_mode=ParseMode.HTML
                )
    
    @rate_limit
    @error_handler
    async def settings_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /settings command"""
        message = """
⚙️ <b>Settings</b>

Customize your AI Career Planner experience:
        """
        
        keyboard = get_settings_keyboard()
        
        if update.callback_query:
            await update.callback_query.edit_message_text(
                message.strip(),
                reply_markup=keyboard,
                parse_mode=ParseMode.HTML
            )
        else:
            await update.message.reply_text(
                message.strip(),
                reply_markup=keyboard,
                parse_mode=ParseMode.HTML
            )