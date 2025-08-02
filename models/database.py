"""
Database models for AI Career Planner Bot
Based on the comprehensive schema design from technical specifications
"""
from datetime import datetime, date
from typing import Optional, List, Dict, Any
from enum import Enum
from sqlalchemy import (
    Column, Integer, String, Text, DateTime, Date, Boolean, 
    Float, JSON, ForeignKey, UniqueConstraint, Index
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID, ARRAY
import uuid

Base = declarative_base()


class UserStatus(str, Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    SUSPENDED = "suspended"


class GoalStatus(str, Enum):
    ACTIVE = "active"
    COMPLETED = "completed"
    PAUSED = "paused"
    CANCELLED = "cancelled"


class GoalPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class NotificationStatus(str, Enum):
    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"


class User(Base):
    __tablename__ = "users"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    telegram_id = Column(String(50), unique=True, nullable=False, index=True)
    username = Column(String(100), nullable=True)
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=True)
    email = Column(String(255), nullable=True, unique=True)
    phone = Column(String(20), nullable=True)
    
    # Profile Information
    age = Column(Integer, nullable=True)
    location = Column(String(200), nullable=True)
    timezone = Column(String(50), default="UTC")
    language_preference = Column(String(10), default="en")
    
    # Career Information
    current_role = Column(String(200), nullable=True)
    experience_level = Column(String(50), nullable=True)  # entry, mid, senior, executive
    industry = Column(String(100), nullable=True)
    company = Column(String(200), nullable=True)
    
    # Bot Interaction
    onboarding_completed = Column(Boolean, default=False)
    last_interaction = Column(DateTime, nullable=True)
    conversation_context = Column(JSON, default=dict)
    preferences = Column(JSON, default=dict)
    
    # Status and Metadata
    status = Column(String(20), default=UserStatus.ACTIVE)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    skills = relationship("UserSkill", back_populates="user", cascade="all, delete-orphan")
    goals = relationship("Goal", back_populates="user", cascade="all, delete-orphan")
    learning_progress = relationship("LearningProgress", back_populates="user")
    notifications = relationship("Notification", back_populates="user")
    
    __table_args__ = (
        Index('idx_user_telegram_id', 'telegram_id'),
        Index('idx_user_status', 'status'),
        Index('idx_user_last_interaction', 'last_interaction'),
    )


class Skill(Base):
    __tablename__ = "skills"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(200), nullable=False, unique=True)
    category = Column(String(100), nullable=False)  # technical, soft, domain
    description = Column(Text, nullable=True)
    keywords = Column(ARRAY(String), default=list)
    
    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user_skills = relationship("UserSkill", back_populates="skill")
    
    __table_args__ = (
        Index('idx_skill_category', 'category'),
        Index('idx_skill_name', 'name'),
    )


class UserSkill(Base):
    __tablename__ = "user_skills"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    skill_id = Column(UUID(as_uuid=True), ForeignKey("skills.id"), nullable=False)
    
    # Skill Assessment
    proficiency_level = Column(Integer, nullable=False)  # 1-10 scale
    self_assessed = Column(Boolean, default=True)
    verified = Column(Boolean, default=False)
    years_experience = Column(Float, nullable=True)
    
    # Learning Goals
    target_level = Column(Integer, nullable=True)  # Desired proficiency level
    priority = Column(String(20), default="medium")
    
    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="skills")
    skill = relationship("Skill", back_populates="user_skills")
    
    __table_args__ = (
        UniqueConstraint('user_id', 'skill_id', name='uq_user_skill'),
        Index('idx_user_skill_proficiency', 'proficiency_level'),
        Index('idx_user_skill_priority', 'priority'),
    )


