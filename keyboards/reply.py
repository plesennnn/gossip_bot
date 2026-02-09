from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from typing import List


def get_main_menu() -> ReplyKeyboardMarkup:
    """Главное меню бота"""
    keyboard = [
        [KeyboardButton(text="📝 Написать пост"), KeyboardButton(text="💬 Написать анонимно человеку")],
        [KeyboardButton(text="⚙️ Профиль")],
        [KeyboardButton(text="💰 Поддержать проект")],
        [KeyboardButton(text="📜 Правила"), KeyboardButton(text="🆘 Поддержка")]
    ]
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)


def get_cancel_keyboard() -> ReplyKeyboardMarkup:
    """Клавиатура с кнопкой отмены"""
    keyboard = [[KeyboardButton(text="❌ Отмена")]]
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)


def get_recipient_selection() -> InlineKeyboardMarkup:
    """Клавиатура выбора получателя"""
    keyboard = [
        [InlineKeyboardButton(text="📝 Ввести псевдоним вручную", callback_data="recipient_manual")],
        [InlineKeyboardButton(text="👥 Все пользователи", callback_data="recipient_list")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_user_list_keyboard(nicknames: List[str], page: int = 0, per_page: int = 10) -> InlineKeyboardMarkup:
    """Клавиатура со списком пользователей (пагинация)"""
    start_idx = page * per_page
    end_idx = start_idx + per_page
    page_nicknames = nicknames[start_idx:end_idx]
    
    keyboard = []
    
    # Кнопки с никнеймами
    for nickname in page_nicknames:
        keyboard.append([
            InlineKeyboardButton(
                text=f"@{nickname}",
                callback_data=f"select_user:{nickname}"
            )
        ])
    
    # Навигация
    nav_buttons = []
    if page > 0:
        nav_buttons.append(
            InlineKeyboardButton(text="◀️ Назад", callback_data=f"users_page:{page-1}")
        )
    if end_idx < len(nicknames):
        nav_buttons.append(
            InlineKeyboardButton(text="Вперёд ▶️", callback_data=f"users_page:{page+1}")
        )
    
    if nav_buttons:
        keyboard.append(nav_buttons)
    
    keyboard.append([InlineKeyboardButton(text="❌ Отмена", callback_data="cancel")])
    
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_moderation_keyboard(post_id: int) -> InlineKeyboardMarkup:
    """Клавиатура модерации поста"""
    keyboard = [
        [
            InlineKeyboardButton(text="✅ Одобрить", callback_data=f"approve_post:{post_id}"),
            InlineKeyboardButton(text="❌ Отклонить", callback_data=f"reject_post:{post_id}")
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_message_actions_keyboard(message_id: int) -> InlineKeyboardMarkup:
    """Клавиатура действий с входящим сообщением"""
    keyboard = [
        [
            InlineKeyboardButton(text="↩️ Ответить", callback_data=f"reply_to:{message_id}")
        ],
        [
            InlineKeyboardButton(text="🚫 Заблокировать", callback_data=f"block_sender:{message_id}"),
            InlineKeyboardButton(text="⚠️ Пожаловаться", callback_data=f"report:{message_id}")
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_admin_report_actions(reported_user_id: int) -> InlineKeyboardMarkup:
    """Клавиатура действий администратора с жалобой"""
    keyboard = [
        [InlineKeyboardButton(
            text="🚫 Заблокировать глобально",
            callback_data=f"admin_block:{reported_user_id}"
        )],
        [InlineKeyboardButton(
            text="✅ Игнорировать",
            callback_data="admin_ignore"
        )]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_admin_ban_keyboard(user_telegram_id: int) -> InlineKeyboardMarkup:
    """Клавиатура быстрого бана пользователя для администратора"""
    keyboard = [
        [InlineKeyboardButton(
            text="🚫 Забанить",
            callback_data=f"admin_block:{user_telegram_id}"
        )]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_profile_menu() -> InlineKeyboardMarkup:
    """Меню профиля"""
    keyboard = [
        [InlineKeyboardButton(text="✏️ Сменить псевдоним", callback_data="change_nickname")],
        [InlineKeyboardButton(text="🚫 Заблокированные", callback_data="blocked_list")],
        [InlineKeyboardButton(text="◀️ Назад в меню", callback_data="back_to_menu")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_blocked_list_keyboard(blocked_users: List[tuple[str, int]], page: int = 0, per_page: int = 10) -> InlineKeyboardMarkup:
    """Клавиатура со списком заблокированных пользователей"""
    start_idx = page * per_page
    end_idx = start_idx + per_page
    page_users = blocked_users[start_idx:end_idx]
    
    keyboard = []
    for nickname, telegram_id in page_users:
        keyboard.append([
            InlineKeyboardButton(
                text=f"✅ Разблокировать @{nickname}",
                callback_data=f"unblock_user:{telegram_id}"
            )
        ])
    
    nav_buttons = []
    if page > 0:
        nav_buttons.append(
            InlineKeyboardButton(text="◀️ Назад", callback_data=f"blocked_page:{page-1}")
        )
    if end_idx < len(blocked_users):
        nav_buttons.append(
            InlineKeyboardButton(text="Вперёд ▶️", callback_data=f"blocked_page:{page+1}")
        )
    if nav_buttons:
        keyboard.append(nav_buttons)
    
    keyboard.append([InlineKeyboardButton(text="◀️ Назад в меню", callback_data="back_to_menu")])
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_donate_keyboard(amounts: List[int]) -> InlineKeyboardMarkup:
    """Клавиатура донатов Stars"""
    keyboard = []
    
    for amount in amounts:
        keyboard.append([
            InlineKeyboardButton(
                text=f"{amount} ⭐",
                callback_data=f"donate_stars:{amount}"
            )
        ])
    
    keyboard.append([InlineKeyboardButton(text="◀️ Назад в меню", callback_data="back_to_menu")])
    
    return InlineKeyboardMarkup(inline_keyboard=keyboard)
