"""
VPN Subscription handlers
Handles VPN subscription purchase and management
"""
import structlog
import random
import string
from aiogram import Router, F, Bot
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, LabeledPrice, PreCheckoutQuery, CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram import html
from aiogram.fsm.context import FSMContext
# from aiogram.fsm.state import State, StatesGroup

from fluent.runtime import FluentLocalization
from config_reader import get_config, VpnPanelConfig, BotConfig
from vpn_api import VpnApiClient

# Declare router
router = Router()
router.message.filter(F.chat.type == "private")

# Declare logger
logger = structlog.get_logger()

# Initialize VPN API client
vpn_config = get_config(model=VpnPanelConfig, root_key="vpn_panel")
vpn_client = VpnApiClient(vpn_config)

# Get bot config for support contact
bot_config = get_config(model=BotConfig, root_key="bot")


# FSM States - в данный момент не используются
# class SubscriptionStates(StatesGroup):
#     waiting_for_amount = State()


# Define subscription plans (in Stars)
# Traffic calculation: 250 GB per month
SUBSCRIPTION_PLANS = {
    "trial_free": {"days": 1, "price": 0, "name": "Пробный период (1 день)", "traffic_gb": 10, "is_free": True},
    "1month": {"days": 30, "price": 250, "name": "1 месяц", "traffic_gb": 250},
    "3months": {"days": 90, "price": 500, "name": "3 месяца", "traffic_gb": 750},  # 250 * 3
    "6months": {"days": 180, "price": 1000, "name": "6 месяцев", "traffic_gb": 1500},  # 250 * 6
    "1year": {"days": 365, "price": 1500, "name": "1 год", "traffic_gb": 3000},  # 250 * 12
}


@router.message(Command("start"))
async def cmd_start(message: Message, l10n: FluentLocalization):
    """Start command - shows main menu"""
    
    builder = InlineKeyboardBuilder()
    
    # Main menu buttons
    builder.button(
        text=f"💳 Купить подписку",
        callback_data="show_plans"
    )
    builder.button(
        text=f"👤 Мой профиль",
        callback_data="show_profile"
    )
    builder.button(
        text=f"📊 Мои подписки",
        callback_data="show_subscriptions"
    )
    builder.button(
        text=f"❓ Помощь",
        callback_data="show_help"
    )
    builder.adjust(2, 2)  # 2 buttons per row
    
    await message.answer(
        "🔐 <b>Добро пожаловать в VPN Панель!</b>\n\n"
        "Выберите действие из меню:",
        reply_markup=builder.as_markup()
    )


@router.callback_query(F.data == "show_plans")
async def show_plans(callback: CallbackQuery, l10n: FluentLocalization):
    """Show subscription plans"""
    
    builder = InlineKeyboardBuilder()
    
    # Add buttons for predefined plans
    builder.button(
        text=f"🎁 Бесплатный пробный период (1 день)",
        callback_data="plan_trial_free"
    )
    builder.button(
        text=f"⭐ 1 месяц - 250⭐",
        callback_data="plan_1month"
    )
    builder.button(
        text=f"⭐ 3 месяца - 500⭐",
        callback_data="plan_3months"
    )
    builder.button(
        text=f"⭐ 6 месяцев - 1000⭐",
        callback_data="plan_6months"
    )
    builder.button(
        text=f"⭐ 1 год - 1500⭐",
        callback_data="plan_1year"
    )
    builder.button(
        text=f"🔙 Назад в меню",
        callback_data="back_to_menu"
    )
    builder.adjust(1)  # One button per row
    
    await callback.message.edit_text(
        "🔐 <b>Тарифные планы VPN</b>\n\n"
        "Выберите тарифный план:\n\n"
        "🎁 <b>Бесплатный пробный период</b> - 1 день\n"
        "⭐ <b>1 месяц</b> - 250⭐\n"
        "⭐ <b>3 месяца</b> - 500⭐\n"
        "⭐ <b>6 месяцев</b> - 1000⭐\n"
        "⭐ <b>1 год</b> - 1500⭐",
        reply_markup=builder.as_markup()
    )
    await callback.answer()


