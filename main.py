# Стандартные библиотеки Python
import logging
import os
from datetime import datetime, time, timedelta
import pytz

from telegram import CallbackQuery
from answers import handle_direct_mention

# Telegram Bot API
from telegram import (Update, InlineKeyboardButton, InlineKeyboardMarkup,
                      ReplyKeyboardMarkup, ReplyKeyboardRemove,
                      ChatMemberUpdated, Chat, User)
from telegram.constants import ParseMode, ChatMemberStatus
from telegram.error import TelegramError
from telegram.ext import (Application, ApplicationBuilder, CommandHandler,
                          ContextTypes, MessageHandler, filters,
                          ConversationHandler, CallbackQueryHandler,
                          ChatMemberHandler)

from config import supabase, execute_supabase_query, ADMIN_ID

from supabase import create_client

# ===== НАСТРОЙКА ЛОГГИРОВАНИЯ =====
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')

# Создаем отдельный обработчик для файла
file_handler = logging.FileHandler('bot.log', encoding='utf-8')
file_handler.setFormatter(
    logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))

# Применяем обработчики к корневому логгеру
logger = logging.getLogger()
logger.addHandler(file_handler)
logger.addHandler(logging.StreamHandler())  # Для вывода в консоль

# ===== КОНФИГУРАЦИЯ =====
BOT_TOKEN = os.environ['BOT_TOKEN']
SUPABASE_URL = os.environ['SUPABASE_URL']
SUPABASE_KEY = os.environ['SUPABASE_KEY']

# Константы
CHAT_ID = -1003774593382
ADMIN_USERNAME = "@coffeefin"
SECRET_WORD = "Вино"
GROUP_LINK = "https://t.me/+ro0sS1NDi5o3OGUy"
TIKTOK_URL = "https://www.tiktok.com/@seren_tea_party0?_r=1&_t=ZS-93kFP4WkCT2"
RULES_TEXT = "📜 Краткая версия правил: telegra.ph/Pravila-07-06-183 — там всё по делу, без воды.\nКонституция флуда: telegra.ph/Rules-11-20-102 — полная версия, если тебе есть дело до бюрократии. Администрация опирается на неё в спорных моментах.\nА ещё — найди кодовое слово в краткой версии. Оно понадобится... очень скоро."
REGIME_TEXT = "⏰ **Режим приема заявок:**\n◈ ПН-СБ — 09:00-21:00 (МСК)\n◈ ВС — 10:00-21:00 (МСК)\n\nСистема автоматически отклоняет заявки вне этого окна. Даже не пытайся обойти — я слежу."
HELP_TEXT = """
🆘 <b>Помощь:</b>
▪️ Проблемы с ботом → @HelpSuupp_bot
▪️ Недоразумения → @HelpSuupp_bot
▪️ Вопросы без ответов → @HelpSuupp_bot
▪️ Жалобы → кнопка неактивна

ℹ️ <b>Основные команды:</b>
/start — Главное меню
/help — Эта справка
/cancel_booking — Отменить бронь роли
"""

# Эмодзи для статусов
STATUS_EMOJI = {"Свободен": "🟢", "Бронь": "🟡", "Занята": "🔴", "Ожидание": "⏳"}

# Список ID для уведомлений о бронях
NOTIFICATION_RECIPIENTS = [ADMIN_ID, 6199726382, 1312153946]

# ===== СОСТОЯНИЯ ДЛЯ ConversationHandler =====
(SELECTING_CATEGORY, SELECTING_CHARACTER, ENTERING_SECRET_WORD, ADMIN_PANEL,
 SWAP_ROLES_FIRST, SWAP_ROLES_SECOND, FORCE_CHANGE_ROLE_SELECT,
 FORCE_CHANGE_ROLE_STATUS, CONFIRM_UNBOOK, ADD_ROLE_NAME, ADD_ROLE_CATEGORY,
 ADD_ROLE_CONFIRM, DELETE_ROLE_SELECT, CONFIRM_DELETE_ROLE,
 CHANGE_STATUS_SELECT_USER, CHANGE_STATUS_SELECT_ROLE, CHANGE_STATUS_CONFIRM,
 FREE_ROLE_SELECT, RESTS_MENU, ADD_REST_SELECT_ROLE, ADD_REST_DATE,
 CONFIRM_DELETE_REST, WAITING_FOR_ENTRY_CONFIRM) = range(23)

# Инициализация Supabase
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)


# ===== УТИЛИТЫ =====
def execute_supabase_query(query):
    """Безопасное выполнение запросов к Supabase"""
    try:
        response = query.execute()
        return response.data if hasattr(response, 'data') else None
    except Exception as e:
        logger.error(f"Supabase error: {e}")
        return None


async def remove_user_from_chat(context: ContextTypes.DEFAULT_TYPE,
                                user_id: int):
    """Удалить пользователя из чата"""
    try:
        await context.bot.ban_chat_member(
            chat_id=CHAT_ID,
            user_id=user_id,
            until_date=datetime.now() +
            timedelta(seconds=30)  # Бан на 30 секунд
        )
        # Разбаниваем через 30 секунд (пользователь сможет вернуться через бота)
        await context.bot.unban_chat_member(chat_id=CHAT_ID,
                                            user_id=user_id,
                                            only_if_banned=True)
        logger.info(f"Пользователь {user_id} удалён из чата (неверная роль)")
        return True
    except Exception as e:
        logger.error(f"Ошибка при удалении пользователя {user_id}: {e}")
        return False


# ===== КЛАВИАТУРЫ =====
def main_menu():
    return ReplyKeyboardMarkup(
        [["⋄┋ⲬⲞⳠⲨ ⲂⲤⲦⲨⲠⳘⲦЬ┋⋄"], ["⋄┋ⲡⲣⲁⲃυⲗⲁ┋⋄", "⋄┋ⲣⲟⲗυ┋⋄"],
         ["⋄┋ⲣⲉⲯυⲙ ⲡⲣυⲉⲙⲁ ⳅⲁяⲃⲟⲕ┋⋄"], ["⋄┋ⲡⲟⲙⲟⳃь┋⋄", "⋄┋ⲏⲁⲱ ⲦⲓⲕⲦⲟⲕ┋⋄"]],
        resize_keyboard=True)


def categories_keyboard():
    return ReplyKeyboardMarkup(
        [["Звездный экспресс", "Космическая станция 'Герта'"],
         ["Ярило VI", "Альянс Сяньчжоу"],
         ["Охотники за Стелларонами", "Общество гениев"],
         ["Пенакония", "Корпорация межзвездного мира"],
         ["Амфореус", "Двумерния"], ["Другие", "Эоны"], ["Роли нет в списке"],
         ["🔙 Назад в меню"]],
        resize_keyboard=True)


def characters_keyboard(category: str):
    try:
        roles = execute_supabase_query(
            supabase.table("starrail_roles").select("*").eq(
                "category", category))
        keyboard = []
        for i in range(0, len(roles), 2):
            row = [roles[i]["name"]]
            if i + 1 < len(roles):
                row.append(roles[i + 1]["name"])
            keyboard.append(row)
        keyboard.append(["🔙 К категориям"])
        return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    except Exception as e:
        logger.error(f"Ошибка получения ролей: {e}")
        return categories_keyboard()


def admin_inline_keyboard():
    return InlineKeyboardMarkup(
        [[
            InlineKeyboardButton("🔀 Поменять ролями",
                                 callback_data="admin_swap"),
            InlineKeyboardButton("🔄 Изменить статус",
                                 callback_data="admin_change_status")
        ],
         [
             InlineKeyboardButton("➕ Добавить роль",
                                  callback_data="admin_add_role"),
             InlineKeyboardButton("🗑 Удалить роль",
                                  callback_data="admin_delete_role")
         ],
         [
             InlineKeyboardButton("📋 Текущие роли",
                                  callback_data="admin_current"),
             InlineKeyboardButton("🔗 ресты", callback_data="admin_rests")
         ]])


def status_inline_keyboard():
    return InlineKeyboardMarkup(
        [[
            InlineKeyboardButton("🟢 Свободен", callback_data="status_free"),
            InlineKeyboardButton("🟡 Бронь", callback_data="status_reserved")
        ],
         [
             InlineKeyboardButton("🔴 Занята", callback_data="status_taken"),
             InlineKeyboardButton("❌ Отмена", callback_data="admin_cancel")
         ]])


# ===== ОСНОВНЫЕ КОМАНДЫ =====
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type == "private":
        user = update.effective_user
        await update.message.reply_text(
            f"Добро пожаловать, {user.mention_html()}.\n\n"
            "Я - Клиф. Если коротко: я тот, кто решает, кто проходит в чат, а кто остаётся за дверью. "
            "Моя работа - провести тебя через все формальности, чтобы ты мог(ла) присоединиться к нам, как положено.\n\n"
            "📜 Сначала изучи:\n"
            "1. Правила (отец терпеть не может нарушителей)\n"
            "2. Список ролей\n"
            "3. График приёма (мы тоже любим поспать)\n\n"
            "Когда изучишь материалы — жми «Хочу вступить» и следуй инструкциям.",
            parse_mode=ParseMode.HTML,
            reply_markup=main_menu())
    return ConversationHandler.END


async def show_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(HELP_TEXT, parse_mode=ParseMode.HTML)


