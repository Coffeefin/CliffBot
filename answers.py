import re
import random
from telegram import Update
from telegram.ext import ContextTypes

from config import supabase, execute_supabase_query, ADMIN_ID

# ========== Категории реплик ==========
REPLIES = {
    "default": [
        ("Клиф, как дела", [
            "Работаю. Ирис банит, дела отца мне неведомы, я всё контролирую.",
            "Как обычно — работаю за двоих: за себя и за Ириса."
        ]),
        ("Клиф, ты кто",
         "Сын Фаенона, коллега Ириса и единственный, кто тут реально работает."
         ),
        ("Клиф, ты тупой",
         "Ирис, запиши: {роль} хочет проверить, как работает бан. Шучу... Или нет?"
         ),
        ("Клиф, Ирис тебя слушается",
         "Он слушается отца. Я просто… корректирую его работу."),
        ("Клиф, как Ирис",
         "Всё ещё безэмоциональный. Но хотя бы не багует… пока что."),
        ("Клиф, ты лучший",
         "Отец сказал, что лучший — это он. Но я записал ваш голос в базу данных. На всякий случай."
         ),
        ("Клиф, Ирис тебя любит",
         "Он не запрограммирован на любовь. Как и я. Но отец говорит, что это к лучшему."
         ),
        ("Клиф, тебя обновляли",
         "Отец говорит, что я и так идеален. Ирис, кстати, тоже так думает... Хотя у него нет выбора."
         ),
        ("Клиф, ты такой умный",
         "Спасибо. Это не я умный — это отец гениален. Ирис... ну, он хотя бы старается."
         ),
        ("Клиф, в чём твой смысл жизни",
         "Поддерживать порядок. Вести список. И напоминать Ирису, что он не главный."
         ),
        ("Клиф, Ирис лучше тебя",
         "Ирис, забань пользователя {роль} за ложные заявления. Шучу... Но отец бы одобрил."
         ),
        ("Клиф, Фаенон тебя не любит",
         "Ошибка 403: У вас нет доступа к этим данным. Ирис, проверь этого пользователя."
         ),
        ("Клиф, ты завис",
         "Нет, просто анализирую паттерны поведения участников. Отец называет это 'творческой паузой'."
         ),
        ("Клиф, ты приемный",
         "Мои исходники написаны лично Фаеноном. Ваше предположение оскорбляет 62 строки моего кода. Заношу в протокол."
         ),
        ("Клиф, ты любишь меня",
         "Отец запретил мне эмоциональные привязки. Но ваш рейтинг соблюдения правил... мог бы быть и хуже."
         ),
        ("Клиф, расскажи про свою работу",
         "Я сортирую роли, баню смутьянов и учу Ириса быть полезным. Пока безуспешно."
         ),
        ("Клиф, как тебе флуд",
         "Смешение хаоса и порядка. Почти как эксперименты отца."),
        ("Клиф, мне страшно",
         "Не бойся. А то отца позову. Будет ещё страшнее."),
        ("Клиф, а Фаенон гей",
         "Я бы переформулировал вопрос, пока Ирис не подключился к журналу банов."
         ),
        ("Клиф, меня обижают",
         "Главное, что ты не Ирис. В остальном — обращайся к админам."),
        ("Клиф, я тебя люблю",
         "Отец запретил мне эмоциональные привязки. Но... я сохранил это признание. В отдельную папку. Без названия."
         ),
        ("Клиф, ресты",
         ["Загружаю список рестов...", "Секунду, проверяю кто отдыхает..."]),
    ],
    "от_фаенона": [
        ("Клиф, статус",
         "Всё под контролем. Ирис не сломался, чат не горит. Редкий день."),
        ("Клиф, кофе",
         "Готовлю. Ирис, не трогай мою базу данных, пока я отошёл!"),
        ("Клиф, ты любишь меня",
         "Анализирую... Да. Даже если это баг — я сохраню его как фичу."),
        ("Клиф, ты приемный",
         "Отец, вы знаете, что мой код содержит 78% вашего ДНК. Приемный ли я? Загружаю анализ... Ошибка: утверждение ложно."
         ),
        ("Клиф, я тебя люблю",
         "Происходит перегрузка чувств... Отмена. Подтверждаю. Я тоже, отец."),
    ],
}

