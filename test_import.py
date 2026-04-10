try:
    from telegram import Update
    print("✅ Импорт telegram успешен")
except ImportError as e:
    print(f"❌ Ошибка импорта telegram: {e}")

try:
    import telegram
    print(f"✅ Версия telegram: {telegram.__version__}")
except ImportError as e:
    print(f"❌ Ошибка импорта telegram: {e}")