async def show_tiktok(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = InlineKeyboardMarkup(
        [[InlineKeyboardButton("📱 Тыкни сюда", url=TIKTOK_URL)]])
    await update.message.reply_text(
        "Тыкнешь на кнопку — перейдешь в наш тт. Не благодари.",
        reply_markup=keyboard)


async def show_rules(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(RULES_TEXT, parse_mode=ParseMode.MARKDOWN)


async def show_regime(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(REGIME_TEXT, parse_mode=ParseMode.MARKDOWN)


async def show_roles(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        roles = execute_supabase_query(
            supabase.table("starrail_roles").select("*"))

        text = "📋 *Текущий статус ролей:*\n\n"
        text += f"{STATUS_EMOJI['Свободен']} *Свободен* — бери, пока не заняли\n"
        text += f"{STATUS_EMOJI['Бронь']} *Бронь* — кто-то уже нервно кусает ногти\n"
        text += f"{STATUS_EMOJI['Занята']} *Занята* — даже не пытайся\n"
        text += f"{STATUS_EMOJI['Ожидание']} *Ожидание* — ждёт открытия приёма заявок\n\n"

        categories_order = [
            "Звездный экспресс", "Космическая станция 'Герта'", "Ярило VI",
            "Альянс Сяньчжоу", "Охотники за Стелларонами", "Общество гениев",
            "Пенакония", "Корпорация межзвездного мира", "Амфореус",
            "Двумерния", "Другие", "Эоны"
        ]

        for category in categories_order:
            category_roles = sorted(
                [r for r in roles if r["category"] == category],
                key=lambda x: x["name"])
            if category_roles:
                text += f"\n*=== {category} ===*\n"
                for role in category_roles:
                    emoji = STATUS_EMOJI.get(role["status"], "⚪")
                    text += f"{emoji} {role['name']}\n"

        if len(text) > 3000:
            part1 = text[:3000].rsplit('\n', 1)[0]
            part2 = text[len(part1):]
            await update.message.reply_text(part1,
                                            parse_mode=ParseMode.MARKDOWN)
            await update.message.reply_text(part2,
                                            parse_mode=ParseMode.MARKDOWN)
        else:
            await update.message.reply_text(text,
                                            parse_mode=ParseMode.MARKDOWN)
    except Exception as e:
        logger.error(f"Ошибка показа ролей: {e}")
        await update.message.reply_text(
            "⚠️ Отец будет недоволен... Ошибка при получении списка ролей.")


async def handle_role_not_in_list(update: Update,
                                  context: ContextTypes.DEFAULT_TYPE):
    """Обработка нажатия на кнопку 'Роли нет в списке' - просто отправляем сообщение"""
    user = update.effective_user

    message_text = (
        f"🔍 *Роли нет в списке, {user.first_name}?*\n\n"
        "Хм. Значит, либо ты её не нашёл, либо её действительно у нас нет.\n"
        "Я бы мог напрячься и добавить её сам, но... я предпочитаю контролировать процессы на расстоянии.\n\n"
        "📨 **Что делать:**\n"
        "1. Напиши в <b>@HelpSuupp_bot</b>\n"
        "2. Укажи, какую роль хочешь видеть\n"
        "3. Жди. Мы уведомим тебя, когда отец (ну или я) добавим её в списки\n\n"
        "P.S. Да, я знаю, что это бюрократия. Но без неё тут бардак.")

    await update.message.reply_text(message_text,
                                    parse_mode=ParseMode.HTML,
                                    reply_markup=categories_keyboard())


async def cancel_booking(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    try:
        role = execute_supabase_query(
            supabase.table("starrail_roles").select("*").eq(
                "user_id", user_id).eq("status", "Бронь"))

        if not role:
            role = execute_supabase_query(
                supabase.table("starrail_roles").select("*").eq(
                    "user_id", user_id).eq("status", "Ожидание"))

        if role:
            role = role[0]
            execute_supabase_query(
                supabase.table("starrail_roles").update({
                    "status": "Свободен",
                    "user_id": None,
                    "reserved_until": None,
                    "waiting_since": None
                }).eq("id", role["id"]))
            await update.message.reply_text(
                f"✅ Бронь роли *{role['name']}* снята. Как жаль...",
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=main_menu())
        else:
            await update.message.reply_text(
                "⚠️ У тебя нет активных броней. Или... ты уже передумал?",
                reply_markup=main_menu())
    except Exception as e:
        logger.error(f"Ошибка отмены брони: {e}")
        await update.message.reply_text(
            "⚠️ Отец хмурится... Ошибка при отмене брони.",
            reply_markup=main_menu())


# ===== ОБРАБОТКА РОЛЕЙ =====
async def start_role_selection(update: Update,
                               context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    # Проверяем, есть ли у пользователя активная роль
    active_role = execute_supabase_query(
        supabase.table("starrail_roles").select("*").or_(
            "status.eq.Бронь,status.eq.Занята,status.eq.Ожидание").eq(
                "user_id", user_id))

    if active_role:
        role = active_role[0]
        await update.message.reply_text(
            f"⛔ У вас уже есть активная роль: *{role['name']}* (статус: {role['status']}).\n"
            "Вы не можете забронировать новую роль, пока текущая активна.",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=main_menu())
        return ConversationHandler.END

    # Проверка количества участников
    try:
        chat_member_count = await context.bot.get_chat_member_count(CHAT_ID)
        participants_count = chat_member_count - 5
        if chat_member_count >= 45:
            await update.message.reply_text(
                "⛔ *Набор закрыт.*\n\n"
                f"Сейчас в чате {participants_count}/40 участников.\n"
                "Возвращайся, когда место освободится...",
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=main_menu())
            return ConversationHandler.END
    except Exception as e:
        logger.error(f"Ошибка проверки количества участников: {str(e)}")

    # Если проверки прошли успешно, показываем категории
    await update.message.reply_text(
        "Хочешь вступить? Смелый выбор.\nВыбери категорию:",
        reply_markup=categories_keyboard())
    return SELECTING_CATEGORY


async def select_category(update: Update, context: ContextTypes.DEFAULT_TYPE):
    category = update.message.text
    if category == "🔙 Назад в меню":
        await update.message.reply_text("Главное меню:",
                                        reply_markup=main_menu())
        return ConversationHandler.END

    context.user_data['category'] = category
    await update.message.reply_text(
        f"Категория: *{category}*.\nТеперь выбери роль:",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=characters_keyboard(category))
    return SELECTING_CHARACTER


async def select_character(update: Update, context: ContextTypes.DEFAULT_TYPE):
    character = update.message.text
    if character == "🔙 К категориям":
        await update.message.reply_text("Выбери категорию:",
                                        reply_markup=categories_keyboard())
        return SELECTING_CATEGORY

    try:
        role = execute_supabase_query(
            supabase.table("starrail_roles").select("*").eq(
                "name", character).eq("category",
                                      context.user_data['category']))

        if not role:
            await update.message.reply_text(
                "❌ Персонаж не найден. Попробуй ещё раз.",
                reply_markup=characters_keyboard(
                    context.user_data['category']))
            return SELECTING_CHARACTER

        role = role[0]
        context.user_data['role'] = role

        if role['status'] != "Свободен":
            status_msg = {
                "Бронь": "уже кто-то кусает ногти в ожидании",
                "Занята": "кто-то уже занял",
                "Ожидание": "ожидает открытия приёма заявок"
            }.get(role['status'], "недоступна")

            await update.message.reply_text(
                f"❌ Роль *{character}* {status_msg}. Интересно, надолго ли? Выбирай другую.",
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=characters_keyboard(
                    context.user_data['category']))
            return SELECTING_CHARACTER

        await update.message.reply_text(
            f"Роль: *{character}*.\n\n"
            "Введи кодовое слово. Да, оно есть в правилах. Нет, я не скажу какое.",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=ReplyKeyboardRemove())
        return ENTERING_SECRET_WORD

    except Exception as e:
        logger.error(f"Ошибка выбора персонажа: {e}")
        await update.message.reply_text(
            "⚠️ Отец будет недоволен... Ошибка. Попробуй позже.",
            reply_markup=main_menu())
        return ConversationHandler.END


async def check_secret_word(update: Update,
                            context: ContextTypes.DEFAULT_TYPE):
    user_input = update.message.text
    role = context.user_data.get('role')

    if not role:
        await update.message.reply_text("❌ Ошибка. Начни процесс заново.",
                                        reply_markup=main_menu())
        return ConversationHandler.END

    if user_input.lower() == SECRET_WORD.lower():
        try:
            # Проверяем, рабочее ли сейчас время
            msk_tz = pytz.timezone('Europe/Moscow')
            now_msk = datetime.now(msk_tz)
            current_time = now_msk.time()
            weekday = now_msk.weekday()

            is_working_time = (weekday < 6 and time(9, 0) <= current_time <= time(21, 0)) or \
                              (weekday == 6 and time(10, 0) <= current_time <= time(21, 0))

            if is_working_time:
                # Рабочее время - сразу бронь
                new_status = "Бронь"
                reserved_until = str(datetime.now() + timedelta(hours=2))
                reply_text = f"✅ Роль <b>{role['name']}</b> теперь твоя.\n\n" + \
                             f"Ссылка: {GROUP_LINK}\n\n" + \
                             "⚠️ <b>У тебя ровно 2 часа на то, чтобы вступить в чат, иначе придется начинать процедуру сначала</b>\n" + \
                             "Хочешь отменить бронь? Нажимай /cancel_booking"

                # Обновляем роль
                execute_supabase_query(
                    supabase.table("starrail_roles").update({
                        "status":
                        new_status,
                        "user_id":
                        update.effective_user.id,
                        "reserved_until":
                        reserved_until,
                        "waiting_since":
                        None
                    }).eq("id", role["id"]))
            else:
                # Нерабочее время - ставим в ожидание
                new_status = "Ожидание"
                reserved_until = None

                # Рассчитываем время следующего открытия
                if weekday < 5 or (weekday == 5 and current_time > time(
                        21, 0)) or (weekday == 6
                                    and current_time > time(21, 0)):
                    # Если сегодня будний день после 21:00 или выходной после 21:00 - следующее открытие завтра в 9:00
                    next_open = now_msk.replace(hour=9, minute=0,
                                                second=0) + timedelta(days=1)
                elif weekday == 5 and current_time < time(21, 0):
                    # Если суббота до 21:00 - сегодня ещё есть время
                    next_open = now_msk
                elif weekday == 6 and current_time < time(10, 0):
                    # Если воскресенье до 10:00 - сегодня в 10:00
                    next_open = now_msk.replace(hour=10, minute=0, second=0)
                elif weekday == 6 and current_time > time(21, 0):
                    # Если воскресенье после 21:00 - завтра в 9:00
                    next_open = now_msk.replace(hour=9, minute=0,
                                                second=0) + timedelta(days=1)
                else:
                    # По умолчанию - завтра в 9:00
                    next_open = now_msk.replace(hour=9, minute=0,
                                                second=0) + timedelta(days=1)

                next_open_str = next_open.strftime('%d.%m.%Y в %H:%M')

                reply_text = f"⏳ <b>Сейчас нерабочее время.</b>\n\n" + \
                             f"Роль <b>{role['name']}</b> поставлена в очередь и будет ждать тебя.\n" + \
                             f"Следующее открытие приёма заявок: <b>{next_open_str} МСК</b>\n\n" + \
                             f"Я пришлю уведомление, когда можно будет войти.\n" + \
                             f"Хочешь отменить бронь? Нажимай /cancel_booking"

                # Обновляем роль
                execute_supabase_query(
                    supabase.table("starrail_roles").update({
                        "status":
                        new_status,
                        "user_id":
                        update.effective_user.id,
                        "reserved_until":
                        None,
                        "waiting_since":
                        str(datetime.now())
                    }).eq("id", role["id"]))

            # Уведомляем всех получателей
            for recipient_id in NOTIFICATION_RECIPIENTS:
                if recipient_id:
                    try:
                        user = update.effective_user
                        username = f"@{user.username}" if user.username else user.first_name
                        status_text = "в ожидании" if new_status == "Ожидание" else "забронирована"
                        await context.bot.send_message(
                            chat_id=recipient_id,
                            text=
                            f"🔔 *Новая заявка:*\nПользователь: {username}\nРоль: {role['name']}\nСтатус: {status_text}",
                            parse_mode=ParseMode.MARKDOWN)
                    except Exception as e:
                        logger.error(
                            f"Ошибка уведомления получателя {recipient_id}: {e}"
                        )

            await update.message.reply_text(reply_text,
                                            parse_mode=ParseMode.HTML,
                                            reply_markup=main_menu())

        except Exception as e:
            logger.error(f"Ошибка бронирования: {e}")
            await update.message.reply_text(
                "⚠️ Отец хмурится... Ошибка при бронировании.",
                reply_markup=main_menu())
    else:
        await update.message.reply_text(
            "❌ Неверно. Хочешь подсказку? Нет, не хочешь. Читай правила.\n\n"
            "(Введи слово повторно или нажми /cancel)",
            reply_markup=ReplyKeyboardRemove())
        return ENTERING_SECRET_WORD

    return ConversationHandler.END


async def check_expired_bookings(context: ContextTypes.DEFAULT_TYPE):
    try:
        now = datetime.now(pytz.utc)

        # Получаем все брони
        roles = execute_supabase_query(
            supabase.table("starrail_roles").select("*").eq("status", "Бронь"))

        if not roles:
            return

        for role in roles:
            reserved_until = datetime.fromisoformat(
                role["reserved_until"]).replace(tzinfo=pytz.utc)
            time_left = reserved_until - now

            # Если время вышло
            if time_left.total_seconds() <= 0:
                execute_supabase_query(
                    supabase.table("starrail_roles").update({
                        "status":
                        "Свободен",
                        "user_id":
                        None,
                        "reserved_until":
                        None
                    }).eq("id", role["id"]))

                if role["user_id"]:
                    try:
                        await context.bot.send_message(
                            chat_id=role["user_id"],
                            text=
                            f"⌛ Ваша бронь роли *{role['name']}* истекла. Хотите повторить?",
                            parse_mode=ParseMode.MARKDOWN)
                    except Exception as e:
                        logger.error(
                            f"Не удалось уведомить пользователя {role['user_id']}: {e}"
                        )

            # Уведомления за 1 час, 30 минут и 5 минут
            elif role["user_id"]:
                notification_text = None

                if timedelta(minutes=5) < time_left <= timedelta(minutes=30):
                    if time_left <= timedelta(
                            minutes=30) and not role.get("notified_30min"):
                        notification_text = f"⏳ До окончания брони роли *{role['name']}* осталось 30 минут.\n/cancel_booking - если передумали"
                        execute_supabase_query(
                            supabase.table("starrail_roles").update({
                                "notified_30min":
                                True
                            }).eq("id", role["id"]))

                elif timedelta(minutes=1) < time_left <= timedelta(minutes=5):
                    if time_left <= timedelta(
                            minutes=5) and not role.get("notified_5min"):
                        notification_text = f"⏳ До окончания брони роли *{role['name']}* осталось 5 минут!\n/cancel_booking - если передумали"
                        execute_supabase_query(
                            supabase.table("starrail_roles").update({
                                "notified_5min":
                                True
                            }).eq("id", role["id"]))

                elif time_left <= timedelta(
                        hours=1) and not role.get("notified_1hour"):
                    notification_text = f"⏳ До окончания брони роли *{role['name']}* остался 1 час.\n/cancel_booking - если передумали"
                    execute_supabase_query(
                        supabase.table("starrail_roles").update({
                            "notified_1hour":
                            True
                        }).eq("id", role["id"]))

                if notification_text and role["user_id"]:
                    try:
                        await context.bot.send_message(
                            chat_id=role["user_id"],
                            text=notification_text,
                            parse_mode=ParseMode.MARKDOWN)
                    except Exception as e:
                        logger.error(
                            f"Не удалось уведомить пользователя {role['user_id']}: {e}"
                        )

    except Exception as e:
        logger.error(f"Ошибка при проверке броней: {e}")


async def check_waiting_users(context: ContextTypes.DEFAULT_TYPE):
    """Проверяет, не наступило ли рабочее время для ожидающих пользователей"""
    try:
        msk_tz = pytz.timezone('Europe/Moscow')
        now_msk = datetime.now(msk_tz)
        current_time = now_msk.time()
        weekday = now_msk.weekday()

        # Проверяем, рабочее ли сейчас время
        is_working_time = (weekday < 6 and time(9, 0) <= current_time <= time(21, 0)) or \
                          (weekday == 6 and time(10, 0) <= current_time <= time(21, 0))

        if not is_working_time:
            return  # Не рабочее время - выходим

        # Получаем всех ожидающих
        waiting_roles = execute_supabase_query(
            supabase.table("starrail_roles").select("*").eq(
                "status", "Ожидание").order("waiting_since"))

        if not waiting_roles:
            return

        logger.info(f"Найдено {len(waiting_roles)} ожидающих пользователей")

        for role in waiting_roles:
            if not role.get("user_id"):
                continue

            # Проверяем, не отправляли ли уже уведомление сегодня
            last_notified = role.get("last_waiting_notified")
            if last_notified:
                last_date = datetime.fromisoformat(last_notified).date()
                if last_date == now_msk.date():
                    continue  # Сегодня уже уведомляли

            # Создаём клавиатуру для подтверждения
            keyboard = InlineKeyboardMarkup([[
                InlineKeyboardButton(
                    "✅ Да, хочу войти",
                    callback_data=f"confirm_entry_{role['id']}"),
                InlineKeyboardButton(
                    "❌ Отменить бронь",
                    callback_data=f"cancel_entry_{role['id']}")
            ]])

            try:
                await context.bot.send_message(
                    chat_id=role["user_id"],
                    text=f"⏰ *Приём заявок открыт!*\n\n"
                    f"Твоя роль *{role['name']}* ждёт тебя.\n"
                    f"Хочешь войти в чат сейчас? У тебя будет 2 часа на вступление.\n\n"
                    f"Если не ответишь до конца рабочего дня, бронь будет автоматически отменена.",
                    parse_mode=ParseMode.MARKDOWN,
                    reply_markup=keyboard)

                # Запоминаем, что уведомили сегодня
                execute_supabase_query(
                    supabase.table("starrail_roles").update({
                        "last_waiting_notified":
                        str(now_msk)
                    }).eq("id", role["id"]))

            except Exception as e:
                logger.error(
                    f"Не удалось уведомить пользователя {role['user_id']}: {e}"
                )

    except Exception as e:
        logger.error(f"Ошибка при проверке ожидающих: {e}")


async def check_expired_waiting(context: ContextTypes.DEFAULT_TYPE):
    """Проверяет и отменяет ожидающие брони, если пользователь не ответил за рабочее время"""
    try:
        msk_tz = pytz.timezone('Europe/Moscow')
        now_msk = datetime.now(msk_tz)
        current_time = now_msk.time()
        weekday = now_msk.weekday()

        # Проверяем, не конец ли рабочего дня
        is_end_of_working_day = False
        if weekday < 6 and current_time > time(21, 0):
            is_end_of_working_day = True
        elif weekday == 6 and current_time > time(21, 0):
            is_end_of_working_day = True

        if not is_end_of_working_day:
            return

        # Получаем всех ожидающих, которых уведомляли сегодня
        today_str = now_msk.date().isoformat()
        waiting_roles = execute_supabase_query(
            supabase.table("starrail_roles").select("*").eq(
                "status", "Ожидание"))

        if not waiting_roles:
            return

        for role in waiting_roles:
            last_notified = role.get("last_waiting_notified")
            if not last_notified:
                continue

            last_date = datetime.fromisoformat(last_notified).date()
            if last_date != now_msk.date():
                continue  # Уведомляли не сегодня

            # Отменяем бронь
            execute_supabase_query(
                supabase.table("starrail_roles").update({
                    "status":
                    "Свободен",
                    "user_id":
                    None,
                    "reserved_until":
                    None,
                    "waiting_since":
                    None,
                    "last_waiting_notified":
                    None
                }).eq("id", role["id"]))

            if role["user_id"]:
                try:
                    await context.bot.send_message(
                        chat_id=role["user_id"],
                        text=
                        f"⌛ Твоя бронь роли *{role['name']}* отменена, так как ты не ответил на приглашение.\n"
                        f"Если всё ещё хочешь вступить - забронируй роль заново!",
                        parse_mode=ParseMode.MARKDOWN)
                except Exception as e:
                    logger.error(
                        f"Не удалось уведомить пользователя {role['user_id']}: {e}"
                    )

    except Exception as e:
        logger.error(f"Ошибка при проверке истекших ожиданий: {e}")


async def handle_entry_confirmation(update: Update,
                                    context: ContextTypes.DEFAULT_TYPE):
    """Обработка ответов от ожидающих пользователей"""
    query = update.callback_query
    await query.answer()

    data = query.data

    if data.startswith("confirm_entry_"):
        role_id = int(data.replace("confirm_entry_", ""))

        # Получаем роль
        role = execute_supabase_query(
            supabase.table("starrail_roles").select("*").eq("id", role_id))

        if not role:
            await query.edit_message_text("❌ Роль не найдена.")
            return

        role = role[0]

        # Обновляем статус на Бронь с таймером 2 часа
        execute_supabase_query(
            supabase.table("starrail_roles").update({
                "status":
                "Бронь",
                "reserved_until":
                str(datetime.now() + timedelta(hours=2)),
                "waiting_since":
                None,
                "last_waiting_notified":
                None
            }).eq("id", role_id))

        await query.edit_message_text(
            f"✅ Отлично! Роль *{role['name']}* теперь твоя.\n\n"
            f"Ссылка: {GROUP_LINK}\n\n"
            f"⚠️ У тебя ровно 2 часа на вступление!",
            parse_mode=ParseMode.MARKDOWN)

    elif data.startswith("cancel_entry_"):
        role_id = int(data.replace("cancel_entry_", ""))

        # Получаем роль
        role = execute_supabase_query(
            supabase.table("starrail_roles").select("*").eq("id", role_id))

        if not role:
            await query.edit_message_text("❌ Роль не найдена.")
            return

        role = role[0]

        # Освобождаем роль
        execute_supabase_query(
            supabase.table("starrail_roles").update({
                "status":
                "Свободен",
                "user_id":
                None,
                "reserved_until":
                None,
                "waiting_since":
                None,
                "last_waiting_notified":
                None
            }).eq("id", role_id))

        await query.edit_message_text(
            f"❌ Бронь роли *{role['name']}* отменена.\n"
            f"Если передумаешь - всегда можешь забронировать снова!",
            parse_mode=ParseMode.MARKDOWN)


# ===== АДМИН-ФУНКЦИИ =====
async def admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if user.id != ADMIN_ID:
        logger.warning(
            f"Попытка доступа к админ-панели от неавторизованного пользователя: {user.username} (ID: {user.id})"
        )
        await update.message.reply_text(
            "⛔ У вас нет прав доступа к этой команде.")
        return ConversationHandler.END

    logger.info(f"Админ-панель открыта пользователем: {user.username}")
    context.user_data.clear()
    await update.message.reply_text("🔐 Админ-панель:",
                                    reply_markup=admin_inline_keyboard())
    return ADMIN_PANEL


async def show_current_roles(query: CallbackQuery,
                             context: ContextTypes.DEFAULT_TYPE):
    try:
        roles = execute_supabase_query(
            supabase.table("starrail_roles").select("*").or_(
                "status.eq.Бронь,status.eq.Занята,status.eq.Ожидание").order(
                    "category").order("name"))

        if not roles:
            await query.edit_message_text("❌ Нет активных ролей.",
                                          reply_markup=admin_inline_keyboard())
            return ADMIN_PANEL

        text = "📋 <b>Активные роли (Бронь/Занята/Ожидание):</b>\n\n"
        for role in roles:
            emoji = STATUS_EMOJI.get(role["status"], "⚪")
            user_info = ""
            if role["user_id"]:
                try:
                    user = await context.bot.get_chat(role["user_id"])
                    user_info = f" (@{user.username})" if user.username else f" (ID: {user.id})"
                except Exception as e:
                    user_info = f" (ID: {role['user_id']})"
                    logger.error(
                        f"Ошибка получения информации о пользователе: {e}")

            text += f"{emoji} <code>{role['name']}</code> — {role['status']}{user_info}\n"
            if role.get("waiting_since") and role["status"] == "Ожидание":
                waiting_date = datetime.fromisoformat(
                    role["waiting_since"]).strftime("%d.%m.%Y %H:%M")
                text += f"      ⏳ В очереди с: {waiting_date}\n"

        await query.edit_message_text(text,
                                      parse_mode=ParseMode.HTML,
                                      reply_markup=admin_inline_keyboard())
        return ADMIN_PANEL
    except Exception as e:
        logger.error(f"Ошибка в show_current_roles: {e}")
        await query.edit_message_text("⚠️ Ошибка загрузки ролей.",
                                      reply_markup=admin_inline_keyboard())
        return ADMIN_PANEL


async def admin_button_handler(update: Update,
                               context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    logger.info(f"Обработка callback: {data}")

    try:
        if data == "admin_swap":
            await query.edit_message_text(
                "🔄 <b>Обмен ролями</b>\nВведите имя ПЕРВОЙ роли:",
                parse_mode=ParseMode.HTML)
            return SWAP_ROLES_FIRST

        elif data == "admin_change_status":
            await query.edit_message_text(
                "🔄 <b>Изменение статуса</b>\n\n"
                "Выберите действие:",
                parse_mode=ParseMode.HTML,
                reply_markup=InlineKeyboardMarkup(
                    [[
                        InlineKeyboardButton(
                            "🟡 Назначить бронь",
                            callback_data="change_status_reserve"),
                        InlineKeyboardButton(
                            "🔴 Назначить занятой",
                            callback_data="change_status_taken")
                    ],
                     [
                         InlineKeyboardButton(
                             "🟢 Освободить роль",
                             callback_data="change_status_free"),
                         InlineKeyboardButton("🔙 Назад",
                                              callback_data="back_to_admin")
                     ]]))
            return ADMIN_PANEL

        elif data == "admin_add_role":
            await query.edit_message_text(
                "➕ <b>Добавление роли</b>\nВведите имя новой роли:",
                parse_mode=ParseMode.HTML)
            return ADD_ROLE_NAME

        elif data == "admin_delete_role":
            await query.edit_message_text(
                "🗑 <b>Удаление роли</b>\nВведите имя роли для удаления:",
                parse_mode=ParseMode.HTML)
            return DELETE_ROLE_SELECT

        elif data == "admin_current":
            return await show_current_roles(query, context)

        elif data == "admin_rests":
            await query.edit_message_text(
                "🔗 <b>Управление рестами</b>\n\n"
                "Выберите действие:",
                parse_mode=ParseMode.HTML,
                reply_markup=InlineKeyboardMarkup(
                    [[
                        InlineKeyboardButton("➕ Добавить рест",
                                             callback_data="add_rest"),
                        InlineKeyboardButton("🗑 Удалить рест",
                                             callback_data="delete_rest")
                    ],
                     [
                         InlineKeyboardButton("🔙 Назад",
                                              callback_data="back_to_admin")
                     ]]))
            return RESTS_MENU

        # Обработка кнопок изменения статуса
        elif data in [
                "change_status_reserve", "change_status_taken",
                "change_status_free"
        ]:
            return await change_status_handler(update, context)

        elif data.startswith("status_"):
            role = context.user_data.get('role_to_change')
            if not role:
                await query.edit_message_text(
                    "❌ Роль не выбрана", reply_markup=admin_inline_keyboard())
                return ADMIN_PANEL

            new_status = data.replace("status_", "").capitalize()

            # Для освобождения роли (статус "Свободен")
            if new_status == "Free":  # Если callback_data был "status_free"
                new_status = "Свободен"
                update_data = {
                    "status": new_status,
                    "user_id": None,
                    "reserved_until": None,
                    "waiting_since": None,
                    "last_waiting_notified": None
                }
            else:
                update_data = {"status": new_status}

            execute_supabase_query(
                supabase.table("starrail_roles").update(update_data).eq(
                    "id", role["id"]))

            await query.edit_message_text(
                f"✅ Статус роли {role['name']} изменён на {new_status}",
                reply_markup=admin_inline_keyboard())
            return ADMIN_PANEL

        elif data == "confirm_add_role":
            return await confirm_add_role(update, context)

        elif data == "confirm_delete_role":
            return await confirm_delete_role(update, context)

        elif data == "admin_cancel" or data == "back_to_admin":
            await query.edit_message_text("🔐 Админ-панель:",
                                          reply_markup=admin_inline_keyboard())
            return ADMIN_PANEL

    except Exception as e:
        logger.error(f"Ошибка в обработчике кнопок: {str(e)}")
        await query.edit_message_text("⚠️ Произошла ошибка. Попробуйте снова.",
                                      reply_markup=admin_inline_keyboard())
        return ADMIN_PANEL


async def change_status_handler(update: Update,
                                context: ContextTypes.DEFAULT_TYPE):
    """Обработчик выбора типа изменения статуса"""
    query = update.callback_query
    await query.answer()
    data = query.data

    if data == "change_status_reserve":
        context.user_data['status_change_type'] = "Бронь"
        await query.edit_message_text(
            "🟡 <b>Назначение брони</b>\n\n"
            "Введите @username или ID пользователя:\n"
            "<i>(ID можно получить в 'Текущие роли')</i>",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🔙 Назад", callback_data="back_to_admin")
            ]]))
        return CHANGE_STATUS_SELECT_USER

    elif data == "change_status_taken":
        context.user_data['status_change_type'] = "Занята"
        await query.edit_message_text(
            "🔴 <b>Назначение занятой роли</b>\n\n"
            "Введите @username или ID пользователя:\n"
            "<i>(ID можно получить в 'Текущие роли')</i>",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🔙 Назад", callback_data="back_to_admin")
            ]]))
        return CHANGE_STATUS_SELECT_USER

    elif data == "change_status_free":
        # Используем новый путь для освобождения роли
        await query.edit_message_text(
            "🟢 <b>Освобождение роли</b>\n\n"
            "Введите имя роли для освобождения:",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🔙 Назад", callback_data="back_to_admin")
            ]]))
        return FREE_ROLE_SELECT

    elif data == "back_to_admin":
        await query.edit_message_text("🔐 Админ-панель:",
                                      reply_markup=admin_inline_keyboard())
        return ADMIN_PANEL

    # Если callback_data не распознан, возвращаемся в админ-панель
    await query.edit_message_text("🔐 Админ-панель:",
                                  reply_markup=admin_inline_keyboard())
    return ADMIN_PANEL


