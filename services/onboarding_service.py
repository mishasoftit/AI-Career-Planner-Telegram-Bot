"""
Onboarding service for guiding new users through setup process
"""
from typing import Optional, Dict, Any, List
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from telegram import InlineKeyboardMarkup, InlineKeyboardButton
from loguru import logger

from services.user_service import UserService
from services.goal_service import GoalService
from models.database import User
from database.connection import cache_manager


class OnboardingService:
    """Service for user onboarding process"""
    
    def __init__(self):
        self.user_service = UserService()
        self.goal_service = GoalService()
        
        # Onboarding steps configuration
        self.onboarding_steps = {
            'basic_info': {
                'title': '👤 Basic Information',
                'description': 'Let\'s start with some basic information about you.',
                'fields': ['email', 'age', 'location', 'timezone']
            },
            'career_info': {
                'title': '💼 Career Information',
                'description': 'Tell me about your current career situation.',
                'fields': ['current_role', 'experience_level', 'industry', 'company']
            },
            'skills_assessment': {
                'title': '🎯 Skills Assessment',
                'description': 'Let\'s assess your current skills and identify areas for growth.',
                'fields': ['skills']
            },
            'goals_setup': {
                'title': '🚀 Goal Setting',
                'description': 'What are your main career goals?',
                'fields': ['initial_goals']
            },
            'preferences': {
                'title': '⚙️ Preferences',
                'description': 'Finally, let\'s set up your preferences.',
                'fields': ['language_preference', 'notification_preferences']
            }
        }
    
    async def start_onboarding(
        self,
        session: AsyncSession,
        telegram_id: str
    ) -> Dict[str, Any]:
        """Start the onboarding process"""
        try:
            user = await self.user_service.get_user_by_telegram_id(session, telegram_id)
            if not user:
                return {
                    'success': False,
                    'message': 'User not found. Please start with /start command.'
                }
            
            if user.onboarding_completed:
                return {
                    'success': False,
                    'message': 'You have already completed onboarding! Use /profile to view your information.'
                }
            
            # Initialize onboarding context
            onboarding_context = {
                'current_step': 'basic_info',
                'completed_steps': [],
                'data': {},
                'started_at': datetime.utcnow().isoformat()
            }
            
            # Save context
            await self.user_service.update_conversation_context(
                session, telegram_id, {'onboarding': onboarding_context}
            )
            
            # Get first step message
            step_info = self.onboarding_steps['basic_info']
            message = f"""
🎯 <b>Welcome to AI Career Planner!</b>

Let's get you set up with a personalized career coaching experience.

{step_info['title']}
{step_info['description']}

Please provide your email address to get started:
            """
            
            keyboard = InlineKeyboardMarkup([
                [InlineKeyboardButton("❌ Cancel Onboarding", callback_data="cancel_onboarding")]
            ])
            
            return {
                'success': True,
                'message': message.strip(),
                'keyboard': keyboard,
                'next_state': 'BASIC_INFO'
            }
            
        except Exception as e:
            logger.error(f"Error starting onboarding for {telegram_id}: {e}")
            return {
                'success': False,
                'message': 'Sorry, there was an error starting the onboarding process.'
            }
    
    async def process_basic_info(
        self,
        session: AsyncSession,
        telegram_id: str,
        user_input: str
    ) -> Dict[str, Any]:
        """Process basic information step"""
        try:
            user = await self.user_service.get_user_by_telegram_id(session, telegram_id)
            context = user.conversation_context.get('onboarding', {})
            
            # Determine which field we're collecting
            data = context.get('data', {})
            
            if 'email' not in data:
                # Validate email format
                if '@' not in user_input or '.' not in user_input:
                    return {
                        'success': False,
                        'message': 'Please provide a valid email address.',
                        'stay_in_state': True
                    }
                data['email'] = user_input.strip().lower()
                message = "Great! Now, how old are you? (This helps us provide age-appropriate career advice)"
                
            elif 'age' not in data:
                try:
                    age = int(user_input)
                    if age < 16 or age > 100:
                        raise ValueError("Invalid age range")
                    data['age'] = age
                    message = "Perfect! What's your current location? (City, Country)"
                except ValueError:
                    return {
                        'success': False,
                        'message': 'Please provide a valid age (16-100).',
                        'stay_in_state': True
                    }
                    
            elif 'location' not in data:
                data['location'] = user_input.strip()
                message = "Thanks! What's your timezone? (e.g., UTC, EST, PST, Europe/London)"
                
            elif 'timezone' not in data:
                data['timezone'] = user_input.strip()
                
                # Update user profile with basic info
                await self.user_service.update_user_profile(session, telegram_id, {
                    'email': data['email'],
                    'age': data['age'],
                    'location': data['location'],
                    'timezone': data['timezone']
                })
                
                # Move to next step
                context['current_step'] = 'career_info'
                context['completed_steps'].append('basic_info')
                context['data'] = data
                
                await self.user_service.update_conversation_context(
                    session, telegram_id, {'onboarding': context}
                )
                
                step_info = self.onboarding_steps['career_info']
                message = f"""
✅ Basic information saved!

{step_info['title']}
{step_info['description']}

What is your current job title or role?
                """
                
                return {
                    'success': True,
                    'message': message.strip(),
                    'next_state': 'CAREER_INFO'
                }
            
            # Update context and continue in same state
            context['data'] = data
            await self.user_service.update_conversation_context(
                session, telegram_id, {'onboarding': context}
            )
            
            return {
                'success': True,
                'message': message,
                'stay_in_state': True
            }
            
        except Exception as e:
            logger.error(f"Error processing basic info for {telegram_id}: {e}")
            return {
                'success': False,
                'message': 'Sorry, there was an error processing your information.'
            }
    
    async def process_career_info(
        self,
        session: AsyncSession,
        telegram_id: str,
        user_input: str
    ) -> Dict[str, Any]:
        """Process career information step"""
        try:
            user = await self.user_service.get_user_by_telegram_id(session, telegram_id)
            context = user.conversation_context.get('onboarding', {})
            data = context.get('data', {})
            
            if 'current_role' not in data:
                data['current_role'] = user_input.strip()
                message = "What's your experience level?\n\n1️⃣ Entry Level (0-2 years)\n2️⃣ Mid Level (3-5 years)\n3️⃣ Senior Level (6-10 years)\n4️⃣ Executive Level (10+ years)\n\nJust type the number:"
                
            elif 'experience_level' not in data:
                experience_map = {
                    '1': 'entry', '2': 'mid', '3': 'senior', '4': 'executive'
                }
                if user_input.strip() not in experience_map:
                    return {
                        'success': False,
                        'message': 'Please choose a number from 1-4.',
                        'stay_in_state': True
                    }
                data['experience_level'] = experience_map[user_input.strip()]
                message = "What industry do you work in? (e.g., Technology, Healthcare, Finance, Education)"
                
            elif 'industry' not in data:
                data['industry'] = user_input.strip()
                message = "What company do you currently work for? (Optional - you can type 'skip')"
                
            elif 'company' not in data:
                if user_input.strip().lower() != 'skip':
                    data['company'] = user_input.strip()
                
                # Update user profile with career info
                career_data = {
                    'current_role': data['current_role'],
                    'experience_level': data['experience_level'],
                    'industry': data['industry']
                }
                if 'company' in data:
                    career_data['company'] = data['company']
                
                await self.user_service.update_user_profile(session, telegram_id, career_data)
                
                # Move to next step
                context['current_step'] = 'skills_assessment'
                context['completed_steps'].append('career_info')
                context['data'] = data
                
                await self.user_service.update_conversation_context(
                    session, telegram_id, {'onboarding': context}
                )
                
                step_info = self.onboarding_steps['skills_assessment']
                message = f"""
✅ Career information saved!

{step_info['title']}
{step_info['description']}

Please list 3-5 of your key skills, separated by commas:
(e.g., Python, Project Management, Data Analysis, Communication)
                """
                
                return {
                    'success': True,
                    'message': message.strip(),
                    'next_state': 'SKILLS_ASSESSMENT'
                }
            
            # Update context and continue
            context['data'] = data
            await self.user_service.update_conversation_context(
                session, telegram_id, {'onboarding': context}
            )
            
            return {
                'success': True,
                'message': message,
                'stay_in_state': True
            }
            
        except Exception as e:
            logger.error(f"Error processing career info for {telegram_id}: {e}")
            return {
                'success': False,
                'message': 'Sorry, there was an error processing your career information.'
            }
    
    async def process_skills_assessment(
        self,
        session: AsyncSession,
        telegram_id: str,
        user_input: str
    ) -> Dict[str, Any]:
        """Process skills assessment step"""
        try:
            # Parse skills from input
            skills = [skill.strip() for skill in user_input.split(',') if skill.strip()]
            
            if len(skills) < 2:
                return {
                    'success': False,
                    'message': 'Please provide at least 2 skills, separated by commas.',
                    'stay_in_state': True
                }
            
            # Add skills to user profile (with default proficiency)
            for skill in skills:
                await self.user_service.add_user_skill(
                    session, telegram_id, skill, proficiency_level=5  # Default mid-level
                )
            
            # Update onboarding context
            user = await self.user_service.get_user_by_telegram_id(session, telegram_id)
            context = user.conversation_context.get('onboarding', {})
            context['current_step'] = 'goals_setup'
            context['completed_steps'].append('skills_assessment')
            context['data']['skills'] = skills
            
            await self.user_service.update_conversation_context(
                session, telegram_id, {'onboarding': context}
            )
            
            step_info = self.onboarding_steps['goals_setup']
            message = f"""
✅ Skills added to your profile!

{step_info['title']}
{step_info['description']}

What is your main career goal for the next 6-12 months?
(Be as specific as possible - this will help me provide better guidance)
            """
            
            return {
                'success': True,
                'message': message.strip(),
                'next_state': 'GOALS_SETUP'
            }
            
        except Exception as e:
            logger.error(f"Error processing skills assessment for {telegram_id}: {e}")
            return {
                'success': False,
                'message': 'Sorry, there was an error processing your skills.'
            }
    
    async def process_initial_goals(
        self,
        session: AsyncSession,
        telegram_id: str,
        user_input: str
    ) -> Dict[str, Any]:
        """Process initial goals setup"""
        try:
            # Store the initial goal
            user = await self.user_service.get_user_by_telegram_id(session, telegram_id)
            context = user.conversation_context.get('onboarding', {})
            context['current_step'] = 'preferences'
            context['completed_steps'].append('goals_setup')
            context['data']['initial_goal'] = user_input.strip()
            
            await self.user_service.update_conversation_context(
                session, telegram_id, {'onboarding': context}
            )
            
            step_info = self.onboarding_steps['preferences']
            message = f"""
✅ Goal noted! We'll help you create a detailed SMART goal later.

{step_info['title']}
{step_info['description']}

How often would you like to receive progress reminders?

1️⃣ Daily
2️⃣ Weekly  
3️⃣ Monthly
4️⃣ Only when I ask

Just type the number:
            """
            
            return {
                'success': True,
                'message': message.strip(),
                'next_state': 'PREFERENCES'
            }
            
        except Exception as e:
            logger.error(f"Error processing initial goals for {telegram_id}: {e}")
            return {
                'success': False,
                'message': 'Sorry, there was an error processing your goals.'
            }
    
    async def process_preferences(
        self,
        session: AsyncSession,
        telegram_id: str,
        user_input: str
    ) -> Dict[str, Any]:
        """Process preferences and complete onboarding"""
        try:
            reminder_map = {
                '1': 'daily', '2': 'weekly', '3': 'monthly', '4': 'manual'
            }
            
            if user_input.strip() not in reminder_map:
                return {
                    'success': False,
                    'message': 'Please choose a number from 1-4.',
                    'stay_in_state': True
                }
            
            reminder_frequency = reminder_map[user_input.strip()]
            
            # Update user preferences
            preferences = {
                'reminder_frequency': reminder_frequency,
                'notifications_enabled': True,
                'language': 'en'
            }
            
            await self.user_service.update_user_preferences(
                session, telegram_id, preferences
            )
            
            # Complete onboarding
            await self.user_service.complete_onboarding(session, telegram_id)
            
            # Clear onboarding context
            await self.user_service.update_conversation_context(
                session, telegram_id, {}
            )
            
            # Create welcome message
            user = await self.user_service.get_user_by_telegram_id(session, telegram_id)
            message = f"""
🎉 <b>Congratulations, {user.first_name}!</b>

Your onboarding is complete! Here's what we've set up:

👤 <b>Profile:</b> {user.current_role} in {user.industry}
🎯 <b>Skills:</b> Added to your profile for tracking
📅 <b>Reminders:</b> {reminder_frequency.title()} progress updates

<b>What's Next?</b>
• Create your first SMART goal
• Get personalized learning recommendations  
• Start tracking your career progress

Ready to begin your career journey? 🚀
            """
            
            keyboard = InlineKeyboardMarkup([
                [InlineKeyboardButton("🎯 Create First Goal", callback_data="goal_create")],
                [InlineKeyboardButton("💡 Get Recommendations", callback_data="rec_refresh")],
                [InlineKeyboardButton("🏠 Main Menu", callback_data="main_menu_home")]
            ])
            
            return {
                'success': True,
                'message': message.strip(),
                'keyboard': keyboard,
                'onboarding_complete': True
            }
            
        except Exception as e:
            logger.error(f"Error completing onboarding for {telegram_id}: {e}")
            return {
                'success': False,
                'message': 'Sorry, there was an error completing your onboarding.'
            }
    
    async def cancel_onboarding(
        self,
        session: AsyncSession,
        telegram_id: str
    ) -> Dict[str, Any]:
        """Cancel the onboarding process"""
        try:
            # Clear onboarding context
            await self.user_service.update_conversation_context(
                session, telegram_id, {}
            )
            
            message = """
❌ <b>Onboarding Cancelled</b>

No worries! You can restart the onboarding process anytime with the /onboard command.

You can also:
• Use /help to see available commands
• Start chatting with me about your career
• Use /profile to update your information manually
            """
            
            keyboard = InlineKeyboardMarkup([
                [InlineKeyboardButton("🚀 Restart Onboarding", callback_data="start_onboarding")],
                [InlineKeyboardButton("❓ Help", callback_data="help")],
                [InlineKeyboardButton("🏠 Main Menu", callback_data="main_menu_home")]
            ])
            
            return {
                'success': True,
                'message': message.strip(),
                'keyboard': keyboard
            }
            
        except Exception as e:
            logger.error(f"Error cancelling onboarding for {telegram_id}: {e}")
            return {
                'success': False,
                'message': 'Sorry, there was an error cancelling the onboarding.'
            }
    
    async def get_onboarding_progress(
        self,
        session: AsyncSession,
        telegram_id: str
    ) -> Dict[str, Any]:
        """Get current onboarding progress"""
        try:
            user = await self.user_service.get_user_by_telegram_id(session, telegram_id)
            if not user:
                return {'progress': 0, 'current_step': None}
            
            if user.onboarding_completed:
                return {'progress': 100, 'current_step': 'completed'}
            
            context = user.conversation_context.get('onboarding', {})
            completed_steps = context.get('completed_steps', [])
            current_step = context.get('current_step')
            
            total_steps = len(self.onboarding_steps)
            progress = (len(completed_steps) / total_steps) * 100
            
            return {
                'progress': round(progress),
                'current_step': current_step,
                'completed_steps': completed_steps
            }
            
        except Exception as e:
            logger.error(f"Error getting onboarding progress for {telegram_id}: {e}")
            return {'progress': 0, 'current_step': None}