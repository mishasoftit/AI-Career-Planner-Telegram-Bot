# AI Career Planner Bot

A comprehensive Telegram bot powered by AI to help users plan and track their career development through SMART goals, personalized recommendations, and intelligent insights.

## Features

### 🎯 Core Features
- **SMART Goal Setting**: Create, track, and manage career goals with AI assistance
- **Personalized Recommendations**: Get learning resources tailored to your skills and goals
- **AI-Powered Conversations**: Natural language career coaching and advice
- **Skills Assessment**: Track and improve your professional skills
- **Progress Analytics**: Monitor your career development journey
- **Market Insights**: Stay updated with industry trends and opportunities

### 🤖 AI Capabilities
- Career trajectory analysis and predictions
- Goal success probability assessment
- Personalized learning path generation
- Sentiment analysis of user interactions
- Market trend analysis and insights
- Motivational message generation

### 📊 Analytics & Insights
- Goal completion rates and statistics
- Skill development tracking
- Learning progress monitoring
- Career milestone achievements
- Personalized dashboard and reports

## Architecture

### Technology Stack
- **Backend**: Python 3.11+ with AsyncIO
- **Bot Framework**: python-telegram-bot 20.7
- **Database**: PostgreSQL with SQLAlchemy (async)
- **Cache**: Redis for session management and caching
- **AI/ML**: OpenAI GPT-4, scikit-learn for recommendations
- **Migrations**: Alembic for database schema management
- **Logging**: Loguru for structured logging

### Project Structure
```
ai_career_planner/
├── bot/                    # Telegram bot implementation
│   └── telegram_bot.py    # Main bot class and handlers
├── config/                # Configuration management
│   └── settings.py       # Settings and environment variables
├── database/              # Database connection and management
│   └── connection.py     # Async database connections
├── models/                # Database models
│   └── database.py       # SQLAlchemy models
├── services/              # Business logic services
│   ├── user_service.py   # User management
│   ├── goal_service.py   # Goal management
│   ├── conversation_service.py  # AI conversations
│   ├── onboarding_service.py    # User onboarding
│   ├── recommendation_service.py # Learning recommendations
│   └── ai_service.py     # Advanced AI features
├── utils/                 # Utility modules
│   ├── decorators.py     # Rate limiting, error handling
│   └── keyboards.py      # Telegram keyboard layouts
├── migrations/            # Database migrations
├── tests/                 # Test suite
├── logs/                  # Application logs
├── main.py               # Application entry point
├── requirements.txt      # Python dependencies
└── .env.example         # Environment variables template
```

## Installation

### Prerequisites
- Python 3.11 or higher
- PostgreSQL 12 or higher
- Redis 6 or higher
- Telegram Bot Token (from @BotFather)
- OpenAI API Key

### 1. Clone the Repository
```bash
git clone <repository-url>
cd ai_career_planner
```

### 2. Create Virtual Environment
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Setup Environment Variables
```bash
cp .env.example .env
```

Edit `.env` file with your configuration:
```env
# Telegram Bot Configuration
TELEGRAM_BOT_TOKEN=your_bot_token_here
TELEGRAM_WEBHOOK_URL=https://your-domain.com/webhook  # Optional for production

# Database Configuration
DATABASE_URL=postgresql://username:password@localhost:5432/ai_career_planner
REDIS_URL=redis://localhost:6379/0

# AI/ML Configuration
OPENAI_API_KEY=your_openai_api_key_here
OPENAI_MODEL=gpt-4-turbo-preview

# Environment Configuration
ENVIRONMENT=development
DEBUG=true
LOG_LEVEL=INFO

# Security Configuration
SECRET_KEY=your_secret_key_here
JWT_SECRET=your_jwt_secret_here
```

### 5. Setup Database
```bash
# Create PostgreSQL database
createdb ai_career_planner

# Run migrations
alembic upgrade head
```

### 6. Setup Redis
Make sure Redis is running:
```bash
redis-server
```

## Running the Application

### Development Mode
```bash
python main.py
```

### Production Mode
```bash
# Set environment variables
export ENVIRONMENT=production
export DEBUG=false

# Run with process manager (recommended)
gunicorn main:app --worker-class uvicorn.workers.UvicornWorker --workers 4
```

### Using Docker (Optional)
```bash
# Build image
docker build -t ai-career-planner .

# Run with docker-compose
docker-compose up -d
```

## Configuration

### Environment Variables

| Variable | Description | Default | Required |
|----------|-------------|---------|----------|
| `TELEGRAM_BOT_TOKEN` | Telegram bot token from @BotFather | - | Yes |
| `DATABASE_URL` | PostgreSQL connection string | - | Yes |
| `REDIS_URL` | Redis connection string | `redis://localhost:6379/0` | Yes |
| `OPENAI_API_KEY` | OpenAI API key for AI features | - | Yes |
| `ENVIRONMENT` | Environment (development/production) | `development` | No |
| `DEBUG` | Enable debug mode | `true` | No |
| `LOG_LEVEL` | Logging level | `INFO` | No |