@router.callback_query(F.data == "show_profile")
async def show_profile(callback: CallbackQuery, l10n: FluentLocalization):
    """Show user profile"""
    
    user = callback.from_user
    builder = InlineKeyboardBuilder()
    builder.button(text="🔙 Назад в меню", callback_data="back_to_menu")
    
    await callback.message.edit_text(
        f"👤 <b>Ваш профиль</b>\n\n"
        f"🆔 ID: <code>{user.id}</code>\n"
        f"👤 Имя: {user.first_name or 'Не указано'}\n"
        f"📧 Username: @{user.username or 'не указан'}\n\n"
        f"<i>Для просмотра подписок используйте «Мои подписки»</i>",
        reply_markup=builder.as_markup()
    )
    await callback.answer()


@router.callback_query(F.data == "show_subscriptions")
async def show_subscriptions(callback: CallbackQuery, l10n: FluentLocalization):
    """Show user subscriptions"""
    
    builder = InlineKeyboardBuilder()
    builder.button(text="💳 Купить подписку", callback_data="show_plans")
    builder.button(text="🔙 Назад в меню", callback_data="back_to_menu")
    builder.adjust(1)
    
    try:
        # Try to get user details from VPN panel
        username = generate_username_from_telegram(callback.from_user)
        user_details = await vpn_client.get_user_details(username)
        
        if user_details:
            # User exists - show details
            expiration_days = user_details.get("expiration_days", 0)
            max_download_bytes = user_details.get("max_download_bytes", 0)
            max_download_gb = max_download_bytes / (1024 ** 3)  # Convert bytes to GB
            status = user_details.get("status", "Unknown")
            blocked = user_details.get("blocked", False)
            
            # Get VPN configuration links
            try:
                config = await vpn_client.get_user_uri(username)
                ipv4 = config.get("ipv4", "")
                normal_sub = config.get("normal_sub", "")
            except Exception as e:
                await logger.aerror("Failed to get VPN links", error=str(e))
                ipv4 = "Ошибка получения"
                normal_sub = "Ошибка получения"
            
            await callback.message.edit_text(
                f"📊 <b>Ваша подписка</b>\n\n"
                f"👤 Username: <code>{username}</code>\n"
                f"📅 Осталось дней: {expiration_days}\n"
                f"📊 Трафик: {max_download_gb:.0f} GB\n"
                f"🟢 Статус: {status}\n"
                f"{'🚫 Заблокирован: Да' if blocked else '✅ Заблокирован: Нет'}\n\n"
                f"<b>Подключение через ссылки:</b>\n\n"
                f"📱 <b>IPv4 (нажмите для копирования):</b>\n<code>{ipv4}</code>\n\n"
                f"📱 <b>Подписка (нажмите для копирования):</b>\n<code>{normal_sub}</code>\n\n"
                f"📖 <b>Инструкция по подключению:</b>\n"
                f"1️⃣ Скачайте приложение Hiddify\n"
                f"2️⃣ Нажмите на ссылку выше для копирования\n"
                f"3️⃣ Вставьте ссылку в приложение\n"
                f"4️⃣ Запустите подключение",
                reply_markup=builder.as_markup()
            )
        else:
            # User doesn't exist
            await callback.message.edit_text(
                f"📊 <b>Ваши подписки</b>\n\n"
                f"В данный момент у вас нет активных подписок.\n\n"
                f"💡 <i>Купите подписку, чтобы начать пользоваться VPN</i>",
                reply_markup=builder.as_markup()
            )
    
    except Exception as e:
        await logger.aerror("Failed to get user subscription", error=str(e))
        await callback.message.edit_text(
            f"📊 <b>Ваши подписки</b>\n\n"
            f"Ошибка получения данных. Попробуйте позже.\n\n"
            f"💡 <i>Купите подписку, чтобы начать пользоваться VPN</i>",
            reply_markup=builder.as_markup()
        )
    
    await callback.answer()


