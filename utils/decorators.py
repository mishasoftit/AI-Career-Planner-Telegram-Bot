"""
Decorators for bot functionality including rate limiting and error handling
"""
import asyncio
import functools
from datetime import datetime, timedelta
from typing import Dict, Any, Callable
from telegram import Update
from telegram.ext import ContextTypes
from loguru import logger

from config.settings import settings
from database.connection import cache_manager


# Rate limiting storage
rate_limit_storage: Dict[str, Dict[str, Any]] = {}


def rate_limit(
    requests_per_minute: int = None,
    burst_limit: int = None
):
    """
    Rate limiting decorator for bot handlers
    
    Args:
        requests_per_minute: Maximum requests per minute (default from settings)
        burst_limit: Maximum burst requests (default from settings)
    """
    def decorator(func: Callable):
        @functools.wraps(func)
        async def wrapper(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
            user_id = str(update.effective_user.id)
            current_time = datetime.utcnow()
            
            # Use settings defaults if not specified
            rpm = requests_per_minute or settings.rate_limit_requests_per_minute
            burst = burst_limit or settings.rate_limit_burst
            
            # Get user's rate limit data
            if user_id not in rate_limit_storage:
                rate_limit_storage[user_id] = {
                    'requests': [],
                    'burst_count': 0,
                    'last_reset': current_time
                }
            
            user_data = rate_limit_storage[user_id]
            
            # Clean old requests (older than 1 minute)
            cutoff_time = current_time - timedelta(minutes=1)
            user_data['requests'] = [
                req_time for req_time in user_data['requests'] 
                if req_time > cutoff_time
            ]
            
            # Reset burst count every minute
            if current_time - user_data['last_reset'] > timedelta(minutes=1):
                user_data['burst_count'] = 0
                user_data['last_reset'] = current_time
            
            # Check rate limits
            if len(user_data['requests']) >= rpm:
                logger.warning(f"Rate limit exceeded for user {user_id}: {len(user_data['requests'])} requests/minute")
                await update.effective_message.reply_text(
                    "⚠️ You're sending messages too quickly. Please wait a moment before trying again."
                )
                return
            
            if user_data['burst_count'] >= burst:
                logger.warning(f"Burst limit exceeded for user {user_id}: {user_data['burst_count']} burst requests")
                await update.effective_message.reply_text(
                    "⚠️ Please slow down. You can try again in a few seconds."
                )
                return
            
            # Update counters
            user_data['requests'].append(current_time)
            user_data['burst_count'] += 1
            
            # Execute the original function
            return await func(self, update, context)
        
        return wrapper
    return decorator


def error_handler(func: Callable):
    """
    Error handling decorator for bot handlers
    """
    @functools.wraps(func)
    async def wrapper(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        try:
            return await func(self, update, context)
        except Exception as e:
            # Log the error
            user_id = update.effective_user.id if update.effective_user else "Unknown"
            logger.error(f"Error in {func.__name__} for user {user_id}: {e}", exc_info=True)
            
            # Send user-friendly error message
            error_message = "❌ Sorry, something went wrong. Please try again or contact support if the problem persists."
            
            try:
                if update.effective_message:
                    await update.effective_message.reply_text(error_message)
                elif update.callback_query:
                    await update.callback_query.answer(error_message, show_alert=True)
            except Exception as send_error:
                logger.error(f"Failed to send error message: {send_error}")
            
            # Re-raise for global error handler if needed
            raise
    
    return wrapper


def admin_only(func: Callable):
    """
    Decorator to restrict access to admin users only
    """
    @functools.wraps(func)
    async def wrapper(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        user_id = update.effective_user.id
        
        # Check if user is admin (you can customize this logic)
        admin_users = getattr(settings, 'admin_users', [])
        
        if user_id not in admin_users:
            logger.warning(f"Unauthorized admin access attempt by user {user_id}")
            await update.effective_message.reply_text(
                "❌ You don't have permission to use this command."
            )
            return
        
        return await func(self, update, context)
    
    return wrapper


def log_user_action(action_type: str = None):
    """
    Decorator to log user actions for analytics
    """
    def decorator(func: Callable):
        @functools.wraps(func)
        async def wrapper(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
            user = update.effective_user
            action = action_type or func.__name__
            
            # Log user action
            logger.info(
                f"User action: {action}",
                extra={
                    'user_id': user.id,
                    'username': user.username,
                    'first_name': user.first_name,
                    'action': action,
                    'timestamp': datetime.utcnow().isoformat()
                }
            )
            
            # Store in cache for analytics (optional)
            try:
                cache_key = f"user_action:{user.id}:{action}:{datetime.utcnow().strftime('%Y%m%d%H')}"
                await cache_manager.increment(cache_key)
            except Exception as e:
                logger.error(f"Failed to cache user action: {e}")
            
            return await func(self, update, context)
        
        return wrapper
    return decorator


def typing_action(func: Callable):
    """
    Decorator to show typing action while processing
    """
    @functools.wraps(func)
    async def wrapper(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        # Send typing action
        try:
            await context.bot.send_chat_action(
                chat_id=update.effective_chat.id,
                action="typing"
            )
        except Exception as e:
            logger.error(f"Failed to send typing action: {e}")
        
        return await func(self, update, context)
    
    return wrapper


def cache_result(ttl: int = 300, key_prefix: str = None):
    """
    Decorator to cache function results
    
    Args:
        ttl: Time to live in seconds (default 5 minutes)
        key_prefix: Custom cache key prefix
    """
    def decorator(func: Callable):
        @functools.wraps(func)
        async def wrapper(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
            user_id = update.effective_user.id
            func_name = func.__name__
            prefix = key_prefix or f"cache:{func_name}"
            cache_key = f"{prefix}:{user_id}"
            
            # Try to get from cache
            try:
                cached_result = await cache_manager.get(cache_key)
                if cached_result:
                    logger.debug(f"Cache hit for {cache_key}")
                    return eval(cached_result)  # Note: In production, use proper serialization
            except Exception as e:
                logger.error(f"Cache get error: {e}")
            
            # Execute function and cache result
            result = await func(self, update, context)
            
            try:
                await cache_manager.set(cache_key, str(result), ttl)
                logger.debug(f"Cached result for {cache_key}")
            except Exception as e:
                logger.error(f"Cache set error: {e}")
            
            return result
        
        return wrapper
    return decorator


def validate_user_state(required_onboarding: bool = True):
    """
    Decorator to validate user state before executing handler
    
    Args:
        required_onboarding: Whether onboarding completion is required
    """
    def decorator(func: Callable):
        @functools.wraps(func)
        async def wrapper(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
            from services.user_service import UserService
            from database.connection import get_db_session
            
            user_service = UserService()
            telegram_id = str(update.effective_user.id)
            
            async with get_db_session() as session:
                user = await user_service.get_user_by_telegram_id(session, telegram_id)
                
                if not user:
                    await update.effective_message.reply_text(
                        "❌ User not found. Please start with /start command."
                    )
                    return
                
                if required_onboarding and not user.onboarding_completed:
                    await update.effective_message.reply_text(
                        "⚠️ Please complete your onboarding first using /onboard command."
                    )
                    return
                
                if user.status != "active":
                    await update.effective_message.reply_text(
                        "❌ Your account is not active. Please contact support."
                    )
                    return
            
            return await func(self, update, context)
        
        return wrapper
    return decorator


def measure_performance(func: Callable):
    """
    Decorator to measure and log function performance
    """
    @functools.wraps(func)
    async def wrapper(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        start_time = datetime.utcnow()
        
        try:
            result = await func(self, update, context)
            
            # Log successful execution time
            execution_time = (datetime.utcnow() - start_time).total_seconds()
            logger.info(
                f"Function {func.__name__} executed successfully",
                extra={
                    'function': func.__name__,
                    'execution_time': execution_time,
                    'user_id': update.effective_user.id,
                    'success': True
                }
            )
            
            return result
            
        except Exception as e:
            # Log failed execution time
            execution_time = (datetime.utcnow() - start_time).total_seconds()
            logger.error(
                f"Function {func.__name__} failed",
                extra={
                    'function': func.__name__,
                    'execution_time': execution_time,
                    'user_id': update.effective_user.id,
                    'success': False,
                    'error': str(e)
                }
            )
            raise
    
    return wrapper


def retry_on_failure(max_retries: int = 3, delay: float = 1.0):
    """
    Decorator to retry function execution on failure
    
    Args:
        max_retries: Maximum number of retry attempts
        delay: Delay between retries in seconds
    """
    def decorator(func: Callable):
        @functools.wraps(func)
        async def wrapper(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
            last_exception = None
            
            for attempt in range(max_retries + 1):
                try:
                    return await func(self, update, context)
                except Exception as e:
                    last_exception = e
                    
                    if attempt < max_retries:
                        logger.warning(
                            f"Attempt {attempt + 1} failed for {func.__name__}: {e}. Retrying in {delay}s..."
                        )
                        await asyncio.sleep(delay)
                    else:
                        logger.error(
                            f"All {max_retries + 1} attempts failed for {func.__name__}: {e}"
                        )
            
            # Re-raise the last exception if all retries failed
            raise last_exception
        
        return wrapper
    return decorator