async def handle_admin_message(update: Update,
                               context: ContextTypes.DEFAULT_TYPE):
    current_state = await context.application.persistence.get_conversation(
        update.effective_chat.id, update.effective_user.id)
    logger.info(
        f"Получено сообщение в состоянии {current_state}: {update.message.text}"
    )

    if current_state == SWAP_ROLES_FIRST:
        return await handle_swap_roles_first(update, context)
    elif current_state == SWAP_ROLES_SECOND:
        return await handle_swap_roles_second(update, context)
    elif current_state == FORCE_CHANGE_ROLE_SELECT:
        return await handle_select_role_for_status(update, context)
    elif current_state == FREE_ROLE_SELECT:
        return await free_role_select(update, context)
    elif current_state == CHANGE_STATUS_SELECT_USER:
        return await change_status_select_user(update, context)
    elif current_state == ADD_ROLE_NAME:
        return await add_role_name(update, context)
    elif current_state == ADD_ROLE_CATEGORY:
        return await add_role_category(update, context)
    elif current_state == DELETE_ROLE_SELECT:
        return await delete_role_select(update, context)
    elif current_state == ADD_REST_SELECT_ROLE:
        return await add_rest_select_role(update, context)
    elif current_state == ADD_REST_DATE:
        return await add_rest_date(update, context)

    await update.message.reply_text(
        "Неизвестная команда. Используйте кнопки админ-панели.",
        reply_markup=admin_inline_keyboard())
    return ADMIN_PANEL


