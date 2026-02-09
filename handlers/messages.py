from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext

from database import Database
from states.user_states import MessageStates
from keyboards.reply import (
    get_cancel_keyboard,
    get_main_menu,
    get_recipient_selection,
    get_user_list_keyboard,
    get_message_actions_keyboard,
    get_admin_ban_keyboard
)
from utils.validators import Validators, ContentFilter
from config import BotConfig

router = Router()

@router.message(F.text == "💬 Написать анонимно человеку")
async def start_anonymous_message(message: Message, state: FSMContext):
    """Начало создания анонимного сообщения"""
    await message.answer(
        "💬 <b>Анонимное сообщение</b>\n\n"
        "Напишите текст сообщения, которое хотите отправить:\n\n"
        "⚠️ Получатель увидит ваш псевдоним.",
        reply_markup=get_cancel_keyboard(),
        parse_mode="HTML"
    )
    await state.set_state(MessageStates.waiting_for_content)

@router.message(MessageStates.waiting_for_content, F.text == "❌ Отмена")
@router.message(MessageStates.waiting_for_recipient, F.text == "❌ Отмена")
@router.message(MessageStates.waiting_for_reply, F.text == "❌ Отмена")
async def cancel_message(message: Message, state: FSMContext):
    """Отмена отправки сообщения"""
    await message.answer(
        "❌ Отправка сообщения отменена.",
        reply_markup=get_main_menu()
    )
    await state.clear()

@router.message(MessageStates.waiting_for_content)
async def process_message_content(message: Message, state: FSMContext):
    """Обработка содержимого сообщения"""
    content = ""
    media_type = None
    media_id = None
    caption = None
    
    if message.text:
        content = message.text
    elif message.photo:
        media_type = "photo"
        media_id = message.photo[-1].file_id
        caption = message.caption or ""
    elif message.video:
        media_type = "video"
        media_id = message.video.file_id
        caption = message.caption or ""
    elif message.animation:
        media_type = "animation"
        media_id = message.animation.file_id
        caption = message.caption or ""
    elif message.sticker:
        media_type = "sticker"
        media_id = message.sticker.file_id
        caption = ""
    else:
        await message.answer(
            "❌ Неподдерживаемый тип контента.\n"
            "Отправьте текст, фото, видео, гифку или стикер.",
            reply_markup=get_cancel_keyboard()
        )
        return
    
    if content:
        is_valid, error = Validators.validate_message_content(content)
        if not is_valid:
            await message.answer(f"❌ <b>Ошибка:</b> {error}", reply_markup=get_cancel_keyboard(), parse_mode="HTML")
            return
        
        is_safe, issues = ContentFilter.check_content(content)
        if not is_safe:
            await message.answer(
                f"⚠️ <b>Внимание!</b>\n\nВ вашем сообщении обнаружены: {', '.join(issues)}\n"
                f"Ссылки запрещены.",
                reply_markup=get_main_menu(),
                parse_mode="HTML"
            )
            await state.clear()
            return
    
    if caption:
        is_valid, error = Validators.validate_message_content(caption)
        if not is_valid:
            await message.answer(f"❌ <b>Ошибка:</b> {error}", reply_markup=get_cancel_keyboard(), parse_mode="HTML")
            return
        
        is_safe, issues = ContentFilter.check_content(caption)
        if not is_safe:
            await message.answer(
                f"⚠️ <b>Внимание!</b>\n\nВ вашем сообщении обнаружены: {', '.join(issues)}\n"
                f"Ссылки запрещены.",
                reply_markup=get_main_menu(),
                parse_mode="HTML"
            )
            await state.clear()
            return
    
    await state.update_data(
        content=content,
        media_type=media_type,
        media_id=media_id,
        caption=caption
    )
    await message.answer(
        "👤 <b>Выберите получателя:</b>",
        reply_markup=get_recipient_selection(),
        parse_mode="HTML"
    )
    await state.set_state(MessageStates.waiting_for_recipient)

@router.callback_query(F.data == "recipient_manual", MessageStates.waiting_for_recipient)
async def recipient_manual_input(callback: CallbackQuery, state: FSMContext):
    """Ручной ввод псевдонима"""
    await callback.message.edit_text("📝 Введите псевдоним получателя (без @):")
    await callback.answer()