### Bot Commands

| Command | Description |
|---------|-------------|
| `/start` | Start the bot and show welcome message |
| `/help` | Show help and available commands |
| `/onboard` | Start the onboarding process |
| `/profile` | View and edit user profile |
| `/goals` | Manage career goals |
| `/recommendations` | Get learning recommendations |
| `/progress` | View progress and statistics |
| `/settings` | Adjust bot preferences |

## Database Schema

### Core Tables
- **users**: User profiles and preferences
- **skills**: Available skills catalog
- **user_skills**: User skill assessments and progress
- **goals**: SMART career goals
- **milestones**: Goal milestones and checkpoints
- **learning_resources**: Learning materials and courses
- **user_recommendations**: Personalized recommendations
- **conversation_history**: AI conversation logs
- **notifications**: User notifications and reminders

## API Integration

### OpenAI Integration
The bot uses OpenAI's GPT-4 for:
- Natural language conversations
- Career advice and insights
- Goal analysis and recommendations
- Market trend analysis
- Personalized content generation

### External APIs (Optional)
- **Coursera API**: Course recommendations
- **Udemy API**: Learning resources
- **LinkedIn API**: Professional insights

## Monitoring and Logging

### Logging
- **Console Logging**: Real-time logs during development
- **File Logging**: Structured logs in `logs/` directory
- **Error Logging**: Separate error logs for debugging
- **Log Rotation**: Automatic log rotation and compression

### Monitoring
- **Health Checks**: Built-in health check endpoints
- **Metrics**: User activity and bot performance metrics
- **Error Tracking**: Comprehensive error tracking and reporting

## Testing

### Run Tests
```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=ai_career_planner

# Run specific test file
pytest tests/test_user_service.py
```

### Test Categories
- **Unit Tests**: Individual component testing
- **Integration Tests**: Service integration testing
- **End-to-End Tests**: Complete workflow testing

## Deployment

### Production Checklist
- [ ] Set `ENVIRONMENT=production`
- [ ] Configure secure database credentials
- [ ] Set up SSL/TLS certificates
- [ ] Configure webhook URL for Telegram
- [ ] Set up monitoring and alerting
- [ ] Configure backup strategies
- [ ] Set up log aggregation
- [ ] Configure rate limiting
- [ ] Set up health checks

### Deployment Options

#### 1. Traditional Server
```bash
# Install dependencies
pip install -r requirements.txt

# Set up systemd service
sudo cp ai-career-planner.service /etc/systemd/system/
sudo systemctl enable ai-career-planner
sudo systemctl start ai-career-planner
```

#### 2. Docker Deployment
```bash
# Build and run
docker-compose up -d

# Scale services
docker-compose up -d --scale bot=3
```

#### 3. Cloud Deployment
- **AWS**: Use ECS, Lambda, or EC2
- **Google Cloud**: Use Cloud Run or Compute Engine
- **Azure**: Use Container Instances or App Service
- **Heroku**: Use Heroku Dynos with add-ons

## Troubleshooting

### Common Issues

#### Bot Not Responding
1. Check bot token validity
2. Verify webhook configuration
3. Check network connectivity
4. Review error logs

#### Database Connection Issues
1. Verify PostgreSQL is running
2. Check connection string format
3. Ensure database exists
4. Check user permissions

#### AI Features Not Working
1. Verify OpenAI API key
2. Check API quota and limits
3. Review model availability
4. Check network connectivity

### Debug Mode
Enable debug mode for detailed logging:
```bash
export DEBUG=true
export LOG_LEVEL=DEBUG
python main.py
```

## Contributing

### Development Setup
1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests for new features
5. Run the test suite
6. Submit a pull request

### Code Style
- Follow PEP 8 guidelines
- Use type hints
- Add docstrings to functions
- Keep functions focused and small
- Use meaningful variable names

### Commit Guidelines
- Use conventional commit messages
- Include tests with new features
- Update documentation as needed
- Ensure all tests pass

## Security

### Best Practices
- Never commit sensitive data
- Use environment variables for secrets
- Implement rate limiting
- Validate all user inputs
- Use secure database connections
- Regular security updates

### Data Privacy
- User data is encrypted at rest
- Conversations are logged securely
- Personal information is protected
- GDPR compliance considerations
- Data retention policies

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Support

### Documentation
- [API Documentation](docs/api.md)
- [User Guide](docs/user-guide.md)
- [Developer Guide](docs/developer-guide.md)

### Community
- [GitHub Issues](https://github.com/your-repo/issues)
- [Discussions](https://github.com/your-repo/discussions)
- [Discord Server](https://discord.gg/your-server)

### Contact
- Email: support@your-domain.com
- Twitter: @your-handle
- Website: https://your-website.com

---

**Made with ❤️ for career development and professional growth**