async def handle_swap_roles_first(update: Update,
                                  context: ContextTypes.DEFAULT_TYPE):
    print("📥 Получено сообщение в SWAP_ROLES_FIRST:", update.message.text)
    logger.info("📥 Получено сообщение в SWAP_ROLES_FIRST: %s",
                update.message.text)

    role_name = update.message.text
    role = execute_supabase_query(
        supabase.table("starrail_roles").select("*").eq("name", role_name))

    if not role:
        await update.message.reply_text("❌ Роль не найдена")
        return SWAP_ROLES_FIRST

    context.user_data['first_role'] = role[0]
    await update.message.reply_text("Введите имя ВТОРОЙ роли для обмена:")
    return SWAP_ROLES_SECOND


async def handle_swap_roles_second(update: Update,
                                   context: ContextTypes.DEFAULT_TYPE):
    second_role_name = update.message.text
    first_role = context.user_data.get('first_role')

    if not first_role:
        await update.message.reply_text("❌ Первая роль не найдена")
        return ADMIN_PANEL

    second_role = execute_supabase_query(
        supabase.table("starrail_roles").select("*").eq(
            "name", second_role_name))

    if not second_role:
        await update.message.reply_text("❌ Роль не найдена")
        return SWAP_ROLES_SECOND

    second_role = second_role[0]

    execute_supabase_query(
        supabase.table("starrail_roles").update({
            "user_id":
            second_role["user_id"],
            "status":
            second_role["status"]
        }).eq("id", first_role["id"]))

    execute_supabase_query(
        supabase.table("starrail_roles").update({
            "user_id":
            first_role["user_id"],
            "status":
            first_role["status"]
        }).eq("id", second_role["id"]))

    await update.message.reply_text(
        f"✅ Роли обменяны:\n"
        f"{first_role['name']} ↔ {second_role['name']}",
        reply_markup=admin_inline_keyboard())
    return ADMIN_PANEL


