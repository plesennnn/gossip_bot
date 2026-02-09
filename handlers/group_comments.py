from aiogram import Router, F, Bot
from aiogram.types import Message

from database import Database
from config import AppConfig

router = Router()


def _is_target_group(message: Message, app_config: AppConfig) -> bool:
    return app_config.comments_group_id is not None and message.chat.id == app_config.comments_group_id


@router.message(F.new_chat_members)
async def handle_join(message: Message, db: Database, bot: Bot, app_config: AppConfig):
    """Удаляем сервисное сообщение и проверяем регистрацию"""
    if not _is_target_group(message, app_config):
        return

    # Удаляем сервисное сообщение о входе
    try:
        await message.delete()
    except Exception:
        pass

    for member in message.new_chat_members:
        if member.is_bot:
            continue
        user = await db.get_user_by_telegram_id(member.id)
        if not user or not user.nickname:
            try:
                await bot.ban_chat_member(chat_id=message.chat.id, user_id=member.id)
                await bot.unban_chat_member(chat_id=message.chat.id, user_id=member.id)
            except Exception:
                pass


@router.message(F.chat.type.in_({"group", "supergroup"}))
async def handle_group_message(message: Message, db: Database, bot: Bot, app_config: AppConfig):
    """Анонимные комменты с префиксом псевдонима"""
    if not _is_target_group(message, app_config):
        return

    if not message.from_user or message.from_user.is_bot:
        return

    user = await db.get_user_by_telegram_id(message.from_user.id)
    if not user or not user.nickname:
        # удаляем сообщение и уведомляем в личке
        try:
            await message.delete()
        except Exception:
            pass
        try:
            await bot.send_message(
                message.from_user.id,
                "❗️Чтобы писать в комментариях, сначала установите псевдоним в боте."
            )
        except Exception:
            pass
        return

    prefix = f"@{user.nickname}: "
    reply_id = message.reply_to_message.message_id if message.reply_to_message else None

    # удаляем оригинал
    try:
        await message.delete()
    except Exception:
        pass

    if message.text:
        await bot.send_message(
            message.chat.id,
            f"{prefix}{message.text}",
            reply_to_message_id=reply_id
        )
    elif message.photo:
        caption = message.caption or ""
        await bot.send_photo(
            message.chat.id,
            photo=message.photo[-1].file_id,
            caption=f"{prefix}{caption}" if caption else prefix,
            reply_to_message_id=reply_id
        )
    elif message.video:
        caption = message.caption or ""
        await bot.send_video(
            message.chat.id,
            video=message.video.file_id,
            caption=f"{prefix}{caption}" if caption else prefix,
            reply_to_message_id=reply_id
        )
    elif message.animation:
        caption = message.caption or ""
        await bot.send_animation(
            message.chat.id,
            animation=message.animation.file_id,
            caption=f"{prefix}{caption}" if caption else prefix,
            reply_to_message_id=reply_id
        )
    elif message.sticker:
        await bot.send_sticker(
            message.chat.id,
            sticker=message.sticker.file_id,
            reply_to_message_id=reply_id
        )
        await bot.send_message(
            message.chat.id,
            prefix.rstrip(),
            reply_to_message_id=reply_id
        )
