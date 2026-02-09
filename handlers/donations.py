from datetime import datetime
from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery, LabeledPrice, PreCheckoutQuery

from database import Database
from keyboards.reply import get_donate_keyboard, get_main_menu
from config import AppConfig

router = Router()

DONATION_AMOUNTS = [10, 50, 100, 500, 1000]


def _monthly_progress_text(total: int, goal: int) -> str:
    return f"Собрано за месяц: {total}/{goal} ⭐"


@router.message(F.text == "💰 Поддержать проект")
async def show_donate_menu(message: Message, db: Database, app_config: AppConfig):
    """Показать меню донатов"""
    now = datetime.utcnow()
    total = await db.get_monthly_stars_total(now.year, now.month)
    
    text = (
        "💰 <b>Поддержать проект</b>\n\n"
        f"{_monthly_progress_text(total, app_config.stars_monthly_goal)}\n\n"
        "Выберите сумму доната:"
    )
    await message.answer(
        text,
        reply_markup=get_donate_keyboard(DONATION_AMOUNTS),
        parse_mode="HTML"
    )


@router.callback_query(F.data.startswith("donate_stars:"))
async def start_stars_donation(callback: CallbackQuery, bot: Bot):
    """Создать инвойс на Telegram Stars"""
    amount = int(callback.data.split(":")[1])
    if amount not in DONATION_AMOUNTS:
        await callback.answer("❌ Неверная сумма", show_alert=True)
        return
    
    payload = f"stars:{callback.from_user.id}:{amount}:{int(datetime.utcnow().timestamp())}"
    prices = [LabeledPrice(label=f"{amount} ⭐", amount=amount)]
    
    await bot.send_invoice(
        chat_id=callback.from_user.id,
        title="Поддержка проекта",
        description=f"Донат на развитие проекта ({amount} ⭐)",
        payload=payload,
        provider_token="",
        currency="XTR",
        prices=prices
    )
    
    await callback.answer()


@router.pre_checkout_query()
async def process_pre_checkout_query(pre_checkout_query: PreCheckoutQuery):
    """Подтверждение оплаты"""
    if not pre_checkout_query.invoice_payload.startswith("stars:"):
        await pre_checkout_query.answer(ok=False, error_message="Неверный платеж")
        return
    
    await pre_checkout_query.answer(ok=True)


@router.message(F.successful_payment)
async def process_successful_payment(message: Message, db: Database, app_config: AppConfig):
    """Обработка успешной оплаты Stars"""
    payment = message.successful_payment
    
    if payment.currency != "XTR":
        await message.answer("⚠️ Получена оплата в неизвестной валюте.")
        return
    
    existing = await db.get_star_donation_by_charge_id(payment.telegram_payment_charge_id)
    if existing:
        return
    
    await db.create_star_donation(
        telegram_id=message.from_user.id,
        amount=payment.total_amount,
        currency=payment.currency,
        invoice_payload=payment.invoice_payload,
        telegram_payment_charge_id=payment.telegram_payment_charge_id,
        provider_payment_charge_id=payment.provider_payment_charge_id
    )

    if payment.total_amount >= 500:
        await db.add_autoposts(message.from_user.id, 1)
    elif payment.total_amount >= 50:
        await db.add_promo_posts(message.from_user.id, 1)
    
    now = datetime.utcnow()
    total = await db.get_monthly_stars_total(now.year, now.month)
    
    await message.answer(
        "🙏 <b>Спасибо за поддержку!</b>\n"
        f"Ваш донат: {payment.total_amount} ⭐\n"
        f"{_monthly_progress_text(total, app_config.stars_monthly_goal)}",
        reply_markup=get_main_menu(),
        parse_mode="HTML"
    )