async def handle_select_role_for_status(update: Update,
                                        context: ContextTypes.DEFAULT_TYPE):
    role_name = update.message.text
    role = execute_supabase_query(
        supabase.table("starrail_roles").select("*").eq("name", role_name))

    if not role:
        await update.message.reply_text("❌ Роль не найдена")
        return FORCE_CHANGE_ROLE_SELECT

    context.user_data['role_to_change'] = role[0]
    await update.message.reply_text(
        f"Выберите новый статус для роли {role_name}:",
        reply_markup=status_inline_keyboard())
    return FORCE_CHANGE_ROLE_STATUS


async def change_status_select_user(update: Update,
                                    context: ContextTypes.DEFAULT_TYPE):
    """Получение username/ID пользователя"""
    user_input = update.message.text.strip()

    # Если пользователь нажал "Назад"
    if user_input == "🔙 Назад":
        await update.message.reply_text("🔐 Админ-панель:",
                                        reply_markup=admin_inline_keyboard())
        return ADMIN_PANEL

    # Проверяем, является ли ввод username
    if user_input.startswith('@'):
        username = user_input[1:]  # Убираем @
        try:
            # Пытаемся получить user_id по username
            user = await context.bot.get_chat(f"@{username}")
            user_id = user.id
            username_display = user_input
        except Exception as e:
            logger.error(
                f"Ошибка получения пользователя по username {username}: {e}")
            await update.message.reply_text(
                f"❌ Не удалось найти пользователя {user_input}\n"
                "Проверьте правильность написания или используйте ID.\n\n"
                "Попробуйте ещё раз:",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("🔙 Назад",
                                         callback_data="back_to_admin")
                ]]))
            return CHANGE_STATUS_SELECT_USER
    else:
        # Пытаемся парсить как ID
        try:
            user_id = int(user_input)
            # Проверяем, существует ли такой пользователь
            user = await context.bot.get_chat(user_id)
            username_display = f"@{user.username}" if user.username else f"ID: {user_id}"
        except (ValueError, Exception) as e:
            logger.error(f"Ошибка парсинга ID {user_input}: {e}")
            await update.message.reply_text(
                f"❌ Неверный формат ID: {user_input}\n"
                "Используйте @username или числовой ID.\n\n"
                "Попробуйте ещё раз:",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("🔙 Назад",
                                         callback_data="back_to_admin")
                ]]))
            return CHANGE_STATUS_SELECT_USER

    # Сохраняем данные
    context.user_data['status_change_user_id'] = user_id
    context.user_data['status_change_username'] = username_display

    # Получаем роли в зависимости от типа операции
    status_type = context.user_data['status_change_type']

    if status_type == "Бронь":
        # Для брони показываем только свободные роли
        roles = execute_supabase_query(
            supabase.table("starrail_roles").select("*").eq(
                "status", "Свободен").order("name"))
        message = f"🟡 <b>Выберите роль для брони пользователя {username_display}:</b>\n(только свободные роли)"
    else:  # "Занята"
        # Для занятия можно выбрать любую роль
        roles = execute_supabase_query(
            supabase.table("starrail_roles").select("*").order("name"))
        message = f"🔴 <b>Выберите роль для занятия пользователем {username_display}:</b>"

    if not roles:
        await update.message.reply_text(
            "❌ Нет доступных ролей для выбранного действия.",
            reply_markup=admin_inline_keyboard())
        return ADMIN_PANEL

    # Создаём клавиатуру с ролями
    keyboard = []
    row = []
    for i, role in enumerate(roles, 1):
        row.append(
            InlineKeyboardButton(role["name"],
                                 callback_data=f"select_role_{role['id']}"))
        if i % 2 == 0 or i == len(roles):
            keyboard.append(row)
            row = []

    keyboard.append(
        [InlineKeyboardButton("🔙 Назад", callback_data="back_to_admin")])

    await update.message.reply_text(
        message,
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup(keyboard))
    return CHANGE_STATUS_SELECT_ROLE