@router.callback_query(F.data == "recipient_list", MessageStates.waiting_for_recipient)
async def show_recipient_list(callback: CallbackQuery, db: Database):
    """Показать список пользователей"""
    nicknames = await db.get_all_nicknames()
    if not nicknames:
        await callback.answer("❌ Нет доступных пользователей", show_alert=True)
        return
    
    await callback.message.edit_text(
        "👥 <b>Выберите получателя:</b>",
        reply_markup=get_user_list_keyboard(nicknames),
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(F.data.startswith("users_page:"), MessageStates.waiting_for_recipient)
async def navigate_user_list(callback: CallbackQuery, db: Database):
    """Навигация по страницам"""
    page = int(callback.data.split(":")[1])
    nicknames = await db.get_all_nicknames()
    await callback.message.edit_reply_markup(reply_markup=get_user_list_keyboard(nicknames, page))
    await callback.answer()

@router.callback_query(F.data.startswith("select_user:"), MessageStates.waiting_for_recipient)
async def select_user_from_list(callback: CallbackQuery, state: FSMContext, db: Database, bot: Bot, bot_config: BotConfig):
    """Выбор из списка через кнопку"""
    nickname = callback.data.split(":")[1]
    # Используем callback.from_user.id, чтобы отправителем был человек, а не бот
    await send_anonymous_message(callback.message, nickname, state, db, bot, bot_config, sender_id=callback.from_user.id)
    await callback.answer()

@router.message(MessageStates.waiting_for_recipient)
async def process_recipient_nickname(message: Message, state: FSMContext, db: Database, bot: Bot, bot_config: BotConfig):
    """Обработка ника, введенного вручную"""
    nickname = message.text.strip().lstrip('@')
    await send_anonymous_message(message, nickname, state, db, bot, bot_config, sender_id=message.from_user.id)

async def send_anonymous_message(message: Message, recipient_nickname: str, state: FSMContext, db: Database, bot: Bot, bot_config: BotConfig, sender_id: int):
    """Функция отправки сообщения (общая для всех способов)"""
    recipient = await db.get_user_by_nickname(recipient_nickname)
    
    if not recipient:
        await message.answer(f"❌ Пользователь @{recipient_nickname} не найден.", reply_markup=get_main_menu())
        await state.clear()
        return

    if recipient.telegram_id == sender_id:
        await message.answer("❌ Нельзя писать самому себе.", reply_markup=get_main_menu())
        await state.clear()
        return

    is_blocked = await db.is_blocked(recipient.telegram_id, sender_id)
    if is_blocked:
        await message.answer("❌ Вы заблокированы этим пользователем.", reply_markup=get_main_menu())
        await state.clear()
        return

    data = await state.get_data()
    content = data.get('content') or ""
    media_type = data.get("media_type")
    media_id = data.get("media_id")
    caption = data.get("caption") or ""
    
    await db.log_action(sender_id, "message")
    
    try:
        anon_msg = await db.create_anonymous_message(
            sender_id,
            recipient.telegram_id,
            content or caption or "",
            media_type=media_type,
            media_id=media_id,
            caption=caption
        )
        
        sender_user = await db.get_user_by_telegram_id(sender_id)
        
        # Отправка получателю
        if media_type == "photo":
            await bot.send_photo(
                chat_id=recipient.telegram_id,
                photo=media_id,
                caption=f"💌 <b>Сообщение от @{sender_user.nickname}:</b>\n\n{caption}" if caption else f"💌 <b>Сообщение от @{sender_user.nickname}:</b>",
                reply_markup=get_message_actions_keyboard(anon_msg.id),
                parse_mode="HTML"
            )
        elif media_type == "video":
            await bot.send_video(
                chat_id=recipient.telegram_id,
                video=media_id,
                caption=f"💌 <b>Сообщение от @{sender_user.nickname}:</b>\n\n{caption}" if caption else f"💌 <b>Сообщение от @{sender_user.nickname}:</b>",
                reply_markup=get_message_actions_keyboard(anon_msg.id),
                parse_mode="HTML"
            )
        elif media_type == "animation":
            await bot.send_animation(
                chat_id=recipient.telegram_id,
                animation=media_id,
                caption=f"💌 <b>Сообщение от @{sender_user.nickname}:</b>\n\n{caption}" if caption else f"💌 <b>Сообщение от @{sender_user.nickname}:</b>",
                reply_markup=get_message_actions_keyboard(anon_msg.id),
                parse_mode="HTML"
            )
        elif media_type == "sticker":
            await bot.send_sticker(
                chat_id=recipient.telegram_id,
                sticker=media_id,
                reply_markup=get_message_actions_keyboard(anon_msg.id)
            )
            await bot.send_message(
                chat_id=recipient.telegram_id,
                text=f"💌 <b>Сообщение от @{sender_user.nickname}:</b>\n\n{caption}" if caption else f"💌 <b>Сообщение от @{sender_user.nickname}:</b>",
                parse_mode="HTML"
            )
        else:
            await bot.send_message(
                chat_id=recipient.telegram_id,
                text=f"💌 <b>Сообщение от @{sender_user.nickname}:</b>\n\n{content}",
                reply_markup=get_message_actions_keyboard(anon_msg.id),
                parse_mode="HTML"
            )
        
        # Копии сообщений больше не отправляются администраторам
        # Информация доступна только при жалобе

        # Финальный ответ
        success_msg = f"✅ Сообщение отправлено для @{recipient_nickname}!"
        if message.reply_markup: # Если это было сообщение со списком
            await message.edit_text(success_msg)
            await message.answer("Возврат в меню:", reply_markup=get_main_menu())
        else:
            await message.answer(success_msg, reply_markup=get_main_menu())
            
    except Exception as e:
        await message.answer(f"❌ Ошибка отправки: {e}", reply_markup=get_main_menu())
    
    await state.clear()


@router.callback_query(F.data.startswith("reply_to:"))
async def reply_to_message(callback: CallbackQuery, state: FSMContext, db: Database):
    """Ответ на сообщение"""
    message_id = int(callback.data.split(":")[1])
    msg = await db.get_message_by_id(message_id)
    if not msg or msg.receiver.telegram_id != callback.from_user.id:
        await callback.answer("❌ Сообщение не найдено", show_alert=True)
        return
    
    # Проверяем блокировку (если получатель заблокировал отправителя)
    is_blocked = await db.is_blocked(callback.from_user.id, msg.sender.telegram_id)
    if is_blocked:
        await callback.answer("🚫 Вы заблокировали пользователя. Сначала разблокируйте.", show_alert=True)
        return
    
    await state.update_data(reply_to_user_id=msg.sender.telegram_id)
    await state.set_state(MessageStates.waiting_for_reply)
    await callback.message.answer(
        "✏️ <b>Ответить пользователю</b>\n\nВведите текст ответа:",
        reply_markup=get_cancel_keyboard(),
        parse_mode="HTML"
    )
    await callback.answer()


@router.message(MessageStates.waiting_for_reply)
async def process_reply_message(message: Message, state: FSMContext, db: Database, bot: Bot, bot_config: BotConfig):
    """Обработка ответа пользователю"""
    content = ""
    media_type = None
    media_id = None
    caption = None
    
    if message.text:
        content = message.text
    elif message.photo:
        media_type = "photo"
        media_id = message.photo[-1].file_id
        caption = message.caption or ""
    elif message.video:
        media_type = "video"
        media_id = message.video.file_id
        caption = message.caption or ""
    elif message.animation:
        media_type = "animation"
        media_id = message.animation.file_id
        caption = message.caption or ""
    elif message.sticker:
        media_type = "sticker"
        media_id = message.sticker.file_id
        caption = ""
    else:
        await message.answer(
            "❌ Неподдерживаемый тип контента.\n"
            "Отправьте текст, фото, видео, гифку или стикер.",
            reply_markup=get_cancel_keyboard()
        )
        return
    
    if content:
        is_valid, error = Validators.validate_message_content(content)
        if not is_valid:
            await message.answer(f"❌ <b>Ошибка:</b> {error}", reply_markup=get_cancel_keyboard(), parse_mode="HTML")
            return
        
        is_safe, issues = ContentFilter.check_content(content)
        if not is_safe:
            await message.answer(
                f"⚠️ <b>Внимание!</b>\n\nВ вашем сообщении обнаружены: {', '.join(issues)}\n"
                f"Ссылки запрещены.",
                reply_markup=get_main_menu(),
                parse_mode="HTML"
            )
            await state.clear()
            return
    
    if caption:
        is_valid, error = Validators.validate_message_content(caption)
        if not is_valid:
            await message.answer(f"❌ <b>Ошибка:</b> {error}", reply_markup=get_cancel_keyboard(), parse_mode="HTML")
            return
        
        is_safe, issues = ContentFilter.check_content(caption)
        if not is_safe:
            await message.answer(
                f"⚠️ <b>Внимание!</b>\n\nВ вашем сообщении обнаружены: {', '.join(issues)}\n"
                f"Ссылки запрещены.",
                reply_markup=get_main_menu(),
                parse_mode="HTML"
            )
            await state.clear()
            return
    
    data = await state.get_data()
    receiver_id = data.get("reply_to_user_id")
    if not receiver_id:
        await message.answer("❌ Ошибка: получатель не найден.", reply_markup=get_main_menu())
        await state.clear()
        return
    
    receiver = await db.get_user_by_telegram_id(receiver_id)
    sender = await db.get_user_by_telegram_id(message.from_user.id)
    if not receiver or not sender:
        await message.answer("❌ Ошибка: пользователь не найден.", reply_markup=get_main_menu())
        await state.clear()
        return
    
    # Проверяем, не заблокировал ли получатель отправителя
    if await db.is_blocked(receiver.telegram_id, sender.telegram_id):
        await message.answer("❌ Вы заблокированы этим пользователем.", reply_markup=get_main_menu())
        await state.clear()
        return
    
    await db.log_action(sender.telegram_id, "message")
    
    anon_msg = await db.create_anonymous_message(
        sender.telegram_id,
        receiver.telegram_id,
        content or caption or "",
        media_type=media_type,
        media_id=media_id,
        caption=caption
    )
    
    if media_type == "photo":
        await bot.send_photo(
            chat_id=receiver.telegram_id,
            photo=media_id,
            caption=f"💬 <b>Ответ от @{sender.nickname}:</b>\n\n{caption}" if caption else f"💬 <b>Ответ от @{sender.nickname}:</b>",
            reply_markup=get_message_actions_keyboard(anon_msg.id),
            parse_mode="HTML"
        )
    elif media_type == "video":
        await bot.send_video(
            chat_id=receiver.telegram_id,
            video=media_id,
            caption=f"💬 <b>Ответ от @{sender.nickname}:</b>\n\n{caption}" if caption else f"💬 <b>Ответ от @{sender.nickname}:</b>",
            reply_markup=get_message_actions_keyboard(anon_msg.id),
            parse_mode="HTML"
        )
    elif media_type == "animation":
        await bot.send_animation(
            chat_id=receiver.telegram_id,
            animation=media_id,
            caption=f"💬 <b>Ответ от @{sender.nickname}:</b>\n\n{caption}" if caption else f"💬 <b>Ответ от @{sender.nickname}:</b>",
            reply_markup=get_message_actions_keyboard(anon_msg.id),
            parse_mode="HTML"
        )
    elif media_type == "sticker":
        await bot.send_sticker(
            chat_id=receiver.telegram_id,
            sticker=media_id,
            reply_markup=get_message_actions_keyboard(anon_msg.id)
        )
        await bot.send_message(
            chat_id=receiver.telegram_id,
            text=f"💬 <b>Ответ от @{sender.nickname}:</b>\n\n{caption}" if caption else f"💬 <b>Ответ от @{sender.nickname}:</b>",
            parse_mode="HTML"
        )
    else:
        await bot.send_message(
            chat_id=receiver.telegram_id,
            text=f"💬 <b>Ответ от @{sender.nickname}:</b>\n\n{content}",
            reply_markup=get_message_actions_keyboard(anon_msg.id),
            parse_mode="HTML"
        )
    
    # Копии ответов больше не отправляются администраторам
    # Информация доступна только при жалобе

    await message.answer("✅ Ответ отправлен!", reply_markup=get_main_menu())
    await state.clear()

@router.callback_query(F.data.startswith("block_sender:"))
async def block_sender_callback(callback: CallbackQuery, db: Database, bot: Bot):
    message_id = int(callback.data.split(":")[1])
    if await db.block_user_by_message(message_id, callback.from_user.id):
        msg = await db.get_message_by_id(message_id)
        if msg:
            try:
                await bot.send_message(
                    chat_id=msg.sender.telegram_id,
                    text="🚫 Пользователь ограничил возможность писать ему."
                )
            except Exception:
                pass
        await callback.answer("🚫 Отправитель заблокирован.", show_alert=True)
        await callback.message.edit_reply_markup(reply_markup=None)
    else:
        await callback.answer("❌ Ошибка", show_alert=True)

@router.callback_query(F.data.startswith("report:"))
async def report_message_callback(callback: CallbackQuery, db: Database, bot: Bot, bot_config: BotConfig):
    message_id = int(callback.data.split(":")[1])
    report = await db.create_report(message_id, callback.from_user.id)
    if not report:
        await callback.answer("❌ Вы уже жаловались", show_alert=True)
        return

    msg = await db.get_message_by_id(message_id)
    from keyboards.reply import get_admin_report_actions

    # Полная информация доступна только при жалобе
    created_at = msg.created_at.strftime('%d.%m.%Y %H:%M')
    report_text = (
        "⚠️ <b>ЖАЛОБА НА СООБЩЕНИЕ</b>\n\n"
        f"<b>Нарушитель (отправитель):</b>\n"
        f"• Псевдоним: @{msg.sender.nickname}\n"
        f"• Telegram ID: <code>{msg.sender.telegram_id}</code>\n\n"
        f"<b>Жалобщик (получатель):</b>\n"
        f"• Псевдоним: @{msg.receiver.nickname}\n"
        f"• Telegram ID: <code>{msg.receiver.telegram_id}</code>\n\n"
        f"<b>Дата сообщения:</b> {created_at}\n"
        f"<b>Message ID:</b> {msg.id}\n\n"
        f"<b>Текст сообщения:</b>\n{msg.content or msg.caption or '—'}"
    )

    for admin_id in bot_config.admin_ids:
        try:
            await bot.send_message(
                admin_id,
                report_text,
                reply_markup=get_admin_report_actions(msg.sender.telegram_id),
                parse_mode="HTML"
            )
        except:
            pass

    await callback.answer("✅ Жалоба отправлена.", show_alert=True)
    await callback.message.edit_reply_markup(reply_markup=None)
