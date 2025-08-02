"""
Main application entry point for AI Career Planner Bot
"""
import asyncio
import signal
import sys
from pathlib import Path
from loguru import logger

# Add the project root to Python path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from bot.telegram_bot import AICareerPlannerBot
from config.settings import settings
from database.connection import db_manager


class Application:
    """Main application class"""
    
    def __init__(self):
        self.bot = None
        self.running = False
    
    async def setup_logging(self):
        """Setup logging configuration"""
        # Remove default logger
        logger.remove()
        
        # Add console logger
        logger.add(
            sys.stdout,
            level=settings.log_level,
            format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
            colorize=True
        )
        
        # Add file logger
        logger.add(
            "logs/ai_career_planner.log",
            level=settings.log_level,
            format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}",
            rotation="10 MB",
            retention="30 days",
            compression="zip"
        )
        
        # Add error file logger
        logger.add(
            "logs/errors.log",
            level="ERROR",
            format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}",
            rotation="5 MB",
            retention="30 days",
            compression="zip"
        )
        
        logger.info("Logging setup completed")
    
    async def setup_directories(self):
        """Create necessary directories"""
        directories = ["logs", "data", "backups"]
        
        for directory in directories:
            Path(directory).mkdir(exist_ok=True)
        
        logger.info("Directories setup completed")
    
    async def initialize(self):
        """Initialize the application"""
        try:
            logger.info("Starting AI Career Planner Bot initialization...")
            
            # Setup logging and directories
            await self.setup_logging()
            await self.setup_directories()
            
            # Log configuration
            logger.info(f"Environment: {settings.environment}")
            logger.info(f"Debug mode: {settings.debug}")
            logger.info(f"Database URL: {settings.database_url.split('@')[-1] if '@' in settings.database_url else 'Not configured'}")
            logger.info(f"Redis URL: {settings.redis_url}")
            
            # Initialize bot
            self.bot = AICareerPlannerBot()
            await self.bot.initialize()
            
            logger.info("AI Career Planner Bot initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize application: {e}")
            raise
    
    async def start(self):
        """Start the application"""
        try:
            if not self.bot:
                await self.initialize()
            
            self.running = True
            logger.info("Starting AI Career Planner Bot...")
            
            # Start the bot
            await self.bot.start_bot()
            
        except KeyboardInterrupt:
            logger.info("Received keyboard interrupt, shutting down...")
            await self.shutdown()
        except Exception as e:
            logger.error(f"Error running application: {e}")
            await self.shutdown()
            raise
    
    async def shutdown(self):
        """Shutdown the application gracefully"""
        if not self.running:
            return
        
        logger.info("Shutting down AI Career Planner Bot...")
        self.running = False
        
        try:
            # Stop the bot
            if self.bot:
                await self.bot.stop_bot()
            
            # Close database connections
            await db_manager.close()
            
            logger.info("AI Career Planner Bot shutdown completed")
            
        except Exception as e:
            logger.error(f"Error during shutdown: {e}")
    
    def setup_signal_handlers(self):
        """Setup signal handlers for graceful shutdown"""
        def signal_handler(signum, frame):
            logger.info(f"Received signal {signum}, initiating shutdown...")
            asyncio.create_task(self.shutdown())
        
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)


async def main():
    """Main entry point"""
    app = Application()
    
    try:
        # Setup signal handlers
        app.setup_signal_handlers()
        
        # Start the application
        await app.start()
        
    except KeyboardInterrupt:
        logger.info("Application interrupted by user")
    except Exception as e:
        logger.error(f"Application failed: {e}")
        sys.exit(1)
    finally:
        await app.shutdown()


def run():
    """Run the application"""
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Application stopped by user")
    except Exception as e:
        logger.error(f"Failed to run application: {e}")
        sys.exit(1)


if __name__ == "__main__":
    run()