async def change_status_select_role(update: Update,
                                    context: ContextTypes.DEFAULT_TYPE):
    """Выбор роли для назначения"""
    query = update.callback_query
    await query.answer()

    data = query.data

    if data == "back_to_admin":
        await query.edit_message_text("🔐 Админ-панель:",
                                      reply_markup=admin_inline_keyboard())
        return ADMIN_PANEL

    # Получаем ID роли
    role_id = int(data.replace("select_role_", ""))

    # Получаем информацию о роли
    role = execute_supabase_query(
        supabase.table("starrail_roles").select("*").eq("id", role_id))

    if not role:
        await query.edit_message_text("❌ Роль не найдена.",
                                      reply_markup=admin_inline_keyboard())
        return ADMIN_PANEL

    role = role[0]
    context.user_data['status_change_role'] = role

    status_type = context.user_data['status_change_type']
    username = context.user_data['status_change_username']

    # Формируем сообщение подтверждения
    if status_type == "Бронь":
        emoji = "🟡"
        time_info = "⏰ Бронь на 2 часа"
    elif status_type == "Занята":
        emoji = "🔴"
        time_info = "⏳ Бессрочно"
    else:
        emoji = "🟢"
        time_info = "✅ Освобождение"

    await query.edit_message_text(
        f"{emoji} <b>Подтвердите назначение:</b>\n\n"
        f"👤 <b>Пользователь:</b> {username}\n"
        f"🎭 <b>Роль:</b> {role['name']}\n"
        f"📂 <b>Категория:</b> {role['category']}\n"
        f"📊 <b>Текущий статус:</b> {role['status']}\n"
        f"➡️ <b>Новый статус:</b> {status_type}\n"
        f"⏱️ <b>Время:</b> {time_info}\n\n"
        f"<i>Текущий владелец роли будет уведомлён об изменении.</i>",
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("✅ Подтвердить",
                                 callback_data="confirm_status_change"),
            InlineKeyboardButton("❌ Отмена", callback_data="back_to_admin")
        ]]))
    return CHANGE_STATUS_CONFIRM


async def confirm_status_change(update: Update,
                                context: ContextTypes.DEFAULT_TYPE):
    """Подтверждение и выполнение изменения статуса"""
    query = update.callback_query
    await query.answer()

    # Получаем данные из контекста
    status_type = context.user_data.get('status_change_type')
    user_id = context.user_data.get('status_change_user_id')
    username = context.user_data.get('status_change_username')
    role = context.user_data.get('status_change_role')

    if not all([status_type, user_id, username, role]):
        await query.edit_message_text("❌ Ошибка: данные не найдены.",
                                      reply_markup=admin_inline_keyboard())
        return ADMIN_PANEL

    try:
        # Обновляем данные в зависимости от статуса
        update_data = {"status": status_type, "user_id": user_id}

        if status_type == "Бронь":
            update_data["reserved_until"] = str(datetime.now() +
                                                timedelta(hours=2))
            update_data["waiting_since"] = None
            update_data["last_waiting_notified"] = None
        elif status_type == "Свободен":
            update_data["user_id"] = None
            update_data["reserved_until"] = None
            update_data["waiting_since"] = None
            update_data["last_waiting_notified"] = None

        # Если у роли был предыдущий владелец - уведомляем его
        old_user_id = role.get("user_id")
        if old_user_id and old_user_id != user_id:
            try:
                await context.bot.send_message(
                    chat_id=old_user_id,
                    text=
                    f"⚠️ Администратор изменил статус вашей роли *{role['name']}* на *{status_type}*",
                    parse_mode=ParseMode.MARKDOWN)
            except Exception as e:
                logger.error(
                    f"Не удалось уведомить старого владельца {old_user_id}: {e}"
                )

        # Обновляем роль в базе
        execute_supabase_query(
            supabase.table("starrail_roles").update(update_data).eq(
                "id", role["id"]))

        # Уведомляем нового пользователя (если не освобождаем роль)
        if status_type != "Свободен":
            try:
                await context.bot.send_message(
                    chat_id=user_id,
                    text=
                    f"🎭 Администратор назначил вам роль *{role['name']}* (статус: *{status_type}*)",
                    parse_mode=ParseMode.MARKDOWN)
            except Exception as e:
                logger.error(
                    f"Не удалось уведомить нового владельца {user_id}: {e}")

        await query.edit_message_text(
            f"✅ Роль <b>{role['name']}</b> успешно назначена пользователю <b>{username}</b>\n"
            f"Статус: <b>{status_type}</b>",
            parse_mode=ParseMode.HTML,
            reply_markup=admin_inline_keyboard())

    except Exception as e:
        logger.error(f"Ошибка изменения статуса: {e}")
        await query.edit_message_text(f"❌ Ошибка при изменении статуса: {e}",
                                      reply_markup=admin_inline_keyboard())

    # Очищаем временные данные
    for key in [
            'status_change_type', 'status_change_user_id',
            'status_change_username', 'status_change_role'
    ]:
        context.user_data.pop(key, None)

    return ADMIN_PANEL


async def add_role_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    role_name = update.message.text
    existing_role = execute_supabase_query(
        supabase.table("starrail_roles").select("*").eq("name", role_name))

    if existing_role:
        await update.message.reply_text(
            "❌ Роль с таким именем уже существует! Введите другое имя:",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("❌ Отмена", callback_data="admin_cancel")
            ]]))
        return ADD_ROLE_NAME

    context.user_data['new_role'] = {'name': role_name}
    await update.message.reply_text(
        "Введите категорию для новой роли (Звездный экспресс, Ярило VI и т.д.):",
        reply_markup=ReplyKeyboardRemove())
    return ADD_ROLE_CATEGORY


async def add_role_category(update: Update,
                            context: ContextTypes.DEFAULT_TYPE):
    category = update.message.text
    context.user_data['new_role']['category'] = category
    role = context.user_data['new_role']

    await update.message.reply_text(
        f"Подтвердите создание роли:\n\n"
        f"Имя: {role['name']}\n"
        f"Категория: {role['category']}\n\n"
        f"Статус: Свободен (по умолчанию)",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("✅ Подтвердить",
                                 callback_data="confirm_add_role")
        ], [InlineKeyboardButton("❌ Отменить",
                                 callback_data="admin_cancel")]]))
    return ADD_ROLE_CONFIRM


