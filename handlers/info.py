from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message

router = Router()


@router.message(Command("terms"))
async def cmd_terms(message: Message):
    """Правила сообщества"""
    text = (
        "📜 <b>Правила сообщества</b>\n\n"
        "Запрещено:\n"
        "• Реклама и спам\n"
        "• Ссылки на сторонние ресурсы и Telegram‑каналы\n"
        "• незаконные материалы\n\n"
        "Нарушения могут привести к блокировке."
    )
    await message.answer(text, parse_mode="HTML")


@router.message(F.text == "📜 Правила")
async def terms_button(message: Message):
    await cmd_terms(message)


@router.message(Command("support"))
async def cmd_support(message: Message):
    """Поддержка"""
    text = (
        "🆘 <b>Поддержка</b>\n\n"
        "Если возникли вопросы — напишите администратору.\n\n пишите @owner В БОТЕ!!"
    )
    await message.answer(text, parse_mode="HTML")


@router.message(F.text == "🆘 Поддержка")
async def support_button(message: Message):
    await cmd_support(message)
