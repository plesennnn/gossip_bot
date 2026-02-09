import json
import asyncio
from datetime import datetime
from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery, InputMediaPhoto, InputMediaVideo
from aiogram.fsm.context import FSMContext

from database import Database, PostStatus
from states.user_states import PostStates
from keyboards.reply import get_cancel_keyboard, get_main_menu, get_moderation_keyboard
from utils.validators import Validators, ContentFilter
from config import BotConfig

router = Router()

_media_group_cache: dict[str, dict] = {}


def _media_group_key(message: Message) -> str:
    return f"{message.from_user.id}:{message.media_group_id}"


async def _process_media_group(key: str, db: Database, bot: Bot, bot_config: BotConfig):
    await asyncio.sleep(1.2)
    data = _media_group_cache.pop(key, None)
    if not data:
        return
    
    messages: list[Message] = data["messages"]
    state: FSMContext = data["state"]
    
    messages.sort(key=lambda m: m.message_id)
    content = ""
    media_items: list[dict] = []
    
    for msg in messages:
        if msg.photo:
            media_items.append({"type": "photo", "file_id": msg.photo[-1].file_id})
        elif msg.video:
            media_items.append({"type": "video", "file_id": msg.video.file_id})
        if not content and msg.caption:
            content = msg.caption
    
    if not media_items:
        await messages[0].answer(
            "❌ Неподдерживаемый тип альбома.\n"
            "Отправьте несколько фото/видео.",
            reply_markup=get_cancel_keyboard()
        )
        return
    
    # Валидация текста (может быть пустым)
    is_valid, error = Validators.validate_post_content(content, allow_empty=True)
    if not is_valid:
        await messages[0].answer(
            f"❌ <b>Ошибка:</b> {error}",
            reply_markup=get_cancel_keyboard(),
            parse_mode="HTML"
        )
        return
    
    is_safe, issues = ContentFilter.check_content(content)
    user = await db.get_user_by_telegram_id(messages[0].from_user.id)
    has_promo_slot = bool(user and user.promo_posts_left > 0)
    has_autopost = bool(user and user.autoposts_left > 0)
    if not is_safe and not has_promo_slot:
        await messages[0].answer(
            f"⚠️ <b>Внимание!</b>\n\n"
            f"В вашем посте обнаружены потенциальные проблемы:\n"
            f"• {', '.join(issues)}\n\n"
            f"Пост будет отправлен на модерацию, но может быть отклонён.",
            parse_mode="HTML"
        )
    if not is_safe and has_promo_slot:
        await db.consume_promo_post(messages[0].from_user.id)
    
    await db.log_action(messages[0].from_user.id, "post")
    
    try:
        post = await db.create_post(
            author_id=messages[0].from_user.id,
            content=content,
            media_type="media_group",
            media_ids=json.dumps(media_items),
            is_promo=not is_safe
        )
        
        user = await db.get_user_by_telegram_id(messages[0].from_user.id)
        moderation_text = (
            "📝 <b>НОВЫЙ ПОСТ НА МОДЕРАЦИИ</b>\n\n"
            f"<b>Автор:</b> @{user.nickname}\n"
            f"<b>Telegram ID:</b> <code>{user.telegram_id}</code>\n"
            f"<b>Дата:</b> {post.created_at.strftime('%d.%m.%Y %H:%M')}\n\n"
            f"<b>Содержимое:</b>\n"
            f"{content or '—'}\n\n"
            f"<b>Post ID:</b> {post.id}\n"
            f"<b>Промо:</b> {'да' if post.is_promo else 'нет'}"
        )
        
        media_group = []
        for item in media_items:
            if item["type"] == "photo":
                media_group.append(InputMediaPhoto(media=item["file_id"]))
            elif item["type"] == "video":
                media_group.append(InputMediaVideo(media=item["file_id"]))

        if has_autopost:
            await db.consume_autopost(messages[0].from_user.id)
            sent_messages = await bot.send_media_group(chat_id=bot_config.channel_id, media=media_group)
            await db.approve_post(post.id, sent_messages[0].message_id)
            await messages[0].answer(
                "✅ Пост опубликован без модерации!",
                reply_markup=get_main_menu()
            )
            await state.clear()
            return
        
        for admin_id in bot_config.admin_ids:
            try:
                await bot.send_media_group(chat_id=admin_id, media=media_group)
                await bot.send_message(
                    chat_id=admin_id,
                    text=moderation_text,
                    reply_markup=get_moderation_keyboard(post.id),
                    parse_mode="HTML"
                )
            except Exception:
                pass
        
        await messages[0].answer(
            "✅ Пост отправлен на модерацию!\n\n"
            "Администратор проверит его и опубликует в канале.\n"
            "Вы получите уведомление о результате.",
            reply_markup=get_main_menu()
        )
        await state.clear()
    except Exception as e:
        await messages[0].answer(
            f"❌ Ошибка при создании поста: {str(e)}",
            reply_markup=get_main_menu()
        )
        await state.clear()