async def confirm_add_role(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    role = context.user_data['new_role']

    try:
        execute_supabase_query(
            supabase.table("starrail_roles").insert({
                "name":
                role['name'],
                "category":
                role['category'],
                "status":
                "Свободен",
                "user_id":
                None,
                "reserved_until":
                None,
                "waiting_since":
                None,
                "last_waiting_notified":
                None
            }))
        await query.edit_message_text(
            f"✅ Роль {role['name']} успешно добавлена!",
            reply_markup=admin_inline_keyboard())
    except Exception as e:
        logger.error(f"Ошибка добавления роли: {e}")
        await query.edit_message_text(
            "⚠️ Ошибка при добавлении роли. Проверьте логи.",
            reply_markup=admin_inline_keyboard())

    return ADMIN_PANEL


async def free_role_select(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Освобождение роли (без выбора статуса)"""
    role_name = update.message.text

    # Проверяем, если пользователь нажал "Назад"
    if role_name == "🔙 Назад":
        await update.message.reply_text("🔐 Админ-панель:",
                                        reply_markup=admin_inline_keyboard())
        return ADMIN_PANEL

    role = execute_supabase_query(
        supabase.table("starrail_roles").select("*").eq("name", role_name))

    if not role:
        await update.message.reply_text(
            "❌ Роль не найдена. Попробуйте ещё раз:",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🔙 Назад", callback_data="back_to_admin")
            ]]))
        return FREE_ROLE_SELECT

    role = role[0]
    user_id = role["user_id"]

    # Освобождаем роль
    execute_supabase_query(
        supabase.table("starrail_roles").update({
            "status": "Свободен",
            "user_id": None,
            "reserved_until": None,
            "waiting_since": None,
            "last_waiting_notified": None
        }).eq("id", role["id"]))

    # Уведомляем пользователя, если у роли был владелец
    if user_id:
        try:
            await context.bot.send_message(
                chat_id=user_id,
                text=f"❌ Администратор снял вашу бронь роли {role['name']}",
                parse_mode=ParseMode.HTML)
        except Exception as e:
            logger.error(
                f"Ошибка отправки уведомления пользователю {user_id}: {e}")

    await update.message.reply_text(
        f"✅ Роль <b>{role['name']}</b> освобождена!",
        parse_mode=ParseMode.HTML,
        reply_markup=admin_inline_keyboard())

    return ADMIN_PANEL


async def delete_role_select(update: Update,
                             context: ContextTypes.DEFAULT_TYPE):
    role_name_to_delete = update.message.text
    role = execute_supabase_query(
        supabase.table("starrail_roles").select("*").eq(
            "name", role_name_to_delete))
    if not role:
        await update.message.reply_text(
            f"❌ Роль '{role_name_to_delete}' не найдена. Пожалуйста, введите корректное имя роли или нажмите Отмена.",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton(" ❌   Отмена ",
                                     callback_data="admin_cancel")
            ]]))
        return DELETE_ROLE_SELECT

    context.user_data['role_to_delete'] = role[0]

    keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton(f"✅ Подтвердить удаление '{role_name_to_delete}'",
                             callback_data="confirm_delete_role")
    ], [InlineKeyboardButton("❌ Отмена", callback_data="admin_cancel")]])
    await update.message.reply_text(
        f"Вы уверены, что хотите удалить роль '{role_name_to_delete}'? Это действие необратимо!",
        reply_markup=keyboard)
    return CONFIRM_DELETE_ROLE


async def confirm_delete_role(update: Update,
                              context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    role_to_delete = context.user_data.get('role_to_delete')
    if not role_to_delete:
        await query.edit_message_text(
            "❌ Ошибка: Роль для удаления не найдена в контексте. Начните заново.",
            reply_markup=admin_inline_keyboard())
        return ADMIN_PANEL

    try:
        execute_supabase_query(
            supabase.table("starrail_roles").delete().eq(
                "id", role_to_delete["id"]))

        await query.edit_message_text(
            f"✅ Роль '{role_to_delete['name']}' успешно удалена.",
            reply_markup=admin_inline_keyboard())
    except Exception as e:
        logger.error(f"Ошибка при удалении роли {role_to_delete['name']}: {e}")
        await query.edit_message_text(
            f"⚠ Ошибка при удалении роли '{role_to_delete['name']}'. Попробуйте снова.",
            reply_markup=admin_inline_keyboard())
    finally:
        if 'role_to_delete' in context.user_data:
            del context.user_data['role_to_delete']

    return ADMIN_PANEL


# ===== ФУНКЦИИ ДЛЯ РЕСТОВ =====


async def show_rests_menu(query: CallbackQuery,
                          context: ContextTypes.DEFAULT_TYPE):
    await query.edit_message_text(
        "🔗 <b>Управление рестами</b>\n\n"
        "Выберите действие:",
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("➕ Добавить рест", callback_data="add_rest"),
            InlineKeyboardButton("🗑 Удалить рест", callback_data="delete_rest")
        ], [InlineKeyboardButton("🔙 Назад", callback_data="back_to_admin")]]))
    return RESTS_MENU


async def handle_rests_menu(update: Update,
                            context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data

    if data == "add_rest":
        await query.edit_message_text(
            "➕ <b>Добавление реста</b>\n\n"
            "Введите имя роли, которая уходит в рест:",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🔙 Назад",
                                     callback_data="back_to_rests_menu")
            ]]))
        return ADD_REST_SELECT_ROLE

    elif data == "delete_rest":
        # Получаем роли, у которых есть рест
        roles_with_rest = execute_supabase_query(
            supabase.table("starrail_roles").select("*").not_.is_(
                "rest_period", "null").order("name"))

        if not roles_with_rest:
            await query.edit_message_text(
                "📭 Список рестов пуст.",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("🔙 Назад",
                                         callback_data="back_to_rests_menu")
                ]]))
            return RESTS_MENU

        text = "🗑 <b>Удаление реста</b>\n\n"
        text += "Выберите роль для удаления реста:\n\n"

        keyboard = []
        for role in roles_with_rest:
            keyboard.append([
                InlineKeyboardButton(f"{role['name']} ({role['rest_period']})",
                                     callback_data=f"delete_rest_{role['id']}")
            ])

        keyboard.append([
            InlineKeyboardButton("🔙 Назад", callback_data="back_to_rests_menu")
        ])

        await query.edit_message_text(
            text,
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup(keyboard))
        return CONFIRM_DELETE_REST

    elif data == "back_to_admin":
        await query.edit_message_text("🔐 Админ-панель:",
                                      reply_markup=admin_inline_keyboard())
        return ADMIN_PANEL
    elif data == "back_to_rests_menu":
        return await show_rests_menu(query, context)


async def add_rest_select_role(update: Update,
                               context: ContextTypes.DEFAULT_TYPE):
    if update.callback_query:
        query = update.callback_query
        await query.answer()
        return RESTS_MENU

    role_name = update.message.text

    # Проверяем существует ли роль
    role = execute_supabase_query(
        supabase.table("starrail_roles").select("*").eq("name", role_name))

    if not role:
        await update.message.reply_text(
            f"❌ Роль '{role_name}' не найдена.\n"
            "Введите имя роли ещё раз:",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("❌ Отмена",
                                     callback_data="back_to_rests_menu")
            ]]))
        return ADD_REST_SELECT_ROLE

    role = role[0]
    context.user_data['rest_role'] = role

    # Проверяем, нет ли уже реста для этой роли
    if role.get("rest_period"):
        await update.message.reply_text(
            f"⚠️ Для роли '{role_name}' уже установлен рест: {role['rest_period']}\n"
            "Хотите обновить дату? (введите новую дату или нажмите Отмена)",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("❌ Отмена",
                                     callback_data="back_to_rests_menu")
            ]]))

    await update.message.reply_text(
        f"Роль: <b>{role_name}</b>\n\n"
        "Введите период реста в формате:\n"
        "<code>дд.мм.гг-дд.мм.гг</code>\n\n"
        "Пример: <code>15.01.25-25.01.25</code>",
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("❌ Отмена",
                                 callback_data="back_to_rests_menu")
        ]]))

    return ADD_REST_DATE


async def add_rest_date(update: Update, context: ContextTypes.DEFAULT_TYPE):
    rest_period = update.message.text
    role = context.user_data.get('rest_role')

    if not role:
        await update.message.reply_text(
            "❌ Ошибка: роль не найдена в контексте. Начните заново.",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🔙 В меню рестов",
                                     callback_data="back_to_rests_menu")
            ]]))
        return RESTS_MENU

    try:
        # Обновляем рест для роли
        execute_supabase_query(
            supabase.table("starrail_roles").update({
                "rest_period": rest_period
            }).eq("id", role["id"]))

        await update.message.reply_text(
            f"✅ Рест для роли <b>{role['name']}</b> установлен!\n"
            f"Период: <code>{rest_period}</code>",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🔙 В меню рестов",
                                     callback_data="back_to_rests_menu")
            ]]))

    except Exception as e:
        logger.error(f"Ошибка добавления реста: {e}")
        await update.message.reply_text(
            f"❌ Ошибка при добавлении реста: {e}",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🔙 В меню рестов",
                                     callback_data="back_to_rests_menu")
            ]]))

    return RESTS_MENU


async def confirm_delete_rest(update: Update,
                              context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data == "back_to_rests_menu":
        return await show_rests_menu(query, context)

    # Получаем ID роли из callback_data
    if query.data.startswith("delete_rest_"):
        role_id = int(query.data.replace("delete_rest_", ""))

        # Получаем информацию о роли
        role = execute_supabase_query(
            supabase.table("starrail_roles").select("*").eq("id", role_id))

        if not role:
            await query.edit_message_text(
                "❌ Роль не найдена.",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("🔙 Назад",
                                         callback_data="back_to_rests_menu")
                ]]))
            return RESTS_MENU

        role = role[0]

        # Удаляем рест (очищаем поле rest_period)
        execute_supabase_query(
            supabase.table("starrail_roles").update({
                "rest_period": None
            }).eq("id", role["id"]))

        await query.edit_message_text(
            f"✅ Рест для роли <b>{role['name']}</b> удалён!",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🔙 В меню рестов",
                                     callback_data="back_to_rests_menu")
            ]]))

    return RESTS_MENU


async def back_to_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("🔐 Админ-панель:",
                                    reply_markup=admin_inline_keyboard())
    return ADMIN_PANEL


async def back_to_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Главное меню:", reply_markup=main_menu())
    return ConversationHandler.END


async def cancel_conversation(update: Update,
                              context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Действие отменено.",
        reply_markup=main_menu()
        if update.effective_chat.type == "private" else None)
    return ConversationHandler.END


# ===== ОБРАБОТКА УЧАСТНИКОВ =====
async def handle_participant_update(update: Update,
                                    context: ContextTypes.DEFAULT_TYPE):
    try:
        if update.chat_member:
            await process_chat_member_change(update.chat_member, context)
        elif update.message:
            if update.message.new_chat_members:
                for user in update.message.new_chat_members:
                    await process_new_member(user, update.message.chat,
                                             context)
            elif update.message.left_chat_member:
                await process_left_member(update.message.left_chat_member,
                                          update.message.chat, context)
    except Exception as e:
        logger.error(f"Ошибка обработки участника: {e}")


async def process_chat_member_change(chat_member: ChatMemberUpdated,
                                     context: ContextTypes.DEFAULT_TYPE):
    if chat_member.chat.id != CHAT_ID:
        return

    old = chat_member.old_chat_member
    new = chat_member.new_chat_member
    user = new.user

    if (new.status == ChatMemberStatus.MEMBER and old.status not in [
            ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR,
            ChatMemberStatus.OWNER
    ]):
        await process_new_member(user, chat_member.chat, context)
    elif (new.status in [ChatMemberStatus.LEFT, ChatMemberStatus.KICKED]
          and old.status in [
              ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR,
              ChatMemberStatus.OWNER
          ]):
        await process_left_member(user, chat_member.chat, context)


async def process_new_member(user: User, chat: Chat,
                             context: ContextTypes.DEFAULT_TYPE):
    if user.id == context.bot.id:
        return

    role = execute_supabase_query(
        supabase.table("starrail_roles").select("*").eq(
            "user_id", user.id).neq("status", "Свободен"))

    if role:
        role = role[0]
        execute_supabase_query(
            supabase.table("starrail_roles").update({
                "status":
                "Занята",
                "reserved_until":
                None,
                "waiting_since":
                None,
                "last_waiting_notified":
                None
            }).eq("id", role["id"]))

        await context.bot.send_message(
            chat_id=chat.id,
            text=
            f"✅ {user.mention_html()} подтвердил роль <b>{role['name']}</b>.",
            parse_mode=ParseMode.HTML)

        # Уведомление админов
        for recipient_id in NOTIFICATION_RECIPIENTS:
            if recipient_id:
                username = f"@{user.username}" if user.username else user.first_name
                await context.bot.send_message(
                    chat_id=recipient_id,
                    text=
                    f"🔔 Пользователь {username} вошёл в чат с ролью {role['name']}",
                    parse_mode=ParseMode.HTML)
    else:
        # Пользователь без брони - УДАЛЯЕМ!
        warning_text = f"🚨 Тревога! {user.mention_html()} ворвался без брони и был вышвырнут! Отец, вернись в чат {ADMIN_USERNAME}"

        # Удаляем пользователя из чата
        await remove_user_from_chat(context, user.id)

        await context.bot.send_message(chat_id=chat.id,
                                       text=warning_text,
                                       parse_mode=ParseMode.HTML)

        # Уведомляем админов
        for recipient_id in NOTIFICATION_RECIPIENTS:
            if recipient_id:
                await context.bot.send_message(
                    chat_id=recipient_id,
                    text=
                    f"🚨 Удалён неверифицированный участник: {user.mention_html()} (ID: {user.id})",
                    parse_mode=ParseMode.HTML)


async def process_left_member(user: User, chat: Chat,
                              context: ContextTypes.DEFAULT_TYPE):
    role = execute_supabase_query(
        supabase.table("starrail_roles").select("*").eq("user_id", user.id).eq(
            "status", "Занята"))

    if role:
        role = role[0]
        execute_supabase_query(
            supabase.table("starrail_roles").update({
                "status":
                "Бронь",
                "reserved_until":
                str(datetime.now() + timedelta(hours=24))
            }).eq("id", role["id"]))


async def handle_answers(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка всех сообщений в чате для ответов Клифа"""
    try:
        if update.effective_user.is_bot:
            return

        cliff_response = await handle_direct_mention(update, context)
        if cliff_response:
            await update.message.reply_text(cliff_response)
            return

    except Exception as e:
        logger.error(f"Ошибка обработки сообщения: {e}")


# ===== НАСТРОЙКА ОБРАБОТЧИКОВ =====
def setup_role_selection_conversation():
    return ConversationHandler(
        entry_points=[
            MessageHandler(filters.Regex("⋄┋ⲬⲞⳠⲨ ⲂⲤⲦⲨⲠⳘⲦЬ┋⋄"),
                           start_role_selection)
        ],
        states={
            SELECTING_CATEGORY:
            [MessageHandler(filters.TEXT & ~filters.COMMAND, select_category)],
            SELECTING_CHARACTER: [
                MessageHandler(filters.TEXT & ~filters.COMMAND,
                               select_character)
            ],
            ENTERING_SECRET_WORD: [
                MessageHandler(filters.TEXT & ~filters.COMMAND,
                               check_secret_word)
            ]
        },
        fallbacks=[CommandHandler('cancel', cancel_conversation)])


def setup_admin_conversation():
    return ConversationHandler(
        entry_points=[CommandHandler("admin", admin_command)],
        states={
            ADMIN_PANEL: [
                CallbackQueryHandler(admin_button_handler),
            ],
            SWAP_ROLES_FIRST: [
                MessageHandler(filters.TEXT & ~filters.COMMAND,
                               handle_swap_roles_first),
            ],
            SWAP_ROLES_SECOND: [
                MessageHandler(filters.TEXT & ~filters.COMMAND,
                               handle_swap_roles_second),
            ],
            FORCE_CHANGE_ROLE_SELECT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND,
                               handle_select_role_for_status),
            ],
            FORCE_CHANGE_ROLE_STATUS: [
                CallbackQueryHandler(admin_button_handler),
            ],
            FREE_ROLE_SELECT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND,
                               free_role_select),
            ],
            CHANGE_STATUS_SELECT_USER: [
                MessageHandler(filters.TEXT & ~filters.COMMAND,
                               change_status_select_user),
            ],
            CHANGE_STATUS_SELECT_ROLE: [
                CallbackQueryHandler(change_status_select_role,
                                     pattern="^select_role_|back_to_admin"),
            ],
            CHANGE_STATUS_CONFIRM: [
                CallbackQueryHandler(
                    confirm_status_change,
                    pattern="^confirm_status_change|back_to_admin"),
            ],
            ADD_ROLE_NAME: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, add_role_name),
            ],
            ADD_ROLE_CATEGORY: [
                MessageHandler(filters.TEXT & ~filters.COMMAND,
                               add_role_category),
            ],
            ADD_ROLE_CONFIRM: [
                CallbackQueryHandler(admin_button_handler),
            ],
            DELETE_ROLE_SELECT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND,
                               delete_role_select),
            ],
            CONFIRM_DELETE_ROLE: [
                CallbackQueryHandler(admin_button_handler),
            ],
            RESTS_MENU: [
                CallbackQueryHandler(handle_rests_menu),
            ],
            ADD_REST_SELECT_ROLE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND,
                               add_rest_select_role),
                CallbackQueryHandler(handle_rests_menu,
                                     pattern="^back_to_rests_menu$"),
            ],
            ADD_REST_DATE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, add_rest_date),
                CallbackQueryHandler(handle_rests_menu,
                                     pattern="^back_to_rests_menu$"),
            ],
            CONFIRM_DELETE_REST: [
                CallbackQueryHandler(
                    confirm_delete_rest,
                    pattern="^delete_rest_|back_to_rests_menu$"),
            ],
        },
        fallbacks=[
            CommandHandler("cancel", cancel_conversation),
            MessageHandler(filters.Regex("^🔙 Назад в меню$"), back_to_menu),
        ],
        allow_reentry=True,
        per_user=True,
    )


