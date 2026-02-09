from aiogram import Router, F, Bot
from aiogram.types import CallbackQuery, Message
from aiogram.filters import Command

from database import Database
from config import BotConfig

router = Router()


def is_admin(user_id: int, bot_config: BotConfig) -> bool:
    """Проверка, является ли пользователь администратором"""
    return user_id in bot_config.admin_ids


@router.callback_query(F.data.startswith("admin_block:"))
async def admin_block_user(
    callback: CallbackQuery,
    db: Database,
    bot: Bot,
    bot_config: BotConfig
):
    """Глобальная блокировка пользователя администратором"""

    if not is_admin(callback.from_user.id, bot_config):
        await callback.answer("❌ Нет доступа", show_alert=True)
        return

    user_telegram_id = int(callback.data.split(":")[1])

    # Проверяем, не пытаемся ли мы забанить администратора
    if is_admin(user_telegram_id, bot_config):
        await callback.answer("❌ Невозможно заблокировать администратора!", show_alert=True)
        return

    # Блокируем пользователя
    success = await db.block_user(user_telegram_id)
    
    if success:
        user = await db.get_user_by_telegram_id(user_telegram_id)
        
        # Уведомляем пользователя
        try:
            await bot.send_message(
                chat_id=user_telegram_id,
                text=(
                    "🚫 <b>Ваш аккаунт был заблокирован</b>\n\n"
                    "Причина: нарушение правил сообщества.\n\n"
                    "Вы больше не можете:\n"
                    "• Публиковать посты\n"
                    "• Отправлять анонимные сообщения\n"
                    "• Менять псевдоним\n\n"
                    "Для разблокировки обратитесь к администратору."
                ),
                parse_mode="HTML"
            )
        except Exception:
            pass  # Пользователь мог заблокировать бота
        
        await callback.answer(
            f"✅ Пользователь @{user.nickname} заблокирован",
            show_alert=True
        )
        await callback.message.edit_reply_markup(reply_markup=None)
    else:
        await callback.answer("❌ Ошибка блокировки", show_alert=True)


@router.callback_query(F.data == "admin_ignore")
async def admin_ignore_report(callback: CallbackQuery, bot_config: BotConfig):
    """Игнорирование жалобы администратором"""
    
    if not is_admin(callback.from_user.id, bot_config):
        await callback.answer("❌ Нет доступа", show_alert=True)
        return
    
    await callback.answer("✅ Жалоба проигнорирована", show_alert=True)
    await callback.message.edit_reply_markup(reply_markup=None)


# Дополнительные команды для администратора


@router.message(Command("unblock"))
async def cmd_unblock(
    message: Message,
    db: Database,
    bot_config: BotConfig
):
    """Разблокировать пользователя (только для администратора)"""
    
    if not is_admin(message.from_user.id, bot_config):
        return
    
    # Формат: /unblock 123456789
    try:
        parts = message.text.split()
        if len(parts) != 2:
            await message.answer(
                "❌ Неверный формат.\n"
                "Используйте: /unblock <telegram_id>"
            )
            return
        
        user_telegram_id = int(parts[1])
        user = await db.get_user_by_telegram_id(user_telegram_id)
        if not user:
            await message.answer("❌ Пользователь не найден")
            return
        
        await db.unblock_user(user_telegram_id)
        await db.clear_user_blocks(user_telegram_id)
        
        await message.answer(
            f"✅ Пользователь @{user.nickname} (ID: {user_telegram_id}) разблокирован"
        )
    
    except ValueError:
        await message.answer("❌ Неверный ID пользователя")
    except Exception as e:
        await message.answer(f"❌ Ошибка: {str(e)}")


@router.message(Command("unban"))
async def cmd_unban(
    message: Message,
    db: Database,
    bot_config: BotConfig
):
    """Глобальный разбан пользователя (только для администратора)"""
    
    if not is_admin(message.from_user.id, bot_config):
        return
    
    # Формат: /unban 123456789
    try:
        parts = message.text.split()
        if len(parts) != 2:
            await message.answer(
                "❌ Неверный формат.\n"
                "Используйте: /unban <telegram_id>"
            )
            return
        
        user_telegram_id = int(parts[1])
        user = await db.get_user_by_telegram_id(user_telegram_id)
        if not user:
            await message.answer("❌ Пользователь не найден")
            return
        
        await db.unblock_user(user_telegram_id)
        await db.clear_user_blocks(user_telegram_id)
        
        await message.answer(
            f"✅ Пользователь @{user.nickname} (ID: {user_telegram_id}) разблокирован"
        )
    
    except ValueError:
        await message.answer("❌ Неверный ID пользователя")
    except Exception as e:
        await message.answer(f"❌ Ошибка: {str(e)}")


@router.message(Command("stats"))
async def cmd_stats(
    message: Message,
    db: Database,
    bot_config: BotConfig
):
    """Статистика бота (только для администратора)"""
    
    if not is_admin(message.from_user.id, bot_config):
        return
    
    # TODO: Добавить методы для получения статистики в Database
    await message.answer(
        "📊 <b>Статистика бота</b>\n\n"
        "🚧 В разработке...",
        parse_mode="HTML"
    )