@router.callback_query(F.data == "show_help")
async def show_help(callback: CallbackQuery, l10n: FluentLocalization):
    """Show help"""
    
    builder = InlineKeyboardBuilder()
    builder.button(text="🔙 Назад в меню", callback_data="back_to_menu")
    
    support_contact = bot_config.support_contact
    
    await callback.message.edit_text(
        f"❓ <b>Помощь</b>\n\n"
        f"<b>Как купить подписку?</b>\n"
        f"1. Нажмите «Купить подписку»\n"
        f"2. Выберите тариф\n"
        f"3. Оплатите звездами\n"
        f"4. Получите конфигурацию\n\n"
        f"<b>📖 Как подключиться к VPN?</b>\n"
        f"1️⃣ Скачайте приложение <b>Hiddify</b> на вашу платформу\n"
        f"2️⃣ Скопируйте ссылку (IPv4 или Подписка)\n"
        f"3️⃣ Вставьте ссылку в приложение Hiddify\n"
        f"4️⃣ Запустите подключение\n\n"
        f"<b>💬 Связаться с поддержкой:</b>\n"
        f"Напишите: {support_contact}",
        reply_markup=builder.as_markup()
    )
    await callback.answer()


@router.callback_query(F.data == "back_to_menu")
async def back_to_menu(callback: CallbackQuery, l10n: FluentLocalization):
    """Return to main menu"""
    
    builder = InlineKeyboardBuilder()
    builder.button(text="💳 Купить подписку", callback_data="show_plans")
    builder.button(text="👤 Мой профиль", callback_data="show_profile")
    builder.button(text="📊 Мои подписки", callback_data="show_subscriptions")
    builder.button(text="❓ Помощь", callback_data="show_help")
    builder.adjust(2, 2)
    
    await callback.message.edit_text(
        "🔐 <b>Добро пожаловать в VPN Панель!</b>\n\n"
        "Выберите действие из меню:",
        reply_markup=builder.as_markup()
    )
    await callback.answer()


@router.callback_query(F.data.startswith("plan_"))
async def on_plan_selected(callback: CallbackQuery, l10n: FluentLocalization):
    """Handle plan selection"""
    plan_key = callback.data.replace("plan_", "")
    
    plan = SUBSCRIPTION_PLANS.get(plan_key)
    if not plan:
        await callback.answer("Ошибка: неизвестный план", show_alert=True)
        return
    
    # If free trial, create account immediately
    if plan.get("is_free", False):
        # Check if user already exists (already took trial)
        username = generate_username_from_telegram(callback.from_user)
        existing_user = await vpn_client.get_user_details(username)
        
        if existing_user:
            # User already exists - no trial, only purchase
            await callback.answer("❌ Вы уже использовали пробный период!", show_alert=True)
            
            builder = InlineKeyboardBuilder()
            builder.button(text="💳 Купить подписку", callback_data="show_plans")
            builder.button(text="🔙 Назад в меню", callback_data="back_to_menu")
            builder.adjust(1)
            
            await callback.message.edit_text(
                f"❌ <b>Пробный период уже использован</b>\n\n"
                f"Вы уже воспользовались бесплатным пробным периодом.\n\n"
                f"💡 <b>Купите подписку для продолжения использования VPN</b>",
                reply_markup=builder.as_markup()
            )
            return
        
        await callback.answer()
        await callback.message.edit_text("⏳ Создаю бесплатный пробный аккаунт...")
        
        try:
            # Generate username from Telegram username or ID
            username = generate_username_from_telegram(callback.from_user)
            password = generate_password()
            
            await logger.ainfo("Creating free trial account", username=username, days=plan["days"])
            
            # Create VPN user
            await vpn_client.create_user(
                username=username,
                password=password,
                expiration_days=plan["days"],
                traffic_limit=plan["traffic_gb"],
                unlimited=False
            )
            
            await logger.ainfo("VPN user created, getting URI", username=username)
            
            # Get VPN configuration
            config = await vpn_client.get_user_uri(username)
            
            ipv4 = config.get("ipv4", "")
            normal_sub = config.get("normal_sub", "")
            
            await logger.ainfo("Got VPN config successfully", username=username)
            
            # Build keyboard with back button
            back_builder = InlineKeyboardBuilder()
            back_builder.button(text="🔙 Назад в меню", callback_data="back_to_menu")
            
            # Send success message with back button  
            # Note: In Telegram, IPv4 link (hy2://) is automatically clickable without tags
            await callback.message.edit_text(
                f"✅ <b>Бесплатный пробный аккаунт создан!</b>\n\n"
                f"🔐 <b>Ваш VPN аккаунт:</b>\n"
                f"📅 Дни: {plan['days']}\n"
                f"📊 Трафик: {plan['traffic_gb']}GB\n\n"
                f"📖 <b>Инструкция по подключению:</b>\n"
                f"1️⃣ Скачайте приложение Hiddify на вашу платформу\n"
                f"2️⃣ Нажмите на ссылку ниже для копирования\n"
                f"3️⃣ Вставьте ссылку в приложение Hiddify\n\n"
                f"<b>Подключение через ссылки:</b>\n\n"
                f"📱 <b>IPv4 (нажмите для копирования):</b>\n<code>{ipv4}</code>\n\n"
                f"📱 <b>Подписка (нажмите для копирования):</b>\n<code>{normal_sub}</code>",
                reply_markup=back_builder.as_markup(),
                parse_mode="HTML"
            )
            
            await logger.ainfo(
                "Free trial account created successfully",
                user_id=callback.from_user.id,
                username=username
            )
            
        except Exception as e:
            await logger.aerror("Failed to create free trial account", error=str(e), exc_info=True)
            await callback.message.edit_text(
                f"❌ <b>Ошибка создания аккаунта</b>\n\n"
                f"Ошибка: {str(e)}\n\n"
                f"Пожалуйста, попробуйте позже или обратитесь к администратору."
            )
    else:
        # Paid plan - show invoice
        await callback.answer()
        await create_invoice(callback.message, plan["price"], plan["days"], plan["traffic_gb"], l10n)


