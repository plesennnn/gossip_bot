import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass
class BotConfig:
    """Конфигурация бота"""
    token: str
    admin_ids: list[int]  # Список ID администраторов
    channel_id: str
    
    @property
    def main_admin_id(self) -> int:
        """Возвращает ID главного администратора (первый в списке)"""
        return self.admin_ids[0]
    

@dataclass
class DatabaseConfig:
    """Конфигурация базы данных"""
    host: str
    port: int
    database: str
    user: str
    password: str
    
    @property
    def url(self) -> str:
        """Возвращает URL подключения к PostgreSQL"""
        return f"postgresql+asyncpg://{self.user}:{self.password}@{self.host}:{self.port}/{self.database}"


@dataclass
class AppConfig:
    """Общая конфигурация приложения"""
    nickname_cooldown_days: int
    max_message_length: int
    spam_threshold: int
    stars_monthly_goal: int
    comments_group_id: int | None


def load_config() -> tuple[BotConfig, DatabaseConfig, AppConfig]:
    """Загружает конфигурацию из переменных окружения"""
    
    # Получаем список админов (через запятую)
    admin_ids_str = os.getenv("ADMIN_IDS", os.getenv("ADMIN_ID", ""))
    admin_ids = [int(id.strip()) for id in admin_ids_str.split(",") if id.strip()]
    
    if not admin_ids:
        raise ValueError("ADMIN_IDS must be set in .env file")
    
    bot_config = BotConfig(
        token=os.getenv("BOT_TOKEN"),
        admin_ids=admin_ids,
        channel_id=os.getenv("CHANNEL_ID")
    )
    
    db_config = DatabaseConfig(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", 5432)),
        database=os.getenv("DB_NAME", "gossip_bot"),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD")
    )
    
    app_config = AppConfig(
        nickname_cooldown_days=int(os.getenv("NICKNAME_COOLDOWN_DAYS", 7)),
        max_message_length=int(os.getenv("MAX_MESSAGE_LENGTH", 4000)),
        spam_threshold=int(os.getenv("SPAM_THRESHOLD", 5)),
        stars_monthly_goal=int(os.getenv("STARS_MONTHLY_GOAL", 750)),
        comments_group_id=int(os.getenv("COMMENTS_GROUP_ID")) if os.getenv("COMMENTS_GROUP_ID") else None
    )
    
    return bot_config, db_config, app_config
