"""
Keyboard utilities for creating inline keyboards and reply markups
"""
from typing import List, Optional, Dict, Any
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton


def get_main_menu_keyboard() -> InlineKeyboardMarkup:
    """Get the main menu keyboard"""
    keyboard = [
        [
            InlineKeyboardButton("🎯 My Goals", callback_data="main_menu_goals"),
            InlineKeyboardButton("💡 Recommendations", callback_data="main_menu_recommendations")
        ],
        [
            InlineKeyboardButton("👤 Profile", callback_data="main_menu_profile"),
            InlineKeyboardButton("📊 Progress", callback_data="main_menu_progress")
        ],
        [
            InlineKeyboardButton("⚙️ Settings", callback_data="main_menu_settings"),
            InlineKeyboardButton("❓ Help", callback_data="main_menu_help")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)


def get_onboarding_keyboard() -> InlineKeyboardMarkup:
    """Get the onboarding start keyboard"""
    keyboard = [
        [InlineKeyboardButton("🚀 Start Onboarding", callback_data="start_onboarding")],
        [InlineKeyboardButton("❓ Learn More", callback_data="onboarding_info")]
    ]
    return InlineKeyboardMarkup(keyboard)


def get_goal_management_keyboard(goal_id: str = None) -> InlineKeyboardMarkup:
    """Get keyboard for goal management"""
    if goal_id:
        # Specific goal actions
        keyboard = [
            [
                InlineKeyboardButton("✏️ Edit Goal", callback_data=f"goal_edit_{goal_id}"),
                InlineKeyboardButton("📊 Update Progress", callback_data=f"goal_progress_{goal_id}")
            ],
            [
                InlineKeyboardButton("🏆 Mark Complete", callback_data=f"goal_complete_{goal_id}"),
                InlineKeyboardButton("⏸️ Pause Goal", callback_data=f"goal_pause_{goal_id}")
            ],
            [
                InlineKeyboardButton("🗑️ Delete Goal", callback_data=f"goal_delete_{goal_id}"),
                InlineKeyboardButton("🔙 Back to Goals", callback_data="main_menu_goals")
            ]
        ]
    else:
        # General goal actions
        keyboard = [
            [
                InlineKeyboardButton("➕ Create New Goal", callback_data="goal_create"),
                InlineKeyboardButton("📋 View All Goals", callback_data="goal_view_all")
            ],
            [
                InlineKeyboardButton("📊 Goal Statistics", callback_data="goal_stats"),
                InlineKeyboardButton("🏆 Completed Goals", callback_data="goal_completed")
            ],
            [InlineKeyboardButton("🔙 Main Menu", callback_data="main_menu_home")]
        ]
    
    return InlineKeyboardMarkup(keyboard)


def get_recommendation_keyboard(recommendation_id: str = None) -> InlineKeyboardMarkup:
    """Get keyboard for recommendations"""
    if recommendation_id:
        # Specific recommendation actions
        keyboard = [
            [
                InlineKeyboardButton("👍 Like", callback_data=f"rec_like_{recommendation_id}"),
                InlineKeyboardButton("👎 Dislike", callback_data=f"rec_dislike_{recommendation_id}")
            ],
            [
                InlineKeyboardButton("📚 Start Learning", callback_data=f"rec_start_{recommendation_id}"),
                InlineKeyboardButton("💾 Save for Later", callback_data=f"rec_save_{recommendation_id}")
            ],
            [
                InlineKeyboardButton("❌ Dismiss", callback_data=f"rec_dismiss_{recommendation_id}"),
                InlineKeyboardButton("🔙 Back", callback_data="main_menu_recommendations")
            ]
        ]
    else:
        # General recommendation actions
        keyboard = [
            [
                InlineKeyboardButton("🔄 Refresh Recommendations", callback_data="rec_refresh"),
                InlineKeyboardButton("📚 View All", callback_data="rec_view_all")
            ],
            [
                InlineKeyboardButton("🎯 By Skills", callback_data="rec_by_skills"),
                InlineKeyboardButton("🚀 By Goals", callback_data="rec_by_goals")
            ],
            [
                InlineKeyboardButton("⭐ Trending", callback_data="rec_trending"),
                InlineKeyboardButton("🔙 Main Menu", callback_data="main_menu_home")
            ]
        ]
    
    return InlineKeyboardMarkup(keyboard)


def get_profile_keyboard() -> InlineKeyboardMarkup:
    """Get keyboard for profile management"""
    keyboard = [
        [
            InlineKeyboardButton("✏️ Edit Basic Info", callback_data="profile_edit_basic"),
            InlineKeyboardButton("💼 Edit Career Info", callback_data="profile_edit_career")
        ],
        [
            InlineKeyboardButton("🎯 Manage Skills", callback_data="profile_skills"),
            InlineKeyboardButton("⚙️ Preferences", callback_data="profile_preferences")
        ],
        [
            InlineKeyboardButton("📊 View Statistics", callback_data="profile_stats"),
            InlineKeyboardButton("🔙 Main Menu", callback_data="main_menu_home")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)


def get_skills_keyboard(skills: List[Dict[str, Any]] = None) -> InlineKeyboardMarkup:
    """Get keyboard for skills management"""
    keyboard = []
    
    if skills:
        # Show existing skills (max 10 for display)
        for skill in skills[:10]:
            skill_name = skill.get('name', 'Unknown')
            proficiency = skill.get('proficiency_level', 0)
            keyboard.append([
                InlineKeyboardButton(
                    f"{skill_name} (Level {proficiency})",
                    callback_data=f"skill_edit_{skill.get('id', '')}"
                )
            ])
    
    # Action buttons
    keyboard.extend([
        [
            InlineKeyboardButton("➕ Add New Skill", callback_data="skill_add"),
            InlineKeyboardButton("📊 Skill Assessment", callback_data="skill_assess")
        ],
        [
            InlineKeyboardButton("🎯 Set Learning Goals", callback_data="skill_goals"),
            InlineKeyboardButton("🔙 Back to Profile", callback_data="main_menu_profile")
        ]
    ])
    
    return InlineKeyboardMarkup(keyboard)


def get_skill_rating_keyboard(skill_name: str) -> InlineKeyboardMarkup:
    """Get keyboard for rating a skill (1-10 scale)"""
    keyboard = []
    
    # Create rating buttons in rows of 5
    for i in range(0, 10, 5):
        row = []
        for j in range(i + 1, min(i + 6, 11)):
            row.append(
                InlineKeyboardButton(
                    str(j),
                    callback_data=f"skill_rating_{skill_name}_{j}"
                )
            )
        keyboard.append(row)
    
    keyboard.append([
        InlineKeyboardButton("❌ Cancel", callback_data="skill_rating_cancel")
    ])
    
    return InlineKeyboardMarkup(keyboard)


def get_goal_priority_keyboard() -> InlineKeyboardMarkup:
    """Get keyboard for selecting goal priority"""
    keyboard = [
        [
            InlineKeyboardButton("🔴 High Priority", callback_data="goal_priority_high"),
            InlineKeyboardButton("🟡 Medium Priority", callback_data="goal_priority_medium")
        ],
        [
            InlineKeyboardButton("🟢 Low Priority", callback_data="goal_priority_low"),
            InlineKeyboardButton("❌ Cancel", callback_data="goal_priority_cancel")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)


def get_goal_category_keyboard() -> InlineKeyboardMarkup:
    """Get keyboard for selecting goal category"""
    keyboard = [
        [
            InlineKeyboardButton("💼 Career", callback_data="goal_category_career"),
            InlineKeyboardButton("🎓 Education", callback_data="goal_category_education")
        ],
        [
            InlineKeyboardButton("🛠️ Skill", callback_data="goal_category_skill"),
            InlineKeyboardButton("👤 Personal", callback_data="goal_category_personal")
        ],
        [InlineKeyboardButton("❌ Cancel", callback_data="goal_category_cancel")]
    ]
    return InlineKeyboardMarkup(keyboard)


def get_progress_keyboard() -> InlineKeyboardMarkup:
    """Get keyboard for progress tracking"""
    keyboard = [
        [
            InlineKeyboardButton("📊 Goal Progress", callback_data="progress_goals"),
            InlineKeyboardButton("🎯 Skill Progress", callback_data="progress_skills")
        ],
        [
            InlineKeyboardButton("📚 Learning Progress", callback_data="progress_learning"),
            InlineKeyboardButton("🏆 Achievements", callback_data="progress_achievements")
        ],
        [
            InlineKeyboardButton("📈 Analytics", callback_data="progress_analytics"),
            InlineKeyboardButton("🔙 Main Menu", callback_data="main_menu_home")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)


def get_settings_keyboard() -> InlineKeyboardMarkup:
    """Get keyboard for settings"""
    keyboard = [
        [
            InlineKeyboardButton("🔔 Notifications", callback_data="settings_notifications"),
            InlineKeyboardButton("🌍 Language", callback_data="settings_language")
        ],
        [
            InlineKeyboardButton("⏰ Timezone", callback_data="settings_timezone"),
            InlineKeyboardButton("🎨 Theme", callback_data="settings_theme")
        ],
        [
            InlineKeyboardButton("🔒 Privacy", callback_data="settings_privacy"),
            InlineKeyboardButton("📊 Data Export", callback_data="settings_export")
        ],
        [InlineKeyboardButton("🔙 Main Menu", callback_data="main_menu_home")]
    ]
    return InlineKeyboardMarkup(keyboard)


def get_confirmation_keyboard(action: str, item_id: str = None) -> InlineKeyboardMarkup:
    """Get confirmation keyboard for destructive actions"""
    confirm_data = f"confirm_{action}_{item_id}" if item_id else f"confirm_{action}"
    cancel_data = f"cancel_{action}_{item_id}" if item_id else f"cancel_{action}"
    
    keyboard = [
        [
            InlineKeyboardButton("✅ Yes, Confirm", callback_data=confirm_data),
            InlineKeyboardButton("❌ Cancel", callback_data=cancel_data)
        ]
    ]
    return InlineKeyboardMarkup(keyboard)


def get_pagination_keyboard(
    current_page: int,
    total_pages: int,
    callback_prefix: str,
    additional_buttons: List[List[InlineKeyboardButton]] = None
) -> InlineKeyboardMarkup:
    """Get pagination keyboard"""
    keyboard = []
    
    # Add additional buttons first if provided
    if additional_buttons:
        keyboard.extend(additional_buttons)
    
    # Pagination row
    pagination_row = []
    
    # Previous button
    if current_page > 1:
        pagination_row.append(
            InlineKeyboardButton("⬅️ Previous", callback_data=f"{callback_prefix}_page_{current_page - 1}")
        )
    
    # Page indicator
    pagination_row.append(
        InlineKeyboardButton(f"{current_page}/{total_pages}", callback_data="page_info")
    )
    
    # Next button
    if current_page < total_pages:
        pagination_row.append(
            InlineKeyboardButton("Next ➡️", callback_data=f"{callback_prefix}_page_{current_page + 1}")
        )
    
    if pagination_row:
        keyboard.append(pagination_row)
    
    return InlineKeyboardMarkup(keyboard)


def get_numeric_input_keyboard(min_val: int = 0, max_val: int = 100, step: int = 10) -> InlineKeyboardMarkup:
    """Get keyboard for numeric input"""
    keyboard = []
    
    # Create number buttons
    current_row = []
    for i in range(min_val, max_val + 1, step):
        current_row.append(
            InlineKeyboardButton(str(i), callback_data=f"numeric_input_{i}")
        )
        
        # Start new row after 5 buttons
        if len(current_row) == 5:
            keyboard.append(current_row)
            current_row = []
    
    # Add remaining buttons
    if current_row:
        keyboard.append(current_row)
    
    # Add custom input option
    keyboard.append([
        InlineKeyboardButton("✏️ Custom Value", callback_data="numeric_input_custom"),
        InlineKeyboardButton("❌ Cancel", callback_data="numeric_input_cancel")
    ])
    
    return InlineKeyboardMarkup(keyboard)


def get_yes_no_keyboard(yes_callback: str, no_callback: str) -> InlineKeyboardMarkup:
    """Get simple yes/no keyboard"""
    keyboard = [
        [
            InlineKeyboardButton("✅ Yes", callback_data=yes_callback),
            InlineKeyboardButton("❌ No", callback_data=no_callback)
        ]
    ]
    return InlineKeyboardMarkup(keyboard)


def get_back_keyboard(callback_data: str = "main_menu_home") -> InlineKeyboardMarkup:
    """Get simple back button keyboard"""
    keyboard = [
        [InlineKeyboardButton("🔙 Back", callback_data=callback_data)]
    ]
    return InlineKeyboardMarkup(keyboard)


def get_cancel_keyboard(callback_data: str = "cancel") -> InlineKeyboardMarkup:
    """Get simple cancel button keyboard"""
    keyboard = [
        [InlineKeyboardButton("❌ Cancel", callback_data=callback_data)]
    ]
    return InlineKeyboardMarkup(keyboard)


def create_custom_keyboard(
    buttons: List[List[Dict[str, str]]],
    one_time_keyboard: bool = True,
    resize_keyboard: bool = True
) -> ReplyKeyboardMarkup:
    """
    Create custom reply keyboard
    
    Args:
        buttons: List of button rows, each containing dicts with 'text' and optionally 'callback_data'
        one_time_keyboard: Hide keyboard after use
        resize_keyboard: Resize keyboard to fit content
    """
    keyboard = []
    
    for row in buttons:
        keyboard_row = []
        for button in row:
            keyboard_row.append(KeyboardButton(button['text']))
        keyboard.append(keyboard_row)
    
    return ReplyKeyboardMarkup(
        keyboard,
        one_time_keyboard=one_time_keyboard,
        resize_keyboard=resize_keyboard
    )


def get_quick_actions_keyboard() -> InlineKeyboardMarkup:
    """Get keyboard with quick action buttons"""
    keyboard = [
        [
            InlineKeyboardButton("🎯 Quick Goal", callback_data="quick_goal"),
            InlineKeyboardButton("💡 Get Tip", callback_data="quick_tip")
        ],
        [
            InlineKeyboardButton("📊 My Progress", callback_data="quick_progress"),
            InlineKeyboardButton("🔍 Find Resource", callback_data="quick_search")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)