# ===== ЗАПУСК БОТА =====
def main():
    try:
        logger.info("🟢 Запуск бота...")
        telegram_app = (ApplicationBuilder().token(
            BOT_TOKEN).concurrent_updates(True).build())

        # Фоновые задачи
        telegram_app.job_queue.run_repeating(check_expired_bookings,
                                             interval=600,
                                             first=10)
        telegram_app.job_queue.run_repeating(check_waiting_users,
                                             interval=60,
                                             first=5)
        telegram_app.job_queue.run_repeating(check_expired_waiting,
                                             interval=300,
                                             first=15)

        # 1. Основные команды
        telegram_app.add_handler(CommandHandler("start", start))
        telegram_app.add_handler(CommandHandler("help", show_help))
        telegram_app.add_handler(
            CommandHandler("cancel_booking", cancel_booking))

        # 2. Обработчики кнопок
        telegram_app.add_handler(
            MessageHandler(filters.Regex(r"⋄┋ⲡⲣⲁⲃυⲗⲁ┋⋄"), show_rules))
        telegram_app.add_handler(
            MessageHandler(filters.Regex(r"⋄┋ⲣⲟⲗυ┋⋄"), show_roles))
        telegram_app.add_handler(
            MessageHandler(filters.Regex(r"⋄┋ⲣⲉⲯυⲙ ⲡⲣυⲉⲙⲁ ⳅⲁяⲃⲟⲕ┋⋄"),
                           show_regime))
        telegram_app.add_handler(
            MessageHandler(filters.Regex(r"⋄┋ⲡⲟⲙⲟⳃь┋⋄"), show_help))
        telegram_app.add_handler(
            MessageHandler(filters.Regex(r"⋄┋ⲏⲁⲱ ⲦⲓⲕⲦⲟⲕ┋⋄"), show_tiktok))
        telegram_app.add_handler(
            MessageHandler(filters.Regex(r"Роли нет в списке"),
                           handle_role_not_in_list))

        # 3. Диалоговые обработчики
        telegram_app.add_handler(setup_admin_conversation())
        telegram_app.add_handler(setup_role_selection_conversation())

        # 4. Обработчик подтверждения входа
        telegram_app.add_handler(
            CallbackQueryHandler(handle_entry_confirmation,
                                 pattern="^(confirm_entry_|cancel_entry_)"))

        # 5. Обработчики участников
        telegram_app.add_handler(ChatMemberHandler(handle_participant_update))
        telegram_app.add_handler(
            MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS,
                           handle_participant_update))
        telegram_app.add_handler(
            MessageHandler(filters.StatusUpdate.LEFT_CHAT_MEMBER,
                           handle_participant_update))

        # 6. Обработчик ответов (должен быть последним)
        telegram_app.add_handler(
            MessageHandler(
                filters.TEXT & ~filters.COMMAND & filters.ChatType.GROUPS,
                handle_answers,
            ))

        logger.info("🟢 Бот запущен")
        telegram_app.run_polling()
    except Exception as e:
        logger.critical(f"🔴 Критическая ошибка: {e}")
        raise


if __name__ == '__main__':
    main()
