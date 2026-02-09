import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from config import load_config
from database import Database

# Импорт handlers
from handlers import start, posts, messages, profile, admin, donations, info, group_comments

# Импорт middlewares
from middlewares.auth import AuthMiddleware, SpamProtectionMiddleware


async def main():
    """Главная функция запуска бота"""
    
    # Настройка логирования
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    logger = logging.getLogger(__name__)
    
    # Загрузка конфигурации
    bot_config, db_config, app_config = load_config()
    logger.info("Конфигурация загружена")
    
    # Инициализация базы данных
    db = Database(db_config.url)
    await db.init_db()
    logger.info("База данных инициализирована")
    
    # Инициализация бота и диспетчера
    bot = Bot(token=bot_config.token)
    storage = MemoryStorage()
    dp = Dispatcher(storage=storage)
    
    # Регистрация middlewares
    dp.message.middleware(AuthMiddleware(db, bot_config))
#    dp.message.middleware(SpamProtectionMiddleware(db, app_config.spam_threshold))
    dp.callback_query.middleware(AuthMiddleware(db, bot_config))
    dp.callback_query.middleware(SpamProtectionMiddleware(db, app_config.spam_threshold))
    logger.info("Middlewares зарегистрированы")
    
    # Регистрация handlers
    dp.include_router(start.router)
    dp.include_router(posts.router)
    dp.include_router(messages.router)
    dp.include_router(profile.router)
    dp.include_router(admin.router)
    dp.include_router(donations.router)
    dp.include_router(info.router)
    dp.include_router(group_comments.router)
    logger.info("Handlers зарегистрированы")
    
    # Передача зависимостей в handlers через workflow_data
    dp.workflow_data.update({
        "db": db,
        "bot_config": bot_config,
        "app_config": app_config
    })
    
    try:
        logger.info("Бот запущен!")
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await bot.session.close()
        logger.info("Бот остановлен")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 Бот остановлен пользователем")