# Функция ввода своей суммы удалена - теперь используются только готовые тарифы


async def create_invoice(message: Message, price: int, days: int, traffic_gb: int, l10n: FluentLocalization):
    """Create payment invoice"""
    kb = InlineKeyboardBuilder()
    kb.button(
        text=f"Оплатить {price}⭐",
        pay=True
    )
    kb.button(
        text="❌ Отменить",
        callback_data="cancel_subscription"
    )
    kb.adjust(1)
    
    prices = [LabeledPrice(label="VPN Subscription", amount=price)]
    
    # Store subscription details in payload
    payload = f"vpn_subscription:{days}:{traffic_gb}:{price}"
    
    await message.answer_invoice(
        title="🔐 VPN Подписка",
        description=f"Подписка на {days} дн. ({traffic_gb}GB трафика)",
        payload=payload,
        prices=prices,
        provider_token="",
        currency="XTR",
        reply_markup=kb.as_markup()
    )


@router.callback_query(F.data == "cancel_subscription")
async def on_subscription_cancel(callback: CallbackQuery, l10n: FluentLocalization):
    """Cancel subscription"""
    await callback.answer("Отменено")
    await callback.message.delete()


@router.pre_checkout_query()
async def pre_checkout_query(query: PreCheckoutQuery, l10n: FluentLocalization):
    """Pre-checkout handler - always approve"""
    await query.answer(ok=True)


