from typing import Callable, Dict, Any, Awaitable
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, Message, CallbackQuery
from database import Database, UserStatus
from aiogram.fsm.context import FSMContext
from states.user_states import OnboardingStates
from config import BotConfig

class AuthMiddleware(BaseMiddleware):
    def __init__(self, db: Database, bot_config: BotConfig):
        self.db = db
        self.bot_config = bot_config
        super().__init__()

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any]
    ) -> Any:
        # Получаем данные пользователя
        user_id = event.from_user.id if event.from_user else None
        if not user_id:
            return await handler(event, data)

        # 1. Пропускаем /start
        if isinstance(event, Message) and event.text and event.text.startswith('/start'):
            return await handler(event, data)

        # 2. Проверяем состояние FSM
        state: FSMContext = data.get('state')
        current_state = await state.get_state() if state else None

        # 3. Если мы в процессе регистрации - пропускаем к хендлерам
        if current_state == OnboardingStates.waiting_for_nickname.state:
            return await handler(event, data)

        # 4. Проверка пользователя в БД
        user = await self.db.get_user_by_telegram_id(user_id)

        if not user:
            user = await self.db.create_user(telegram_id=user_id, username=event.from_user.username)
            if isinstance(event, Message):
                await event.answer("👋 Установите псевдоним:")
            return

        # 5. Если нет ника - блокируем всё, кроме процесса установки ника
        if not user.nickname:
            if isinstance(event, Message):
                await event.answer("❗️ Установите псевдоним!")
            elif isinstance(event, CallbackQuery):
                await event.answer("❗️ Сначала установите ник", show_alert=True)
            return

        # 6. Проверка бана (администраторы не могут быть заблокированы)
        if user.status == UserStatus.BLOCKED and user_id not in self.bot_config.admin_ids:
            if isinstance(event, Message):
                await event.answer("🚫 Вы заблокированы.")
            return

        # Пробрасываем юзера в хендлеры
        data['user'] = user
        return await handler(event, data)

class SpamProtectionMiddleware(BaseMiddleware):
    def __init__(self, db: Database, spam_threshold: int):
        self.db = db
        self.spam_threshold = spam_threshold
        super().__init__()

    async def __call__(self, handler, event, data):
        # Защиту от спама применяем ТОЛЬКО к сообщениям
        if not isinstance(event, Message):
            return await handler(event, data)
            
        return await handler(event, data) # Временно упростим, чтобы не мешало