async def _collect_media_group(message: Message, state: FSMContext, db: Database, bot: Bot, bot_config: BotConfig):
    key = _media_group_key(message)
    entry = _media_group_cache.get(key)
    if not entry:
        entry = {"messages": [], "state": state}
        _media_group_cache[key] = entry
        asyncio.create_task(_process_media_group(key, db, bot, bot_config))
    
    entry["messages"].append(message)


@router.message(F.text == "📝 Написать пост")
async def start_post_creation(message: Message, state: FSMContext):
    """Начало создания поста"""
    await message.answer(
        "📝 <b>Создание поста</b>\n\n"
        "Отправьте содержимое поста:\n"
        "• Текст\n"
        "• Фото (с подписью или без)\n"
        "• Видео (с подписью или без)\n"
        "• Гифка (анимация)\n"
        "• Стикер\n"
        "• Альбом (несколько фото/видео)\n\n"
        "⚠️ Пост будет отправлен на модерацию администратору.\n"
        "После одобрения он появится в канале.",
        reply_markup=get_cancel_keyboard(),
        parse_mode="HTML"
    )
    await state.set_state(PostStates.waiting_for_content)


@router.message(PostStates.waiting_for_content, F.text == "❌ Отмена")
async def cancel_post(message: Message, state: FSMContext):
    """Отмена создания поста"""
    await message.answer(
        "❌ Создание поста отменено.",
        reply_markup=get_main_menu()
    )
    await state.clear()