class Goal(Base):
    __tablename__ = "goals"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    
    # SMART Goal Components
    title = Column(String(300), nullable=False)
    description = Column(Text, nullable=True)
    specific_outcome = Column(Text, nullable=False)
    measurable_criteria = Column(JSON, nullable=False)  # List of measurable criteria
    achievable_plan = Column(Text, nullable=False)
    relevant_reason = Column(Text, nullable=False)
    time_bound_deadline = Column(Date, nullable=False)
    
    # Goal Management
    category = Column(String(100), nullable=False)  # career, skill, education, personal
    priority = Column(String(20), default=GoalPriority.MEDIUM)
    status = Column(String(20), default=GoalStatus.ACTIVE)
    progress_percentage = Column(Float, default=0.0)
    
    # AI Insights
    difficulty_score = Column(Float, nullable=True)  # AI-assessed difficulty (1-10)
    success_probability = Column(Float, nullable=True)  # AI-predicted success rate
    recommended_resources = Column(JSON, default=list)
    
    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
    
    # Relationships
    user = relationship("User", back_populates="goals")
    milestones = relationship("Milestone", back_populates="goal", cascade="all, delete-orphan")
    
    __table_args__ = (
        Index('idx_goal_user_status', 'user_id', 'status'),
        Index('idx_goal_deadline', 'time_bound_deadline'),
        Index('idx_goal_priority', 'priority'),
    )


class Milestone(Base):
    __tablename__ = "milestones"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    goal_id = Column(UUID(as_uuid=True), ForeignKey("goals.id"), nullable=False)
    
    title = Column(String(300), nullable=False)
    description = Column(Text, nullable=True)
    target_date = Column(Date, nullable=False)
    completion_criteria = Column(Text, nullable=False)
    
    # Progress Tracking
    is_completed = Column(Boolean, default=False)
    completion_date = Column(Date, nullable=True)
    completion_notes = Column(Text, nullable=True)
    
    # Ordering
    sequence_order = Column(Integer, nullable=False)
    
    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    goal = relationship("Goal", back_populates="milestones")
    
    __table_args__ = (
        Index('idx_milestone_goal_sequence', 'goal_id', 'sequence_order'),
        Index('idx_milestone_target_date', 'target_date'),
    )


class LearningResource(Base):
    __tablename__ = "learning_resources"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Resource Information
    title = Column(String(500), nullable=False)
    description = Column(Text, nullable=True)
    url = Column(String(1000), nullable=False)
    resource_type = Column(String(50), nullable=False)  # course, article, video, book, tutorial
    provider = Column(String(200), nullable=False)  # coursera, udemy, youtube, etc.
    
    # Content Details
    duration_hours = Column(Float, nullable=True)
    difficulty_level = Column(String(20), nullable=True)  # beginner, intermediate, advanced
    language = Column(String(10), default="en")
    cost = Column(Float, default=0.0)
    
    # Categorization
    skills = Column(ARRAY(String), default=list)  # Associated skills
    topics = Column(ARRAY(String), default=list)  # Topic tags
    industry = Column(String(100), nullable=True)
    
    # Quality Metrics
    rating = Column(Float, nullable=True)
    review_count = Column(Integer, default=0)
    popularity_score = Column(Float, default=0.0)
    
    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_verified = Column(DateTime, nullable=True)
    
    # Relationships
    learning_progress = relationship("LearningProgress", back_populates="resource")
    
    __table_args__ = (
        Index('idx_resource_type_difficulty', 'resource_type', 'difficulty_level'),
        Index('idx_resource_skills', 'skills'),
        Index('idx_resource_rating', 'rating'),
    )