@router.message(F.successful_payment)
async def on_successful_payment(message: Message, l10n: FluentLocalization):
    """Handle successful payment and create VPN account"""
    await logger.ainfo("Payment successful", user_id=message.from_user.id)
    
    # Parse payment payload
    payload = message.successful_payment.invoice_payload
    t_id = message.successful_payment.telegram_payment_charge_id
    
    if not payload.startswith("vpn_subscription:"):
        await message.answer("❌ Ошибка: неизвестный тип платежа")
        return
    
    # Extract subscription details
    parts = payload.split(":")
    if len(parts) != 4:
        await message.answer("❌ Ошибка: неверный формат платежа")
        return
    
    days = int(parts[1])
    traffic_gb = int(parts[2])
    price = int(parts[3])
    
    try:
        # Generate username from Telegram username or ID
        username = generate_username_from_telegram(message.from_user)
        password = generate_password()
        
        # Check if user already exists
        existing_user = await vpn_client.get_user_details(username)
        
        if existing_user:
            # User exists - edit it
            await logger.ainfo("User exists, editing", username=username)
            
            await vpn_client.edit_user(
                username=username,
                new_expiration_days=days,
                new_traffic_limit=traffic_gb,
                renew_password=False,
                blocked=False,
                unlimited_ip=(traffic_gb == 0)
            )
            
            await logger.ainfo("User edited successfully", username=username)
        else:
            # User doesn't exist - create new
            await logger.ainfo("User doesn't exist, creating", username=username)
            
            await vpn_client.create_user(
                username=username,
                password=password,
                expiration_days=days,
                traffic_limit=traffic_gb,
                unlimited=(traffic_gb == 0)
            )
            
            await logger.ainfo("User created successfully", username=username)
        
        # Get VPN configuration
        config = await vpn_client.get_user_uri(username)
        
        ipv4 = config.get("ipv4", "")
        normal_sub = config.get("normal_sub", "")
        
        # Get current password from user details (needed if user was edited)
        current_user = await vpn_client.get_user_details(username)
        current_password = current_user.get("password", password) if current_user else password
        
        # Build keyboard with back button
        back_builder = InlineKeyboardBuilder()
        back_builder.button(text="🔙 Назад в меню", callback_data="back_to_menu")
        
        # Send success message with VPN config
        await message.answer(
            f"✅ <b>Оплата успешна!</b>\n\n"
            f"🔐 <b>Ваш VPN аккаунт:</b>\n"
            f"📅 Дни: {days}\n"
            f"📊 Трафик: {traffic_gb}GB\n"
            f"💰 Оплачено: {price}⭐\n"
            f"🆔 ID транзакции: <code>{t_id}</code>\n\n"
            f"📖 <b>Инструкция по подключению:</b>\n"
            f"1️⃣ Скачайте приложение Hiddify на вашу платформу\n"
            f"2️⃣ Нажмите на ссылку ниже для копирования\n"
            f"3️⃣ Вставьте ссылку в приложение Hiddify\n\n"
            f"<b>Подключение через ссылки:</b>\n\n"
            f"📱 <b>IPv4 (нажмите для копирования):</b>\n<code>{ipv4}</code>\n\n"
            f"📱 <b>Подписка (нажмите для копирования):</b>\n<code>{normal_sub}</code>",
            reply_markup=back_builder.as_markup(),
            message_effect_id="5159385139981059251",  # Heart effect
            parse_mode="HTML"
        )
        
        await logger.ainfo(
            "VPN account processed successfully",
            user_id=message.from_user.id,
            username=username,
            days=days,
            existed=(existing_user is not None)
        )
        
    except Exception as e:
        await logger.aerror("Failed to create VPN account", error=str(e))
        await message.answer(
            f"❌ <b>Ошибка создания VPN аккаунта</b>\n\n"
            f"Платеж получен (ID: {t_id}), но возникла ошибка при создании аккаунта.\n"
            f"Пожалуйста, обратитесь к администратору."
        )


def generate_username_from_telegram(user) -> str:
    """Generate unique username from Telegram user"""
    # Try to use Telegram username first
    if user.username:
        # Telegram usernames are unique, use directly
        telegram_username = user.username.lower().replace('-', '_')
        # Ensure it's valid (only letters, numbers, underscore)
        telegram_username = ''.join(c for c in telegram_username if c.isalnum() or c == '_')
        return telegram_username[:20]  # Limit length
    
    # If no username, use user ID - always the same for same user
    # Use last 10 digits of user ID to keep it unique
    return f"user{user.id % 10000000000}"


def generate_password(length: int = 12) -> str:
    """Generate random password"""
    characters = string.ascii_letters + string.digits
    return ''.join(random.choices(characters, k=length))

