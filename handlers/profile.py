from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from datetime import datetime

from database import Database
from states.user_states import ProfileStates
from keyboards.reply import get_profile_menu, get_main_menu, get_cancel_keyboard, get_blocked_list_keyboard
from utils.validators import Validators
from config import AppConfig, BotConfig

router = Router()


@router.message(F.text == "⚙️ Профиль")
async def show_profile(message: Message, db: Database):
    """Показать профиль пользователя"""
    user = await db.get_user_by_telegram_id(message.from_user.id)
    
    if not user:
        await message.answer("❌ Ошибка: пользователь не найден")
        return
    
    # Информация о последней смене псевдонима
    last_change_info = "никогда"
    if user.nickname_last_change:
        last_change_info = user.nickname_last_change.strftime('%d.%m.%Y %H:%M')
    
    profile_text = (
        f"👤 <b>Ваш профиль</b>\n\n"
        f"<b>Псевдоним:</b> @{user.nickname}\n"
        f"<b>Статус:</b> {'✅ Активен' if user.status.value == 'active' else '🚫 Заблокирован'}\n"
        f"<b>Последняя смена псевдонима:</b> {last_change_info}\n"
        f"<b>Telegram ID:</b> <code>{user.telegram_id}</code>\n"
        f"<b>Username:</b> @{user.username or 'не указан'}"
    )
    
    await message.answer(
        profile_text,
        reply_markup=get_profile_menu(),
        parse_mode="HTML"
    )


@router.callback_query(F.data == "change_nickname")
async def start_nickname_change(
    callback: CallbackQuery,
    state: FSMContext,
    db: Database,
    app_config: AppConfig,
    bot_config: BotConfig
):
    """Начало смены псевдонима"""
    
    is_admin = callback.from_user.id in bot_config.admin_ids
    if not is_admin:
        # Проверяем cooldown
        can_change = await db.can_change_nickname(
            callback.from_user.id,
            app_config.nickname_cooldown_days
        )
        
        if not can_change:
            user = await db.get_user_by_telegram_id(callback.from_user.id)
            if user and user.nickname_last_change:
                time_passed = datetime.utcnow() - user.nickname_last_change
                days_remaining = app_config.nickname_cooldown_days - time_passed.days
                
                await callback.answer(
                    f"❌ Вы сможете сменить псевдоним через {days_remaining} дн.",
                    show_alert=True
                )
            return
    
    message_text = (
        "✏️ <b>Смена псевдонима</b>\n\n"
        + (
            "✅ Для администраторов ограничений нет.\n\n"
            if is_admin
            else f"⚠️ Внимание: сменить псевдоним можно только раз в {app_config.nickname_cooldown_days} дней!\n\n"
        )
        + "Введите новый псевдоним:"
    )
    await callback.message.answer(
        message_text,
        reply_markup=get_cancel_keyboard(),
        parse_mode="HTML"
    )
    await state.set_state(ProfileStates.waiting_for_new_nickname)
    await callback.answer()


@router.message(ProfileStates.waiting_for_new_nickname, F.text == "❌ Отмена")
async def cancel_nickname_change(message: Message, state: FSMContext):
    """Отмена смены псевдонима"""
    await message.answer(
        "❌ Смена псевдонима отменена.",
        reply_markup=get_main_menu()
    )
    await state.clear()


@router.message(ProfileStates.waiting_for_new_nickname)
async def process_new_nickname(message: Message, state: FSMContext, db: Database):
    """Обработка нового псевдонима"""
    nickname = message.text.strip()
    
    # Валидация
    is_valid, error = Validators.validate_nickname(nickname)
    if not is_valid:
        await message.answer(
            f"❌ <b>Ошибка:</b> {error}\n\n"
            f"Попробуйте другой псевдоним:",
            parse_mode="HTML"
        )
        return
    
    # Проверка уникальности
    existing_user = await db.get_user_by_nickname(nickname)
    if existing_user and existing_user.telegram_id != message.from_user.id:
        await message.answer(
            f"❌ Псевдоним <b>@{nickname}</b> уже занят.\n\n"
            f"Попробуйте другой:",
            parse_mode="HTML"
        )
        return
    
    # Сохранение нового псевдонима
    success = await db.update_nickname(message.from_user.id, nickname)
    
    if success:
        await message.answer(
            f"✅ Псевдоним успешно изменён на <b>@{nickname}</b>!",
            reply_markup=get_main_menu(),
            parse_mode="HTML"
        )
        await state.clear()
    else:
        await message.answer(
            "❌ Произошла ошибка при смене псевдонима.\n"
            "Попробуйте ещё раз или обратитесь к администратору.",
            reply_markup=get_main_menu()
        )
        await state.clear()


@router.callback_query(F.data == "back_to_menu")
async def back_to_main_menu(callback: CallbackQuery):
    """Возврат в главное меню"""
    await callback.message.answer(
        "Выберите действие:",
        reply_markup=get_main_menu()
    )
    await callback.message.delete()
    await callback.answer()


@router.callback_query(F.data == "blocked_list")
async def show_blocked_list(callback: CallbackQuery, db: Database):
    """Показать список заблокированных пользователей"""
    blocked_users = await db.get_blocked_users(callback.from_user.id)
    if not blocked_users:
        await callback.answer("✅ Список пуст", show_alert=True)
        return
    
    blocked_pairs = [(u.nickname or str(u.telegram_id), u.telegram_id) for u in blocked_users]
    await callback.message.edit_text(
        "🚫 <b>Заблокированные пользователи</b>\n"
        "Нажмите, чтобы разблокировать:",
        reply_markup=get_blocked_list_keyboard(blocked_pairs),
        parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data.startswith("blocked_page:"))
async def navigate_blocked_list(callback: CallbackQuery, db: Database):
    """Навигация по списку блокировок"""
    page = int(callback.data.split(":")[1])
    blocked_users = await db.get_blocked_users(callback.from_user.id)
    blocked_pairs = [(u.nickname or str(u.telegram_id), u.telegram_id) for u in blocked_users]
    await callback.message.edit_reply_markup(
        reply_markup=get_blocked_list_keyboard(blocked_pairs, page)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("unblock_user:"))
async def unblock_user(callback: CallbackQuery, db: Database):
    """Разблокировать пользователя"""
    blocked_telegram_id = int(callback.data.split(":")[1])
    success = await db.unblock_user_by_telegram_id(callback.from_user.id, blocked_telegram_id)
    if success:
        await callback.answer("✅ Пользователь разблокирован", show_alert=True)
    else:
        await callback.answer("❌ Пользователь не найден", show_alert=True)
    
    blocked_users = await db.get_blocked_users(callback.from_user.id)
    if not blocked_users:
        await callback.message.edit_text(
            "✅ Список блокировок пуст.",
            reply_markup=get_profile_menu(),
            parse_mode="HTML"
        )
        return
    
    blocked_pairs = [(u.nickname or str(u.telegram_id), u.telegram_id) for u in blocked_users]
    await callback.message.edit_reply_markup(
        reply_markup=get_blocked_list_keyboard(blocked_pairs)
    )


@router.callback_query(F.data == "cancel")
async def cancel_inline_action(callback: CallbackQuery, state: FSMContext):
    """Отмена действия из inline-клавиатуры"""
    await callback.message.answer(
        "❌ Действие отменено.",
        reply_markup=get_main_menu()
    )
    await callback.message.delete()
    await state.clear()
    await callback.answer()