class LearningProgress(Base):
    __tablename__ = "learning_progress"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    resource_id = Column(UUID(as_uuid=True), ForeignKey("learning_resources.id"), nullable=False)
    
    # Progress Tracking
    status = Column(String(20), default="not_started")  # not_started, in_progress, completed, paused
    progress_percentage = Column(Float, default=0.0)
    time_spent_hours = Column(Float, default=0.0)
    
    # Engagement Metrics
    last_accessed = Column(DateTime, nullable=True)
    completion_date = Column(DateTime, nullable=True)
    user_rating = Column(Integer, nullable=True)  # 1-5 stars
    user_review = Column(Text, nullable=True)
    
    # Learning Outcomes
    skills_gained = Column(ARRAY(String), default=list)
    certificates_earned = Column(JSON, default=list)
    
    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="learning_progress")
    resource = relationship("LearningResource", back_populates="learning_progress")
    
    __table_args__ = (
        UniqueConstraint('user_id', 'resource_id', name='uq_user_resource_progress'),
        Index('idx_progress_user_status', 'user_id', 'status'),
        Index('idx_progress_last_accessed', 'last_accessed'),
    )


class Notification(Base):
    __tablename__ = "notifications"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    
    # Notification Content
    title = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    notification_type = Column(String(50), nullable=False)  # reminder, achievement, recommendation, etc.
    
    # Scheduling
    scheduled_for = Column(DateTime, nullable=False)
    sent_at = Column(DateTime, nullable=True)
    status = Column(String(20), default=NotificationStatus.PENDING)
    
    # Context
    related_goal_id = Column(UUID(as_uuid=True), ForeignKey("goals.id"), nullable=True)
    related_resource_id = Column(UUID(as_uuid=True), ForeignKey("learning_resources.id"), nullable=True)
    metadata = Column(JSON, default=dict)
    
    # Delivery
    delivery_attempts = Column(Integer, default=0)
    last_attempt = Column(DateTime, nullable=True)
    error_message = Column(Text, nullable=True)
    
    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="notifications")
    
    __table_args__ = (
        Index('idx_notification_user_status', 'user_id', 'status'),
        Index('idx_notification_scheduled', 'scheduled_for'),
        Index('idx_notification_type', 'notification_type'),
    )


class ConversationHistory(Base):
    __tablename__ = "conversation_history"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    
    # Message Content
    message_text = Column(Text, nullable=False)
    response_text = Column(Text, nullable=False)
    intent = Column(String(100), nullable=True)  # Detected user intent
    entities = Column(JSON, default=dict)  # Extracted entities
    
    # AI Processing
    sentiment_score = Column(Float, nullable=True)  # -1 to 1
    confidence_score = Column(Float, nullable=True)  # 0 to 1
    processing_time_ms = Column(Integer, nullable=True)
    
    # Context
    conversation_session_id = Column(String(100), nullable=True)
    message_sequence = Column(Integer, nullable=False)
    
    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    
    __table_args__ = (
        Index('idx_conversation_user_session', 'user_id', 'conversation_session_id'),
        Index('idx_conversation_created', 'created_at'),
        Index('idx_conversation_intent', 'intent'),
    )


class UserRecommendation(Base):
    __tablename__ = "user_recommendations"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    resource_id = Column(UUID(as_uuid=True), ForeignKey("learning_resources.id"), nullable=False)
    
    # Recommendation Scoring
    relevance_score = Column(Float, nullable=False)  # 0 to 1
    confidence_score = Column(Float, nullable=False)  # 0 to 1
    recommendation_reason = Column(Text, nullable=True)
    
    # Recommendation Context
    recommendation_type = Column(String(50), nullable=False)  # skill_gap, career_goal, trending, etc.
    generated_by = Column(String(50), nullable=False)  # collaborative, content_based, hybrid, etc.
    
    # User Interaction
    viewed = Column(Boolean, default=False)
    clicked = Column(Boolean, default=False)
    dismissed = Column(Boolean, default=False)
    user_feedback = Column(Integer, nullable=True)  # 1-5 rating
    
    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime, nullable=True)
    
    __table_args__ = (
        Index('idx_recommendation_user_score', 'user_id', 'relevance_score'),
        Index('idx_recommendation_type', 'recommendation_type'),
        Index('idx_recommendation_expires', 'expires_at'),
    )