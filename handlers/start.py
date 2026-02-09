from aiogram import Router, F
from aiogram.filters import CommandStart
from aiogram.types import Message
from aiogram.fsm.context import FSMContext

from database import Database
from states.user_states import OnboardingStates
from keyboards.reply import get_main_menu
from utils.validators import Validators

router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, db: Database):
    """Обработчик команды /start"""
    user = await db.get_user_by_telegram_id(message.from_user.id)
    
    if not user:
        # Создаём нового пользователя
        user = await db.create_user(
            telegram_id=message.from_user.id,
            username=message.from_user.username
        )
        await message.answer(
            "👋 <b>Добро пожаловать в «Анонимки теплицы»!</b>\n\n"
            "Здесь вы можете:\n"
            "• Публиковать анонимные посты в канале\n"
            "• Отправлять анонимные сообщения другим пользователям\n"
            "• Общаться без раскрытия личности\n\n"
            "📝 <b>Для начала установите псевдоним</b>\n"
            "Он будет отображаться под вашими постами.\n\n"
            "Требования:\n"
            "• От 3 до 50 символов\n"
            "• Только буквы, цифры и подчёркивание\n"
            "• Должен быть уникальным\n\n"
            "Введите желаемый псевдоним:",
            parse_mode="HTML"
        )
        await state.set_state(OnboardingStates.waiting_for_nickname)
        return
    
    if not user.nickname:
        # Пользователь есть, но псевдоним не установлен
        await message.answer(
            "📝 <b>Установите псевдоним</b>\n\n"
            "Он будет отображаться под вашими постами в канале.\n\n"
            "Требования:\n"
            "• От 3 до 50 символов\n"
            "• Только буквы, цифры и подчёркивание\n"
            "• Должен быть уникальным\n\n"
            "Введите желаемый псевдоним:",
            parse_mode="HTML"
        )
        await state.set_state(OnboardingStates.waiting_for_nickname)
        return
    
    # Пользователь полностью настроен
    await message.answer(
        f"👋 С возвращением, <b>@{user.nickname}</b>!\n\n"
        f"Выберите действие:",
        reply_markup=get_main_menu(),
        parse_mode="HTML"
    )
    await state.clear()


@router.message(OnboardingStates.waiting_for_nickname)
async def process_nickname(message: Message, state: FSMContext, db: Database):
    """Обработка установки псевдонима"""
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
    
    # Сохранение псевдонима
    success = await db.update_nickname(message.from_user.id, nickname)
    
    if success:
        await message.answer(
            f"✅ Отлично! Ваш псевдоним: <b>@{nickname}</b>\n\n"
            f"Теперь вы можете пользоваться ботом.\n"
            f"Выберите действие:",
            reply_markup=get_main_menu(),
            parse_mode="HTML"
        )
        await state.clear()
    else:
        await message.answer(
            "❌ Произошла ошибка при установке псевдонима.\n"
            "Попробуйте ещё раз:"
        )
