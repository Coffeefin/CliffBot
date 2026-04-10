import os
from supabase import create_client
from dotenv import load_dotenv

# Загружаем переменные окружения
load_dotenv()

SUPABASE_URL = os.getenv('SUPABASE_URL')
SUPABASE_KEY = os.getenv('SUPABASE_KEY')
ADMIN_ID = int(os.getenv('ADMIN_ID'))

# Инициализируем Supabase только если переменные существуют
if SUPABASE_URL and SUPABASE_KEY:
    supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
else:
    supabase = None
    print("⚠️ Supabase не инициализирован. Проверьте переменные окружения.")


def execute_supabase_query(query):
    """Безопасное выполнение запросов к Supabase"""
    try:
        if supabase is None:
            print("❌ Supabase не инициализирован")
            return None

        response = query.execute()
        return response.data if hasattr(response, 'data') else None
    except Exception as e:
        print(f"Supabase error: {e}")
        return None


def get_all_rests():
    """Получить все активные ресты"""
    try:
        if supabase is None:
            print("❌ Supabase не инициализирован")
            return []

        response = supabase.table("starrail_roles").select("*")\
            .not_.is_("rest_period", "null")\
            .order("name")\
            .execute()
        return response.data if hasattr(response, 'data') else []
    except Exception as e:
        print(f"Supabase error (rests): {e}")
        return []