@router.message(PostStates.waiting_for_content)
async def process_post_content(
    message: Message,
    state: FSMContext,
    db: Database,
    bot: Bot,
    bot_config: BotConfig
):
    """Обработка содержимого поста"""
    
    # Определяем тип контента
    media_type = None
    media_ids = None
    content = ""
    
    if message.photo:
        media_type = "photo"
        media_ids = json.dumps([message.photo[-1].file_id])
        content = message.caption or ""
    elif message.video:
        media_type = "video"
        media_ids = json.dumps([message.video.file_id])
        content = message.caption or ""
    elif message.animation:
        media_type = "animation"
        media_ids = json.dumps([message.animation.file_id])
        content = message.caption or ""
    elif message.sticker:
        media_type = "sticker"
        media_ids = json.dumps([message.sticker.file_id])
        content = ""
    elif message.media_group_id:
        await _collect_media_group(message, state, db, bot, bot_config)
        return
    elif message.text:
        content = message.text
    else:
        await message.answer(
            "❌ Неподдерживаемый тип контента.\n"
            "Отправьте текст, фото, видео, гифку или стикер.",
            reply_markup=get_cancel_keyboard()
        )
        return
    
    # Rate limit для стикеров и гифок
    if media_type in {"sticker", "animation"}:
        last_time = await db.get_last_action_time(message.from_user.id, f"{media_type}_post")
        if last_time:
            seconds_passed = (datetime.utcnow() - last_time).total_seconds()
            if seconds_passed < 15:
                wait_seconds = int(15 - seconds_passed)
                await message.answer(
                    f"⏳ Пожалуйста, подождите {wait_seconds} сек. перед отправкой следующего "
                    f"{'стикера' if media_type == 'sticker' else 'гифки'}.",
                    reply_markup=get_cancel_keyboard()
                )
                return
    
    # Валидация контента
    is_valid, error = Validators.validate_post_content(content, allow_empty=media_type is not None)
    if not is_valid:
        await message.answer(
            f"❌ <b>Ошибка:</b> {error}",
            reply_markup=get_cancel_keyboard(),
            parse_mode="HTML"
        )
        return
    
    # Проверка на спам и запрещённый контент
    is_safe, issues = ContentFilter.check_content(content)
    user = await db.get_user_by_telegram_id(message.from_user.id)
    has_promo_slot = bool(user and user.promo_posts_left > 0)
    has_autopost = bool(user and user.autoposts_left > 0)
    if not is_safe and not has_promo_slot:
        await message.answer(
            f"⚠️ <b>Внимание!</b>\n\n"
            f"В вашем посте обнаружены потенциальные проблемы:\n"
            f"• {', '.join(issues)}\n\n"
            f"Пост будет отправлен на модерацию, но может быть отклонён.",
            parse_mode="HTML"
        )
    if not is_safe and has_promo_slot:
        await db.consume_promo_post(message.from_user.id)
    
    # Логируем действие для антиспама
    await db.log_action(message.from_user.id, "post")
    if not is_safe and has_promo_slot:
        await db.consume_promo_post(message.from_user.id)
    if media_type in {"sticker", "animation"}:
        await db.log_action(message.from_user.id, f"{media_type}_post")
    
    # Создаём пост в БД
    try:
        post = await db.create_post(
            author_id=message.from_user.id,
            content=content,
            media_type=media_type,
            media_ids=media_ids,
            is_promo=not is_safe
        )
        
        # Получаем данные автора
        user = await db.get_user_by_telegram_id(message.from_user.id)
        
        # Автопост без модерации
        if has_autopost:
            await db.consume_autopost(message.from_user.id)
            if content and content.strip():
                channel_text = f"{content}\n\n👤 Автор: @{user.nickname}"
            else:
                channel_text = f"👤 Автор: @{user.nickname}"
            
            if media_type == "photo":
                sent_message = await bot.send_photo(
                    chat_id=bot_config.channel_id,
                    photo=json.loads(media_ids)[0],
                    caption=channel_text
                )
            elif media_type == "video":
                sent_message = await bot.send_video(
                    chat_id=bot_config.channel_id,
                    video=json.loads(media_ids)[0],
                    caption=channel_text
                )
            elif media_type == "animation":
                sent_message = await bot.send_animation(
                    chat_id=bot_config.channel_id,
                    animation=json.loads(media_ids)[0],
                    caption=channel_text
                )
            elif media_type == "sticker":
                sent_message = await bot.send_sticker(
                    chat_id=bot_config.channel_id,
                    sticker=json.loads(media_ids)[0]
                )
                await bot.send_message(
                    chat_id=bot_config.channel_id,
                    text=channel_text
                )
            elif media_type == "media_group":
                media_items = json.loads(media_ids)
                media_group = []
                caption_set = False
                for item in media_items:
                    caption = None
                    if channel_text and not caption_set:
                        caption = channel_text
                        caption_set = True
                    if item["type"] == "photo":
                        media_group.append(InputMediaPhoto(media=item["file_id"], caption=caption))
                    elif item["type"] == "video":
                        media_group.append(InputMediaVideo(media=item["file_id"], caption=caption))
                sent_messages = await bot.send_media_group(chat_id=bot_config.channel_id, media=media_group)
                sent_message = sent_messages[0]
            else:
                sent_message = await bot.send_message(
                    chat_id=bot_config.channel_id,
                    text=channel_text
                )
            
            await db.approve_post(post.id, sent_message.message_id)
            await message.answer(
                "✅ Пост опубликован без модерации!",
                reply_markup=get_main_menu()
            )
            await state.clear()
            return
        
        # Отправляем администратору на модерацию
        moderation_text = (
            "📝 <b>НОВЫЙ ПОСТ НА МОДЕРАЦИИ</b>\n\n"
            f"<b>Автор:</b> @{user.nickname}\n"
            f"<b>Telegram ID:</b> <code>{user.telegram_id}</code>\n"
            f"<b>Дата:</b> {post.created_at.strftime('%d.%m.%Y %H:%M')}\n\n"
            f"<b>Содержимое:</b>\n"
            f"{content or '—'}\n\n"
            f"<b>Post ID:</b> {post.id}\n"
            f"<b>Промо:</b> {'да' if post.is_promo else 'нет'}"
        )
        
        # Отправляем контент администраторам
        for admin_id in bot_config.admin_ids:
            try:
                if media_type == "photo":
                    await bot.send_photo(
                        chat_id=admin_id,
                        photo=json.loads(media_ids)[0],
                        caption=moderation_text,
                        reply_markup=get_moderation_keyboard(post.id),
                        parse_mode="HTML"
                    )
                elif media_type == "video":
                    await bot.send_video(
                        chat_id=admin_id,
                        video=json.loads(media_ids)[0],
                        caption=moderation_text,
                        reply_markup=get_moderation_keyboard(post.id),
                        parse_mode="HTML"
                    )
                elif media_type == "animation":
                    await bot.send_animation(
                        chat_id=admin_id,
                        animation=json.loads(media_ids)[0],
                        caption=moderation_text,
                        reply_markup=get_moderation_keyboard(post.id),
                        parse_mode="HTML"
                    )
                elif media_type == "sticker":
                    await bot.send_sticker(
                        chat_id=admin_id,
                        sticker=json.loads(media_ids)[0]
                    )
                    await bot.send_message(
                        chat_id=admin_id,
                        text=moderation_text,
                        reply_markup=get_moderation_keyboard(post.id),
                        parse_mode="HTML"
                    )
                else:
                    await bot.send_message(
                        chat_id=admin_id,
                        text=moderation_text,
                        reply_markup=get_moderation_keyboard(post.id),
                        parse_mode="HTML"
                    )
            except Exception:
                pass
        
        await message.answer(
            "✅ Пост отправлен на модерацию!\n\n"
            "Администратор проверит его и опубликует в канале.\n"
            "Вы получите уведомление о результате.",
            reply_markup=get_main_menu()
        )
        
    except Exception as e:
        await message.answer(
            f"❌ Ошибка при создании поста: {str(e)}",
            reply_markup=get_main_menu()
        )
    
    await state.clear()


