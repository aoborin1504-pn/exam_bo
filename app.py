import os
import threading
import asyncio
from flask import Flask
from bot import dp, bot, db

app = Flask(__name__)

@app.route('/')
def health():
    return "Bot is running", 200

def run_flask():
    # Запускаем Flask в фоновом потоке, чтобы Render видел "живой" сайт
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port, use_reloader=False)

if __name__ == "__main__":
    # 1. Инициализируем базу данных
    db.init_db()
    
    # 2. Запускаем Flask в отдельном потоке
    threading.Thread(target=run_flask, daemon=True).start()
    
    # 3. Запускаем Telegram-бота в главном потоке
    asyncio.run(dp.start_polling(bot))