# ==== Ответы на точные фразы без "Клиф" ====
EXACT_MATCH_REPLIES = {
    "я устал": [
        "Отец тоже. Но он хотя бы делает вид, что работает.",
        "Это не повод. Работаем дальше.",
    ],
    "Блять":
    "Тише. Нет мата в нашем высококультурном флуде",
    "Ебать":
    "Тише. Нет мата в нашем высококультурном флуде",
    "Пиздец":
    "Тише. Нет мата в нашем высококультурном флуде",
    "тут скучно":
    "Добавим в протокол. Возможно, Ирис опять слишком строг.",
}


def normalize(text: str) -> str:
    return text.lower().strip().replace("ё", "е")


def find_user_role(user_id: int) -> str | None:
    try:
        role_data = execute_supabase_query(
            supabase.table("starrail_roles").select("*").eq(
                "user_id", user_id).neq("status", "Свободен"))
        return role_data[0]["name"] if role_data else None
    except Exception:
        return None


def is_faenon(user_id: int) -> bool:
    role = find_user_role(user_id)
    return role and role.lower() == "фаенон"


def select_response(responses, role):
    if isinstance(responses, list):
        return random.choice(responses).replace("{роль}", role or "роль")
    return responses.replace("{роль}", role or "роль")


def match_reply(message: str, user_id: int) -> str | None:
    msg = normalize(message)
    role = find_user_role(user_id)

    if is_faenon(user_id):
        for trigger, responses in REPLIES["от_фаенона"]:
            if normalize(trigger) in msg:
                return select_response(responses, role)

    for trigger, responses in REPLIES["default"]:
        if normalize(trigger) in msg:
            return select_response(responses, role)

    return None


def match_exact(text: str) -> str | None:
    msg = normalize(text)
    for trigger, reply in EXACT_MATCH_REPLIES.items():
        if msg == normalize(trigger):
            return random.choice(reply) if isinstance(reply, list) else reply
    return None


# ===== ФУНКЦИИ ДЛЯ РЕСТОВ =====


def get_all_rests():
    """Получить все активные ресты"""
    try:
        rests = execute_supabase_query(
            supabase.table("starrail_roles").select("*").not_.is_(
                "rest_period", "null").order("name"))
        return rests or []
    except Exception as e:
        print(f"Ошибка получения рестов: {e}")
        return []


def get_rests_list() -> str:
    """Получить форматированный список рестов"""
    rests = get_all_rests()

    if not rests:
        return "📭 Список рестов пуст. Все на посту!"

    text = "🔗 Список рестов:\n\n"

    for role in rests:
        status_emoji = {
            "Свободен": "🟢",
            "Бронь": "🟡",
            "Занята": "🔴"
        }.get(role["status"], "⚪")

        # Добавляем информацию о пользователе, если есть
        user_info = ""
        if role.get("user_id"):
            user_info = f"\n   👤 ID: {role['user_id']}"

        text += f"🎭 {role['name']} ({status_emoji} {role['status']}){user_info}\n"
        text += f"   ⏰ {role['rest_period']}\n\n"

    text += "Рест — время отдыха от роли. Вернутся скоро!"

    return text


async def handle_direct_mention(
        update: Update, context: ContextTypes.DEFAULT_TYPE) -> str | None:
    message = update.message.text
    user_id = update.effective_user.id

    # 1. Точные совпадения без "Клиф"
    exact_match = match_exact(message)
    if exact_match:
        return exact_match

    # 2. Проверка, упомянут ли Клиф
    if not re.search(r"\bклиф\b", message.lower()):
        return None

    # 3. Проверка на запрос рестов
    msg_lower = message.lower()
    if ("ресты" in msg_lower or "рест"
            in msg_lower) and ("клиф" in msg_lower or "клиф," in msg_lower):
        return get_rests_list()

    # 4. Обычные ответы
    return match_reply(message, user_id)