@router.callback_query(F.data.startswith("approve_post:"))
async def approve_post_callback(
    callback: CallbackQuery,
    db: Database,
    bot: Bot,
    bot_config: BotConfig
):
    """Одобрение поста администратором"""
    post_id = int(callback.data.split(":")[1])
    
    # Получаем пост с автором
    post = await db.get_post_with_author(post_id)
    
    if not post:
        await callback.answer("❌ Пост не найден", show_alert=True)
        return
    
    if post.status != PostStatus.PENDING:
        await callback.answer("⚠️ Пост уже обработан", show_alert=True)
        await callback.message.edit_reply_markup(reply_markup=None)
        return
    
    try:
        # Формируем текст для канала
        if post.content and post.content.strip():
            channel_text = f"{post.content}\n\n👤 Автор: @{post.author.nickname}"
        else:
            channel_text = f"👤 Автор: @{post.author.nickname}"
        
        # Публикуем в канал
        if post.media_type == "photo":
            sent_message = await bot.send_photo(
                chat_id=bot_config.channel_id,
                photo=json.loads(post.media_ids)[0],
                caption=channel_text
            )
        elif post.media_type == "video":
            sent_message = await bot.send_video(
                chat_id=bot_config.channel_id,
                video=json.loads(post.media_ids)[0],
                caption=channel_text
            )
        elif post.media_type == "media_group":
            media_items = json.loads(post.media_ids)
            media_group = []
            caption_set = False
            for item in media_items:
                caption = None
                if channel_text and not caption_set:
                    caption = channel_text
                    caption_set = True
                if item["type"] == "photo":
                    media_group.append(InputMediaPhoto(media=item["file_id"], caption=caption))
                elif item["type"] == "video":
                    media_group.append(InputMediaVideo(media=item["file_id"], caption=caption))
            sent_messages = await bot.send_media_group(chat_id=bot_config.channel_id, media=media_group)
            sent_message = sent_messages[0]
        elif post.media_type == "animation":
            sent_message = await bot.send_animation(
                chat_id=bot_config.channel_id,
                animation=json.loads(post.media_ids)[0],
                caption=channel_text
            )
        elif post.media_type == "sticker":
            sent_message = await bot.send_sticker(
                chat_id=bot_config.channel_id,
                sticker=json.loads(post.media_ids)[0]
            )
            await bot.send_message(
                chat_id=bot_config.channel_id,
                text=channel_text
            )
        else:
            sent_message = await bot.send_message(
                chat_id=bot_config.channel_id,
                text=channel_text
            )
        
        # Обновляем статус поста
        await db.approve_post(post_id, sent_message.message_id)
        
        # Уведомляем автора
        await bot.send_message(
            chat_id=post.author.telegram_id,
            text="✅ <b>Ваш пост одобрен и опубликован в канале!</b>",
            parse_mode="HTML"
        )
        
        await callback.message.edit_reply_markup(reply_markup=None)
        await callback.answer("✅ Пост одобрен и опубликован!", show_alert=True)
        
    except Exception as e:
        await callback.answer(f"❌ Ошибка публикации: {str(e)}", show_alert=True)


@router.callback_query(F.data.startswith("reject_post:"))
async def reject_post_callback(
    callback: CallbackQuery,
    db: Database,
    bot: Bot
):
    """Отклонение поста администратором"""
    post_id = int(callback.data.split(":")[1])
    
    # Получаем пост с автором
    post = await db.get_post_with_author(post_id)
    
    if not post:
        await callback.answer("❌ Пост не найден", show_alert=True)
        return
    
    if post.status != PostStatus.PENDING:
        await callback.answer("⚠️ Пост уже обработан", show_alert=True)
        await callback.message.edit_reply_markup(reply_markup=None)
        return
    
    # Обновляем статус
    await db.reject_post(post_id)
    
    # Уведомляем автора
    await bot.send_message(
        chat_id=post.author.telegram_id,
        text="❌ <b>Ваш пост отклонён модератором.</b>\n\n"
             "Возможные причины:\n"
             "• Нарушение правил\n"
             "• Реклама или спам\n"
             "• Неподходящий контент",
        parse_mode="HTML"
    )
    
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.answer("❌ Пост отклонён", show_alert=True)
