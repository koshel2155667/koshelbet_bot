import logging
import random
import time
import sqlite3
import threading
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional, Any

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes

# ========== НАСТРОЙКИ ==========
TOKEN = "8307541675:AAG5pt1ig8PouMJTy9DPhtnMF8JZI675BMU"  # Замените на реальный токен
ADMIN_IDS = [1205576607]   # Замените на ваш Telegram ID

# Экономика
CURRENCY = "🏒 Шайбочки"
START_BALANCE = 1000
BONUS_INTERVAL = 7200  # 2 часа в секундах
BONUS_MIN = 500
BONUS_MAX = 5000
FREEBET_CHANCE = 0.1

# Колесо удачи (24 часа)
WHEEL_INTERVAL = 86400
WHEEL_PRIZES = [
    (100, CURRENCY),
    (500, CURRENCY),
    (1000, CURRENCY),
    (5000, CURRENCY),
    (10000, CURRENCY),
    ("FREEBET", None),
    ("VIP24H", None)
]

# Реферальная система
REFERRAL_BONUS_HOST = 1000
REFERRAL_BONUS_FRIEND = 500

# VIP уровни
VIP_LEVELS = [
    {"name": "🥉 Новичок", "min_turnover": 0, "bonus_percent": 0, "freebet": 0},
    {"name": "🥈 Профи", "min_turnover": 10000, "bonus_percent": 10, "freebet": 0},
    {"name": "🥇 Легенда", "min_turnover": 50000, "bonus_percent": 20, "freebet": 0},
    {"name": "👑 Магнат", "min_turnover": 150000, "bonus_percent": 30, "freebet": 500}
]

# Фрибеты
FREEBET_AMOUNTS = [300, 500, 1000, 3000, 5000, 10000]

# Достижения
ACHIEVEMENTS = {
    "first_bet": {"name": "Первая ставка", "reward": 500, "target": 1},
    "first_win": {"name": "Первая победа", "reward": 1000, "target": 1},
    "10_wins": {"name": "10 побед", "reward": 3000, "target": 10},
    "50_wins": {"name": "50 побед", "reward": 10000, "target": 50},
    "invite_10": {"name": "Пригласить 10 друзей", "reward": "VIP7", "target": 10}
}

# Квесты
DAILY_QUESTS = [
    {"id": "daily_bets_3", "name": "Сделать 3 ставки", "target": 3, "reward": 500},
    {"id": "daily_win_1", "name": "Выиграть 1 ставку", "target": 1, "reward": 500},
    {"id": "daily_bonus", "name": "Получить бонус", "target": 1, "reward": 500}
]

WEEKLY_QUESTS = [
    {"id": "weekly_bets_20", "name": "Сделать 20 ставок", "target": 20, "reward": 2000},
    {"id": "weekly_wins_10", "name": "Выиграть 10 ставок", "target": 10, "reward": 2000},
    {"id": "weekly_invite", "name": "Пригласить друга", "target": 1, "reward": 2000}
]

PERMANENT_QUESTS = [
    {"id": "perm_bets_10", "name": "10 ставок", "target": 10, "reward": 1000},
    {"id": "perm_bets_50", "name": "50 ставок", "target": 50, "reward": 3000},
    {"id": "perm_bets_100", "name": "100 ставок", "target": 100, "reward": 5000},
    {"id": "perm_wins_100", "name": "100 побед", "target": 100, "reward": 10000}
]

# Команды (список из 30 реальных команд КХЛ)
TEAMS = [
    "Автомобилист", "Ак Барс", "Авангард", "Адмирал", "Амур",
    "Барыс", "Витязь", "Динамо Мск", "Динамо Мн", "Динамо Р",
    "Локомотив", "Металлург", "Нефтехимик", "Салават Юлаев",
    "Северсталь", "Сибирь", "СКА", "Спартак", "Торпедо",
    "Трактор", "ЦСКА", "Сочи", "Куньлунь", "Лада",
    "Химик", "Югра", "Ермак", "Сарыарка", "Торос", "Рубин"
]

# ========== БАЗА ДАННЫХ ==========
class Database:
    def __init__(self, db_path="hockey_bet.db"):
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.cursor = self.conn.cursor()
        self.lock = threading.Lock()
        self._create_tables()
    
    def _create_tables(self):
        with self.lock:
            # Пользователи
            self.cursor.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT,
                    first_name TEXT,
                    last_name TEXT,
                    balance INTEGER DEFAULT 1000,
                    turnover INTEGER DEFAULT 0,
                    wins INTEGER DEFAULT 0,
                    losses INTEGER DEFAULT 0,
                    bets_count INTEGER DEFAULT 0,
                    vip_level TEXT DEFAULT '🥉 Новичок',
                    vip_bonus INTEGER DEFAULT 0,
                    last_bonus_time INTEGER DEFAULT 0,
                    last_wheel_time INTEGER DEFAULT 0,
                    referrer_id INTEGER DEFAULT NULL,
                    referral_count INTEGER DEFAULT 0,
                    is_banned INTEGER DEFAULT 0,
                    registered_at INTEGER DEFAULT 0,
                    daily_quest_reset INTEGER DEFAULT 0,
                    weekly_quest_reset INTEGER DEFAULT 0
                )
            """)
            
            # Фрибеты
            self.cursor.execute("""
                CREATE TABLE IF NOT EXISTS freebets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    amount INTEGER,
                    used INTEGER DEFAULT 0,
                    created_at INTEGER DEFAULT 0,
                    expires_at INTEGER DEFAULT 0
                )
            """)
            
            # Матчи
            self.cursor.execute("""
                CREATE TABLE IF NOT EXISTS matches (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    team1 TEXT,
                    team2 TEXT,
                    odds_p1 REAL DEFAULT 1.9,
                    odds_p2 REAL DEFAULT 1.9,
                    odds_tb REAL DEFAULT 1.9,
                    odds_tm REAL DEFAULT 1.9,
                    odds_ob REAL DEFAULT 1.9,
                    status TEXT DEFAULT 'active',
                    result TEXT DEFAULT NULL,
                    created_at INTEGER DEFAULT 0,
                    finished_at INTEGER DEFAULT NULL
                )
            """)
            
            # Ставки
            self.cursor.execute("""
                CREATE TABLE IF NOT EXISTS bets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    match_id INTEGER,
                    bet_type TEXT,
                    bet_choice TEXT,
                    amount INTEGER,
                    odds REAL,
                    potential_win INTEGER,
                    status TEXT DEFAULT 'pending',
                    result TEXT DEFAULT NULL,
                    created_at INTEGER DEFAULT 0,
                    settled_at INTEGER DEFAULT NULL,
                    used_freebet INTEGER DEFAULT 0
                )
            """)
            
            # Промокоды
            self.cursor.execute("""
                CREATE TABLE IF NOT EXISTS promocodes (
                    code TEXT PRIMARY KEY,
                    reward_type TEXT,
                    reward_value TEXT,
                    max_uses INTEGER DEFAULT 1,
                    used_count INTEGER DEFAULT 0,
                    is_active INTEGER DEFAULT 1,
                    created_by INTEGER DEFAULT 0,
                    created_at INTEGER DEFAULT 0
                )
            """)
            
            # Админ логи
            self.cursor.execute("""
                CREATE TABLE IF NOT EXISTS admin_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    admin_id INTEGER,
                    action TEXT,
                    target_id INTEGER,
                    details TEXT,
                    timestamp INTEGER DEFAULT 0
                )
            """)
            
            # Достижения
            self.cursor.execute("""
                CREATE TABLE IF NOT EXISTS achievements (
                    user_id INTEGER,
                    achievement_id TEXT,
                    progress INTEGER DEFAULT 0,
                    completed INTEGER DEFAULT 0,
                    completed_at INTEGER DEFAULT 0,
                    PRIMARY KEY (user_id, achievement_id)
                )
            """)
            
            # Квесты
            self.cursor.execute("""
                CREATE TABLE IF NOT EXISTS quests (
                    user_id INTEGER,
                    quest_id TEXT,
                    progress INTEGER DEFAULT 0,
                    completed INTEGER DEFAULT 0,
                    completed_at INTEGER DEFAULT 0,
                    last_reset INTEGER DEFAULT 0,
                    PRIMARY KEY (user_id, quest_id)
                )
            """)
            
            self.conn.commit()
    
    def execute(self, query, params=()):
        with self.lock:
            self.cursor.execute(query, params)
            self.conn.commit()
            return self.cursor
    
    def fetchone(self, query, params=()):
        with self.lock:
            self.cursor.execute(query, params)
            return self.cursor.fetchone()
    
    def fetchall(self, query, params=()):
        with self.lock:
            self.cursor.execute(query, params)
            return self.cursor.fetchall()

# ========== УТИЛИТЫ ==========
def format_balance(amount):
    return f"{amount:,} {CURRENCY}"

def get_vip_level(turnover):
    for level in reversed(VIP_LEVELS):
        if turnover >= level["min_turnover"]:
            return level
    return VIP_LEVELS[0]

def generate_match_keyboard(match_id, match_data):
    """Генерация клавиатуры для ставок на матч"""
    keyboard = [
        [InlineKeyboardButton(f"П1 ({match_data[3]})", callback_data=f"bet_{match_id}_p1")],
        [InlineKeyboardButton(f"П2 ({match_data[4]})", callback_data=f"bet_{match_id}_p2")],
        [InlineKeyboardButton(f"ТБ ({match_data[5]})", callback_data=f"bet_{match_id}_tb")],
        [InlineKeyboardButton(f"ТМ ({match_data[6]})", callback_data=f"bet_{match_id}_tm")],
        [InlineKeyboardButton(f"Обе забьют ({match_data[7]})", callback_data=f"bet_{match_id}_ob")],
        [InlineKeyboardButton("❌ Отмена", callback_data="cancel_bet")]
    ]
    return InlineKeyboardMarkup(keyboard)

def format_match_text(match):
    return f"🏒 {match[1]} vs {match[2]}\nКф: П1 {match[3]}, П2 {match[4]}, ТБ {match[5]}, ТМ {match[6]}, ОЗ {match[7]}"

# ========== ОБРАБОТЧИКИ ==========
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    args = context.args
    
    db = Database()
    
    # Проверяем существование пользователя
    existing = db.fetchone("SELECT user_id FROM users WHERE user_id = ?", (user.id,))
    
    if not existing:
        referrer_id = None
        if args and args[0].isdigit():
            referrer_id = int(args[0])
            if referrer_id == user.id:
                referrer_id = None
        
        db.execute("""
            INSERT INTO users 
            (user_id, username, first_name, last_name, balance, registered_at, referrer_id)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (user.id, user.username, user.first_name, user.last_name, 
              START_BALANCE, int(time.time()), referrer_id))
        
        # Реферальные бонусы
        if referrer_id:
            db.execute("UPDATE users SET balance = balance + ?, referral_count = referral_count + 1 WHERE user_id = ?",
                      (REFERRAL_BONUS_HOST, referrer_id))
            db.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?",
                      (REFERRAL_BONUS_FRIEND, user.id))
        
        # Инициализация квестов и достижений
        for q in DAILY_QUESTS + WEEKLY_QUESTS + PERMANENT_QUESTS:
            db.execute("INSERT OR IGNORE INTO quests (user_id, quest_id) VALUES (?, ?)", (user.id, q["id"]))
        
        for a in ACHIEVEMENTS.keys():
            db.execute("INSERT OR IGNORE INTO achievements (user_id, achievement_id) VALUES (?, ?)", (user.id, a))
    
    await update.message.reply_text(
        f"🏒 Добро пожаловать в Hockey Bet!\n\n"
        f"Ваш баланс: {format_balance(START_BALANCE)}\n"
        f"Используйте /menu для навигации.\n\n"
        f"🎁 /bonus - бонус каждые 2 часа\n"
        f"🎰 /wheel - колесо удачи\n"
        f"🏒 /matches - активные матчи\n"
        f"👤 /profile - ваш профиль\n"
        f"🏆 /top - топ игроков\n"
        f"📊 /stats - ваша статистика\n"
        f"🎯 /quests - квесты\n"
        f"🏅 /achievements - достижения"
    )

async def menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [InlineKeyboardButton("🏒 Матчи", callback_data="matches")],
        [InlineKeyboardButton("🎰 Колесо удачи", callback_data="wheel")],
        [InlineKeyboardButton("🎁 Бонус", callback_data="bonus")],
        [InlineKeyboardButton("👤 Профиль", callback_data="profile")],
        [InlineKeyboardButton("🏆 Топ игроков", callback_data="top")],
        [InlineKeyboardButton("📊 Моя статистика", callback_data="stats")],
        [InlineKeyboardButton("🎯 Квесты", callback_data="quests")],
        [InlineKeyboardButton("🏅 Достижения", callback_data="achievements")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("🏒 Меню Hockey Bet", reply_markup=reply_markup)

async def bonus(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    db = Database()
    
    user = db.fetchone("SELECT last_bonus_time, balance FROM users WHERE user_id = ?", (user_id,))
    if not user:
        await update.message.reply_text("❌ Вы не зарегистрированы. Напишите /start")
        return
    
    last_bonus_time, balance = user
    current_time = int(time.time())
    
    if current_time - last_bonus_time < BONUS_INTERVAL:
        remaining = BONUS_INTERVAL - (current_time - last_bonus_time)
        hours = remaining // 3600
        minutes = (remaining % 3600) // 60
        await update.message.reply_text(
            f"⏳ Бонус еще не доступен.\n"
            f"Осталось: {hours}ч {minutes}м"
        )
        return
    
    # Выдача бонуса
    bonus_amount = random.randint(BONUS_MIN, BONUS_MAX)
    freebet = False
    freebet_amount = 0
    
    # VIP бонус
    vip = db.fetchone("SELECT vip_bonus FROM users WHERE user_id = ?", (user_id,))
    if vip and vip[0] > 0:
        bonus_amount += int(bonus_amount * vip[0] / 100)
    
    db.execute("UPDATE users SET balance = balance + ?, last_bonus_time = ? WHERE user_id = ?",
               (bonus_amount, current_time, user_id))
    
    # Шанс на фрибет
    if random.random() < FREEBET_CHANCE:
        freebet_amount = random.choice(FREEBET_AMOUNTS)
        expires_at = current_time + 7 * 86400  # 7 дней
        db.execute("INSERT INTO freebets (user_id, amount, created_at, expires_at) VALUES (?, ?, ?, ?)",
                   (user_id, freebet_amount, current_time, expires_at))
        freebet = True
    
    # Обновление квеста "Получить бонус"
    db.execute("UPDATE quests SET progress = progress + 1 WHERE user_id = ? AND quest_id = 'daily_bonus' AND completed = 0",
               (user_id,))
    
    msg = f"🎁 Вы получили бонус: {format_balance(bonus_amount)}!"
    if freebet:
        msg += f"\n🎟️ И фрибет на {format_balance(freebet_amount)}!"
    
    await update.message.reply_text(msg)

async def wheel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    db = Database()
    
    user = db.fetchone("SELECT last_wheel_time FROM users WHERE user_id = ?", (user_id,))
    if not user:
        await update.message.reply_text("❌ Вы не зарегистрированы. Напишите /start")
        return
    
    last_wheel_time = user[0]
    current_time = int(time.time())
    
    if current_time - last_wheel_time < WHEEL_INTERVAL:
        remaining = WHEEL_INTERVAL - (current_time - last_wheel_time)
        hours = remaining // 3600
        minutes = (remaining % 3600) // 60
        await update.message.reply_text(
            f"⏳ Колесо удачи еще не доступно.\n"
            f"Осталось: {hours}ч {minutes}м"
        )
        return
    
    # Выбор приза
    prize = random.choice(WHEEL_PRIZES)
    result_msg = ""
    
    if isinstance(prize[0], int):
        amount = prize[0]
        db.execute("UPDATE users SET balance = balance + ?, last_wheel_time = ? WHERE user_id = ?",
                   (amount, current_time, user_id))
        result_msg = f"🎰 Вы выиграли {format_balance(amount)}!"
    elif prize[0] == "FREEBET":
        freebet_amount = random.choice(FREEBET_AMOUNTS)
        expires_at = current_time + 7 * 86400
        db.execute("INSERT INTO freebets (user_id, amount, created_at, expires_at) VALUES (?, ?, ?, ?)",
                   (user_id, freebet_amount, current_time, expires_at))
        db.execute("UPDATE users SET last_wheel_time = ? WHERE user_id = ?", (current_time, user_id))
        result_msg = f"🎟️ Вы выиграли фрибет на {format_balance(freebet_amount)}!"
    elif prize[0] == "VIP24H":
        # На 24 часа даем VIP статус "Магнат"
        db.execute("UPDATE users SET vip_level = '👑 Магнат', vip_bonus = 30, last_wheel_time = ? WHERE user_id = ?",
                   (current_time, user_id))
        result_msg = "👑 Вы выиграли VIP статус 'Магнат' на 24 часа!"
    
    await update.message.reply_text(result_msg)

async def matches(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db = Database()
    matches = db.fetchall("SELECT id, team1, team2, odds_p1, odds_p2, odds_tb, odds_tm, odds_ob FROM matches WHERE status = 'active'")
    
    if not matches:
        await update.message.reply_text("❌ Активных матчей нет. Зайдите позже.")
        return
    
    keyboard = []
    for m in matches:
        keyboard.append([InlineKeyboardButton(f"🏒 {m[1]} vs {m[2]}", callback_data=f"match_{m[0]}")])
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("🏒 Выберите матч для ставки:", reply_markup=reply_markup)

async def match_detail(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    match_id = int(query.data.split("_")[1])
    db = Database()
    
    match = db.fetchone("SELECT id, team1, team2, odds_p1, odds_p2, odds_tb, odds_tm, odds_ob FROM matches WHERE id = ?", (match_id,))
    if not match:
        await query.edit_message_text("❌ Матч не найден")
        return
    
    text = f"🏒 {match[1]} vs {match[2]}\n\n"
    text += f"П1: {match[3]} | П2: {match[4]}\n"
    text += f"ТБ: {match[5]} | ТМ: {match[6]}\n"
    text += f"Обе забьют: {match[7]}\n\n"
    text += "Выберите тип ставки:"
    
    keyboard = [
        [InlineKeyboardButton(f"П1 ({match[3]})", callback_data=f"bet_{match_id}_p1")],
        [InlineKeyboardButton(f"П2 ({match[4]})", callback_data=f"bet_{match_id}_p2")],
        [InlineKeyboardButton(f"ТБ ({match[5]})", callback_data=f"bet_{match_id}_tb")],
        [InlineKeyboardButton(f"ТМ ({match[6]})", callback_data=f"bet_{match_id}_tm")],
        [InlineKeyboardButton(f"Обе забьют ({match[7]})", callback_data=f"bet_{match_id}_ob")],
        [InlineKeyboardButton("🔙 Назад", callback_data="matches")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text(text, reply_markup=reply_markup)

async def place_bet(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    data = query.data.split("_")
    match_id = int(data[1])
    bet_choice = data[2]
    
    db = Database()
    user_id = update.effective_user.id
    
    # Получаем информацию о матче
    match = db.fetchone("SELECT team1, team2, odds_p1, odds_p2, odds_tb, odds_tm, odds_ob FROM matches WHERE id = ?", (match_id,))
    if not match:
        await query.edit_message_text("❌ Матч не найден")
        return
    
    # Определяем коэффициент и тип ставки
    odds_map = {
        "p1": (match[2], "П1"),
        "p2": (match[3], "П2"),
        "tb": (match[4], "ТБ"),
        "tm": (match[5], "ТМ"),
        "ob": (match[6], "Обе забьют")
    }
    
    if bet_choice not in odds_map:
        await query.edit_message_text("❌ Неверный тип ставки")
        return
    
    odds, bet_type = odds_map[bet_choice]
    
    # Запрашиваем сумму ставки
    await query.edit_message_text(
        f"🏒 {match[0]} vs {match[1]}\n"
        f"Ставка: {bet_type} (кф {odds})\n\n"
        f"Введите сумму ставки (число):"
    )
    
    # Сохраняем в контексте
    context.user_data["bet_data"] = {
        "match_id": match_id,
        "bet_choice": bet_choice,
        "bet_type": bet_type,
        "odds": odds
    }

async def handle_bet_amount(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    text = update.message.text.strip()
    
    if "bet_data" not in context.user_data:
        await update.message.reply_text("❌ Сначала выберите ставку через /matches")
        return
    
    try:
        amount = int(text)
        if amount <= 0:
            raise ValueError
    except:
        await update.message.reply_text("❌ Введите положительное число")
        return
    
    bet_data = context.user_data["bet_data"]
    match_id = bet_data["match_id"]
    bet_choice = bet_data["bet_choice"]
    bet_type = bet_data["bet_type"]
    odds = bet_data["odds"]
    
    db = Database()
    
    # Проверяем баланс и наличие фрибетов
    user = db.fetchone("SELECT balance FROM users WHERE user_id = ?", (user_id,))
    if not user:
        await update.message.reply_text("❌ Вы не зарегистрированы")
        return
    
    balance = user[0]
    
    # Проверяем наличие бесплатного фрибета
    freebet = db.fetchone("SELECT id, amount FROM freebets WHERE user_id = ? AND used = 0 AND expires_at > ? LIMIT 1", 
                          (user_id, int(time.time())))
    
    use_freebet = False
    if freebet and amount <= freebet[1]:
        use_freebet = True
        freebet_id = freebet[0]
        actual_amount = freebet[1]
    elif amount > balance:
        await update.message.reply_text(f"❌ Недостаточно средств. Ваш баланс: {format_balance(balance)}")
        return
    else:
        actual_amount = amount
    
    # Расчет потенциального выигрыша
    potential_win = int(actual_amount * odds)
    
    # Создаем ставку
    current_time = int(time.time())
    db.execute("""
        INSERT INTO bets (user_id, match_id, bet_type, bet_choice, amount, odds, potential_win, created_at, used_freebet)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (user_id, match_id, bet_type, bet_choice, actual_amount, odds, potential_win, current_time, 1 if use_freebet else 0))
    
    # Обновляем баланс
    if use_freebet:
        db.execute("UPDATE freebets SET used = 1 WHERE id = ?", (freebet_id,))
    else:
        db.execute("UPDATE users SET balance = balance - ? WHERE user_id = ?", (amount, user_id))
    
    # Обновляем оборот
    db.execute("UPDATE users SET turnover = turnover + ? WHERE user_id = ?", (actual_amount, user_id))
    
    # Обновляем статистику ставок
    db.execute("UPDATE users SET bets_count = bets_count + 1 WHERE user_id = ?", (user_id,))
    
    # Обновление квестов
    # Ежедневные: сделать 3 ставки
    db.execute("UPDATE quests SET progress = progress + 1 WHERE user_id = ? AND quest_id = 'daily_bets_3' AND completed = 0",
               (user_id,))
    # Еженедельные: сделать 20 ставок
    db.execute("UPDATE quests SET progress = progress + 1 WHERE user_id = ? AND quest_id = 'weekly_bets_20' AND completed = 0",
               (user_id,))
    # Постоянные: ставки
    for qid in ["perm_bets_10", "perm_bets_50", "perm_bets_100"]:
        db.execute("UPDATE quests SET progress = progress + 1 WHERE user_id = ? AND quest_id = ? AND completed = 0",
                   (user_id, qid))
    
    # Проверка достижений
    db.execute("UPDATE achievements SET progress = progress + 1 WHERE user_id = ? AND achievement_id = 'first_bet' AND completed = 0",
               (user_id,))
    db.execute("UPDATE achievements SET progress = 1 WHERE user_id = ? AND achievement_id = 'first_bet' AND completed = 0",
               (user_id,))
    
    # Проверка завершения квестов
    check_quest_completion(user_id, db)
    check_achievement_completion(user_id, db)
    
    # Обновление VIP статуса
    turnover = db.fetchone("SELECT turnover FROM users WHERE user_id = ?", (user_id,))[0]
    vip = get_vip_level(turnover)
    db.execute("UPDATE users SET vip_level = ?, vip_bonus = ? WHERE user_id = ?",
               (vip["name"], vip["bonus_percent"], user_id))
    
    del context.user_data["bet_data"]
    
    await update.message.reply_text(
        f"✅ Ставка принята!\n\n"
        f"Матч: {db.fetchone('SELECT team1, team2 FROM matches WHERE id = ?', (match_id,))[0]} vs {db.fetchone('SELECT team1, team2 FROM matches WHERE id = ?', (match_id,))[1]}\n"
        f"Ставка: {bet_type} (кф {odds})\n"
        f"Сумма: {format_balance(actual_amount)} {'(фрибет)' if use_freebet else ''}\n"
        f"Потенциальный выигрыш: {format_balance(potential_win)}"
    )

def check_quest_completion(user_id, db):
    """Проверка и награждение за квесты"""
    # Ежедневные
    for q in DAILY_QUESTS:
        quest = db.fetchone("SELECT progress, completed FROM quests WHERE user_id = ? AND quest_id = ?", 
                           (user_id, q["id"]))
        if quest and quest[1] == 0 and quest[0] >= q["target"]:
            db.execute("UPDATE quests SET completed = 1, completed_at = ? WHERE user_id = ? AND quest_id = ?",
                       (int(time.time()), user_id, q["id"]))
            db.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (q["reward"], user_id))
            # Уведомление (в реальном боте нужно отправить сообщение)
    
    # Еженедельные
    for q in WEEKLY_QUESTS:
        quest = db.fetchone("SELECT progress, completed FROM quests WHERE user_id = ? AND quest_id = ?", 
                           (user_id, q["id"]))
        if quest and quest[1] == 0 and quest[0] >= q["target"]:
            db.execute("UPDATE quests SET completed = 1, completed_at = ? WHERE user_id = ? AND quest_id = ?",
                       (int(time.time()), user_id, q["id"]))
            db.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (q["reward"], user_id))
    
    # Постоянные
    for q in PERMANENT_QUESTS:
        quest = db.fetchone("SELECT progress, completed FROM quests WHERE user_id = ? AND quest_id = ?", 
                           (user_id, q["id"]))
        if quest and quest[1] == 0 and quest[0] >= q["target"]:
            db.execute("UPDATE quests SET completed = 1, completed_at = ? WHERE user_id = ? AND quest_id = ?",
                       (int(time.time()), user_id, q["id"]))
            db.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (q["reward"], user_id))

def check_achievement_completion(user_id, db):
    """Проверка и награждение за достижения"""
    for aid, ainfo in ACHIEVEMENTS.items():
        ach = db.fetchone("SELECT progress, completed FROM achievements WHERE user_id = ? AND achievement_id = ?",
                          (user_id, aid))
        if ach and ach[1] == 0 and ach[0] >= ainfo["target"]:
            db.execute("UPDATE achievements SET completed = 1, completed_at = ? WHERE user_id = ? AND achievement_id = ?",
                       (int(time.time()), user_id, aid))
            
            # Награда
            if ainfo["reward"] == "VIP7":
                # VIP на 7 дней
                db.execute("UPDATE users SET vip_level = '👑 Магнат', vip_bonus = 30 WHERE user_id = ?", (user_id,))
            else:
                db.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (ainfo["reward"], user_id))

async def profile(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    db = Database()
    
    user = db.fetchone("""
        SELECT username, first_name, last_name, balance, turnover, wins, losses, bets_count, 
               vip_level, referral_count, registered_at
        FROM users WHERE user_id = ?
    """, (user_id,))
    
    if not user:
        await update.message.reply_text("❌ Вы не зарегистрированы")
        return
    
    # Форматирование даты регистрации
    reg_date = datetime.fromtimestamp(user[10]).strftime("%d.%m.%Y")
    
    # Расчет процента побед
    total_bets = user[5] + user[6]
    win_percent = round(user[5] / total_bets * 100, 1) if total_bets > 0 else 0
    
    # Количество фрибетов
    freebets = db.fetchone("SELECT COUNT(*) FROM freebets WHERE user_id = ? AND used = 0 AND expires_at > ?",
                           (user_id, int(time.time())))[0]
    
    text = f"👤 Профиль\n\n"
    text += f"ID: {user_id}\n"
    text += f"Имя: {user[1] or 'Не указано'} {user[2] or ''}\n"
    text += f"Зарегистрирован: {reg_date}\n\n"
    text += f"💰 Баланс: {format_balance(user[3])}\n"
    text += f"🔄 Оборот: {format_balance(user[4])}\n"
    text += f"🏆 Победы: {user[5]}\n"
    text += f"💔 Поражения: {user[6]}\n"
    text += f"📊 Всего ставок: {user[7]}\n"
    text += f"📈 Процент побед: {win_percent}%\n"
    text += f"👑 VIP уровень: {user[8]}\n"
    text += f"👥 Приглашено: {user[9]}\n"
    text += f"🎟️ Фрибетов: {freebets}"
    
    # Кнопки
    keyboard = [
        [InlineKeyboardButton("🎁 Мои фрибеты", callback_data="my_freebets")],
        [InlineKeyboardButton("🔙 В меню", callback_data="menu")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(text, reply_markup=reply_markup)

async def my_freebets(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user_id = update.effective_user.id
    db = Database()
    
    freebets = db.fetchall("SELECT id, amount, created_at, expires_at, used FROM freebets WHERE user_id = ? ORDER BY created_at DESC",
                           (user_id,))
    
    if not freebets:
        await query.edit_message_text("🎟️ У вас нет фрибетов")
        return
    
    text = "🎟️ Ваши фрибеты:\n\n"
    for fb in freebets:
        status = "✅ Использован" if fb[4] else "🟢 Активен"
        expires = datetime.fromtimestamp(fb[3]).strftime("%d.%m.%Y") if fb[3] > 0 else "∞"
        text += f"ID {fb[0]}: {format_balance(fb[1])} - {status} (до {expires})\n"
    
    await query.edit_message_text(text)

async def top(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db = Database()
    
    # Топ по балансу
    top_balance = db.fetchall("""
        SELECT user_id, first_name, balance FROM users 
        WHERE is_banned = 0 ORDER BY balance DESC LIMIT 10
    """)
    
    # Топ по победам
    top_wins = db.fetchall("""
        SELECT user_id, first_name, wins FROM users 
        WHERE is_banned = 0 ORDER BY wins DESC LIMIT 10
    """)
    
    text = "🏆 Топ игроков\n\n"
    text += "💰 По балансу:\n"
    medals = ["🥇", "🥈", "🥉"]
    for i, u in enumerate(top_balance):
        medal = medals[i] if i < 3 else f"{i+1}."
        text += f"{medal} {u[1] or 'Игрок'} - {format_balance(u[2])}\n"
    
    text += "\n🏒 По победам:\n"
    for i, u in enumerate(top_wins):
        medal = medals[i] if i < 3 else f"{i+1}."
        text += f"{medal} {u[1] or 'Игрок'} - {u[2]} побед\n"
    
    await update.message.reply_text(text)

async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    db = Database()
    
    user = db.fetchone("SELECT bets_count, wins, losses, turnover, balance FROM users WHERE user_id = ?", (user_id,))
    if not user:
        await update.message.reply_text("❌ Вы не зарегистрированы")
        return
    
    # Статистика по всем ставкам
    bets_count, wins, losses, turnover, balance = user
    total_bets = wins + losses
    win_percent = round(wins / total_bets * 100, 1) if total_bets > 0 else 0
    
    # Последние 5 ставок
    last_bets = db.fetchall("""
        SELECT b.id, m.team1, m.team2, b.bet_type, b.amount, b.potential_win, b.status, b.created_at
        FROM bets b JOIN matches m ON b.match_id = m.id
        WHERE b.user_id = ? ORDER BY b.created_at DESC LIMIT 5
    """, (user_id,))
    
    text = f"📊 Статистика игрока\n\n"
    text += f"💰 Баланс: {format_balance(balance)}\n"
    text += f"🔄 Оборот: {format_balance(turnover)}\n"
    text += f"📈 Всего ставок: {bets_count}\n"
    text += f"🏆 Победы: {wins}\n"
    text += f"💔 Поражения: {losses}\n"
    text += f"📊 Процент побед: {win_percent}%\n\n"
    
    if last_bets:
        text += "Последние ставки:\n"
        for b in last_bets:
            status_emoji = {
                "pending": "⏳",
                "won": "✅",
                "lost": "❌"
            }.get(b[6], "⏳")
            date = datetime.fromtimestamp(b[7]).strftime("%d.%m %H:%M")
            text += f"{status_emoji} {b[1]} vs {b[2]} - {b[3]} ({format_balance(b[4])}) - {date}\n"
    else:
        text += "Нет истории ставок"
    
    await update.message.reply_text(text)

async def quests(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    db = Database()
    
    # Проверка сброса ежедневных квестов
    user = db.fetchone("SELECT daily_quest_reset FROM users WHERE user_id = ?", (user_id,))
    if user and user[0] < int(time.time()) - 86400:
        # Сброс ежедневных квестов
        for q in DAILY_QUESTS:
            db.execute("UPDATE quests SET progress = 0, completed = 0 WHERE user_id = ? AND quest_id = ?",
                       (user_id, q["id"]))
        db.execute("UPDATE users SET daily_quest_reset = ? WHERE user_id = ?", (int(time.time()), user_id))
    
    # Проверка сброса еженедельных квестов
    if user and user[0] < int(time.time()) - 7 * 86400:
        for q in WEEKLY_QUESTS:
            db.execute("UPDATE quests SET progress = 0, completed = 0 WHERE user_id = ? AND quest_id = ?",
                       (user_id, q["id"]))
        db.execute("UPDATE users SET weekly_quest_reset = ? WHERE user_id = ?", (int(time.time()), user_id))
    
    text = "🎯 Квесты\n\n"
    
    # Ежедневные
    text += "📅 Ежедневные (сбрасываются каждые 24 часа):\n"
    for q in DAILY_QUESTS:
        qdata = db.fetchone("SELECT progress, completed FROM quests WHERE user_id = ? AND quest_id = ?",
                            (user_id, q["id"]))
        if qdata:
            progress, completed = qdata
            status = "✅" if completed else f"{progress}/{q['target']}"
            text += f"{q['name']}: {status} (+{q['reward']} 🏒)\n"
    
    text += "\n📅 Еженедельные (сбрасываются раз в неделю):\n"
    for q in WEEKLY_QUESTS:
        qdata = db.fetchone("SELECT progress, completed FROM quests WHERE user_id = ? AND quest_id = ?",
                            (user_id, q["id"]))
        if qdata:
            progress, completed = qdata
            status = "✅" if completed else f"{progress}/{q['target']}"
            text += f"{q['name']}: {status} (+{q['reward']} 🏒)\n"
    
    text += "\n🏆 Постоянные:\n"
    for q in PERMANENT_QUESTS:
        qdata = db.fetchone("SELECT progress, completed FROM quests WHERE user_id = ? AND quest_id = ?",
                            (user_id, q["id"]))
        if qdata:
            progress, completed = qdata
            status = "✅" if completed else f"{progress}/{q['target']}"
            text += f"{q['name']}: {status} (+{q['reward']} 🏒)\n"
    
    await update.message.reply_text(text)

async def achievements(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    db = Database()
    
    text = "🏅 Достижения\n\n"
    
    for aid, ainfo in ACHIEVEMENTS.items():
        ach = db.fetchone("SELECT progress, completed FROM achievements WHERE user_id = ? AND achievement_id = ?",
                          (user_id, aid))
        if ach:
            progress, completed = ach
            status = "✅" if completed else f"{progress}/{ainfo['target']}"
            reward = f"{ainfo['reward']} 🏒" if isinstance(ainfo['reward'], int) else ainfo['reward']
            text += f"{ainfo['name']}: {status} (награда: {reward})\n"
    
    await update.message.reply_text(text)

# ========== АДМИН КОМАНДЫ ==========
async def admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id not in ADMIN_IDS:
        await update.message.reply_text("⛔ Доступ запрещен")
        return
    
    keyboard = [
        [InlineKeyboardButton("👥 Пользователи", callback_data="admin_users")],
        [InlineKeyboardButton("🏒 Матчи", callback_data="admin_matches")],
        [InlineKeyboardButton("🎫 Промокоды", callback_data="admin_promocodes")],
        [InlineKeyboardButton("📢 Рассылка", callback_data="admin_broadcast")],
        [InlineKeyboardButton("📊 Статистика", callback_data="admin_stats")],
        [InlineKeyboardButton("📝 Логи", callback_data="admin_logs")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("🔧 Админ панель", reply_markup=reply_markup)

async def admin_users(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if query.from_user.id not in ADMIN_IDS:
        await query.edit_message_text("⛔ Доступ запрещен")
        return
    
    db = Database()
    total_users = db.fetchone("SELECT COUNT(*) FROM users")[0]
    active_bets = db.fetchone("SELECT COUNT(*) FROM bets WHERE status = 'pending'")[0]
    
    text = f"👥 Пользователи\n\n"
    text += f"Всего: {total_users}\n"
    text += f"Активных ставок: {active_bets}\n\n"
    text += "Команды:\n"
    text += "/find_user <id> - найти пользователя\n"
    text += "/user_balance <id> <сумма> - изменить баланс\n"
    text += "/user_freebet <id> <сумма> - выдать фрибет\n"
    text += "/ban_user <id> - забанить\n"
    text += "/unban_user <id> - разбанить"
    
    await query.edit_message_text(text)

async def admin_matches(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if query.from_user.id not in ADMIN_IDS:
        await query.edit_message_text("⛔ Доступ запрещен")
        return
    
    db = Database()
    active_matches = db.fetchall("SELECT id, team1, team2, status FROM matches WHERE status = 'active'")
    
    text = "🏒 Управление матчами\n\n"
    if active_matches:
        text += "Активные матчи:\n"
        for m in active_matches:
            text += f"#{m[0]}: {m[1]} vs {m[2]} ({m[3]})\n"
    else:
        text += "Нет активных матчей\n"
    
    text += "\nКоманды:\n"
    text += "/create_match Команда1 vs Команда2 - создать матч\n"
    text += "/end_match <id> <результат> - завершить матч\n"
    text += "/delete_match <id> - удалить матч\n"
    text += "Результаты: П1, П2, ТБ, ТМ, ОБ или счет (2:1)"
    
    await query.edit_message_text(text)

async def admin_create_match(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id not in ADMIN_IDS:
        await update.message.reply_text("⛔ Доступ запрещен")
        return
    
    try:
        text = update.message.text
        parts = text.split(' ', 1)
        if len(parts) < 2:
            await update.message.reply_text("❌ Формат: /create_match Команда1 vs Команда2")
            return
        
        match_text = parts[1]
        if ' vs ' not in match_text:
            await update.message.reply_text("❌ Используйте ' vs ' для разделения команд")
            return
        
        team1, team2 = match_text.split(' vs ', 1)
        
        if team1.strip() not in TEAMS or team2.strip() not in TEAMS:
            await update.message.reply_text("❌ Команды должны быть из списка КХЛ")
            return
        
        db = Database()
        db.execute("""
            INSERT INTO matches (team1, team2, created_at)
            VALUES (?, ?, ?)
        """, (team1.strip(), team2.strip(), int(time.time())))
        
        # Логирование
        db.execute("INSERT INTO admin_logs (admin_id, action, details, timestamp) VALUES (?, ?, ?, ?)",
                   (user_id, "create_match", f"{team1} vs {team2}", int(time.time())))
        
        await update.message.reply_text(f"✅ Матч создан: {team1} vs {team2}")
        
    except Exception as e:
        await update.message.reply_text(f"❌ Ошибка: {str(e)}")

async def admin_end_match(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id not in ADMIN_IDS:
        await update.message.reply_text("⛔ Доступ запрещен")
        return
    
    try:
        args = context.args
        if len(args) < 2:
            await update.message.reply_text("❌ Формат: /end_match id результат")
            return
        
        match_id = int(args[0])
        result = args[1].upper()
        
        valid_results = ['П1', 'П2', 'ТБ', 'ТМ', 'ОБ']
        if result not in valid_results and ':' not in result:
            await update.message.reply_text("❌ Некорректный результат. Используйте: П1, П2, ТБ, ТМ, ОБ или счет 2:1")
            return
        
        db = Database()
        
        # Проверяем существование матча
        match = db.fetchone("SELECT id FROM matches WHERE id = ?", (match_id,))
        if not match:
            await update.message.reply_text("❌ Матч не найден")
            return
        
        # Обновляем статус
        db.execute("UPDATE matches SET status = 'finished', result = ?, finished_at = ? WHERE id = ?",
                   (result, int(time.time()), match_id))
        
        # Рассчитываем ставки
        bets = db.fetchall("SELECT id, user_id, bet_choice, amount, odds, potential_win FROM bets WHERE match_id = ? AND status = 'pending'",
                           (match_id,))
        
        win_count = 0
        for bet in bets:
            bet_id, bet_user_id, bet_choice, amount, odds, potential = bet
            
            # Проверка выигрыша
            win = False
            if result == 'П1' and bet_choice == 'p1':
                win = True
            elif result == 'П2' and bet_choice == 'p2':
                win = True
            elif result == 'ТБ' and bet_choice == 'tb':
                win = True
            elif result == 'ТМ' and bet_choice == 'tm':
                win = True
            elif result == 'ОБ' and bet_choice == 'ob':
                win = True
            # Для счета (упрощенно - только исход)
            elif ':' in result:
                score1, score2 = map(int, result.split(':'))
                if score1 > score2 and bet_choice == 'p1':
                    win = True
                elif score2 > score1 and bet_choice == 'p2':
                    win = True
                elif score1 + score2 > 5 and bet_choice == 'tb':
                    win = True
                elif score1 + score2 <= 5 and bet_choice == 'tm':
                    win = True
                elif score1 > 0 and score2 > 0 and bet_choice == 'ob':
                    win = True
            
            if win:
                db.execute("UPDATE bets SET status = 'won', settled_at = ? WHERE id = ?",
                           (int(time.time()), bet_id))
                db.execute("UPDATE users SET balance = balance + ?, wins = wins + 1 WHERE user_id = ?",
                           (potential, bet_user_id))
                win_count += 1
                
                # Проверка достижения "Первая победа"
                wins = db.fetchone("SELECT wins FROM users WHERE user_id = ?", (bet_user_id,))[0]
                if wins >= 1:
                    db.execute("UPDATE achievements SET progress = 1 WHERE user_id = ? AND achievement_id = 'first_win' AND completed = 0",
                               (bet_user_id,))
                if wins >= 10:
                    db.execute("UPDATE achievements SET progress = 10 WHERE user_id = ? AND achievement_id = '10_wins' AND completed = 0",
                               (bet_user_id,))
                if wins >= 50:
                    db.execute("UPDATE achievements SET progress = 50 WHERE user_id = ? AND achievement_id = '50_wins' AND completed = 0",
                               (bet_user_id,))
                
                # Обновление квеста "Выиграть 1 ставку"
                db.execute("UPDATE quests SET progress = progress + 1 WHERE user_id = ? AND quest_id = 'daily_win_1' AND completed = 0",
                           (bet_user_id,))
                db.execute("UPDATE quests SET progress = progress + 1 WHERE user_id = ? AND quest_id = 'weekly_wins_10' AND completed = 0",
                           (bet_user_id,))
                db.execute("UPDATE quests SET progress = progress + 1 WHERE user_id = ? AND quest_id = 'perm_wins_100' AND completed = 0",
                           (bet_user_id,))
                
                # Проверка завершения квестов и достижений
                check_quest_completion(bet_user_id, db)
                check_achievement_completion(bet_user_id, db)
                
            else:
                db.execute("UPDATE bets SET status = 'lost', settled_at = ? WHERE id = ?",
                           (int(time.time()), bet_id))
                db.execute("UPDATE users SET losses = losses + 1 WHERE user_id = ?",
                           (bet_user_id,))
        
        # Логирование
        db.execute("INSERT INTO admin_logs (admin_id, action, details, timestamp) VALUES (?, ?, ?, ?)",
                   (user_id, "end_match", f"match_id={match_id}, result={result}, wins={win_count}", int(time.time())))
        
        await update.message.reply_text(f"✅ Матч #{match_id} завершен. Результат: {result}. Выиграло {win_count} ставок.")
        
    except Exception as e:
        await update.message.reply_text(f"❌ Ошибка: {str(e)}")

async def admin_promocodes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if query.from_user.id not in ADMIN_IDS:
        await query.edit_message_text("⛔ Доступ запрещен")
        return
    
    text = "🎫 Промокоды\n\n"
    text += "Создать:\n"
    text += "/create_promo <код> <тип> <значение> [макс_использований]\n\n"
    text += "Типы:\n"
    text += "fixed - фиксированная награда (число)\n"
    text += "percent - процентная награда (число 1-100)\n"
    text += "vip - VIP статус (vip_level)\n"
    text += "freebet - фрибет (число)\n\n"
    text += "Пример: /create_promo START2026 fixed 500 100\n"
    text += "Отключить: /disable_promo <код>"
    
    await query.edit_message_text(text)

async def admin_create_promo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id not in ADMIN_IDS:
        await update.message.reply_text("⛔ Доступ запрещен")
        return
    
    try:
        args = context.args
        if len(args) < 3:
            await update.message.reply_text("❌ Формат: /create_promo код тип значение [макс_использований]")
            return
        
        code = args[0].upper()
        reward_type = args[1]
        reward_value = args[2]
        max_uses = int(args[3]) if len(args) > 3 else 1
        
        valid_types = ['fixed', 'percent', 'vip', 'freebet']
        if reward_type not in valid_types:
            await update.message.reply_text(f"❌ Неверный тип. Допустимые: {', '.join(valid_types)}")
            return
        
        db = Database()
        existing = db.fetchone("SELECT code FROM promocodes WHERE code = ?", (code,))
        if existing:
            await update.message.reply_text("❌ Такой код уже существует")
            return
        
        db.execute("""
            INSERT INTO promocodes (code, reward_type, reward_value, max_uses, created_by, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (code, reward_type, reward_value, max_uses, user_id, int(time.time())))
        
        # Логирование
        db.execute("INSERT INTO admin_logs (admin_id, action, details, timestamp) VALUES (?, ?, ?, ?)",
                   (user_id, "create_promo", f"{code} {reward_type} {reward_value}", int(time.time())))
        
        await update.message.reply_text(f"✅ Промокод {code} создан!")
        
    except Exception as e:
        await update.message.reply_text(f"❌ Ошибка: {str(e)}")

async def admin_disable_promo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id not in ADMIN_IDS:
        await update.message.reply_text("⛔ Доступ запрещен")
        return
    
    try:
        args = context.args
        if len(args) < 1:
            await update.message.reply_text("❌ Формат: /disable_promo код")
            return
        
        code = args[0].upper()
        
        db = Database()
        existing = db.fetchone("SELECT code FROM promocodes WHERE code = ?", (code,))
        if not existing:
            await update.message.reply_text("❌ Промокод не найден")
            return
        
        db.execute("UPDATE promocodes SET is_active = 0 WHERE code = ?", (code,))
        await update.message.reply_text(f"✅ Промокод {code} отключен")
        
    except Exception as e:
        await update.message.reply_text(f"❌ Ошибка: {str(e)}")

async def admin_broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if query.from_user.id not in ADMIN_IDS:
        await query.edit_message_text("⛔ Доступ запрещен")
        return
    
    text = "📢 Рассылка\n\n"
    text += "/broadcast_all <сообщение> - всем пользователям\n"
    text += "/broadcast_vip <сообщение> - только VIP\n"
    text += "/broadcast_active <сообщение> - только активным (сделавшим ставку за 7 дней)"
    
    await query.edit_message_text(text)

async def admin_broadcast_all(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id not in ADMIN_IDS:
        await update.message.reply_text("⛔ Доступ запрещен")
        return
    
    try:
        text = update.message.text
        parts = text.split(' ', 1)
        if len(parts) < 2:
            await update.message.reply_text("❌ Формат: /broadcast_all сообщение")
            return
        
        message = parts[1]
        db = Database()
        users = db.fetchall("SELECT user_id FROM users WHERE is_banned = 0")
        
        await update.message.reply_text(f"📢 Начинаю рассылку {len(users)} пользователям...")
        
        count = 0
        for u in users:
            try:
                await context.bot.send_message(chat_id=u[0], text=f"📢 Админ рассылка:\n\n{message}")
                count += 1
            except:
                pass
        
        await update.message.reply_text(f"✅ Рассылка завершена. Отправлено {count} сообщений")
        
    except Exception as e:
        await update.message.reply_text(f"❌ Ошибка: {str(e)}")

async def admin_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if query.from_user.id not in ADMIN_IDS:
        await query.edit_message_text("⛔ Доступ запрещен")
        return
    
    db = Database()
    
    total_users = db.fetchone("SELECT COUNT(*) FROM users")[0]
    total_bets = db.fetchone("SELECT COUNT(*) FROM bets")[0]
    total_wins = db.fetchone("SELECT COUNT(*) FROM bets WHERE status = 'won'")[0]
    total_losses = db.fetchone("SELECT COUNT(*) FROM bets WHERE status = 'lost'")[0]
    pending_bets = db.fetchone("SELECT COUNT(*) FROM bets WHERE status = 'pending'")[0]
    total_turnover = db.fetchone("SELECT SUM(turnover) FROM users")[0] or 0
    total_payouts = db.fetchone("SELECT SUM(potential_win) FROM bets WHERE status = 'won'")[0] or 0
    
    text = "📊 Статистика бота\n\n"
    text += f"👥 Пользователей: {total_users}\n"
    text += f"📈 Всего ставок: {total_bets}\n"
    text += f"🏆 Выиграно: {total_wins}\n"
    text += f"💔 Проиграно: {total_losses}\n"
    text += f"⏳ В обработке: {pending_bets}\n"
    text += f"💰 Общий оборот: {format_balance(total_turnover)}\n"
    text += f"💸 Выплачено: {format_balance(total_payouts)}"
    
    await query.edit_message_text(text)

async def admin_logs(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if query.from_user.id not in ADMIN_IDS:
        await query.edit_message_text("⛔ Доступ запрещен")
        return
    
    db = Database()
    logs = db.fetchall("""
        SELECT admin_id, action, details, timestamp FROM admin_logs 
        ORDER BY timestamp DESC LIMIT 20
    """)
    
    text = "📝 Последние действия админов:\n\n"
    for log in logs:
        date = datetime.fromtimestamp(log[3]).strftime("%d.%m %H:%M")
        text += f"{date} - ID {log[0]}: {log[1]} - {log[2]}\n"
    
    await query.edit_message_text(text)

# ========== ОБРАБОТЧИК ПРОМОКОДОВ ==========
async def use_promo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    args = context.args
    
    if not args:
        await update.message.reply_text("❌ Введите код промокода: /promo КОД")
        return
    
    code = args[0].upper()
    db = Database()
    
    # Проверка кода
    promo = db.fetchone("""
        SELECT reward_type, reward_value, max_uses, used_count, is_active 
        FROM promocodes WHERE code = ?
    """, (code,))
    
    if not promo:
        await update.message.reply_text("❌ Промокод не найден")
        return
    
    reward_type, reward_value, max_uses, used_count, is_active = promo
    
    if not is_active:
        await update.message.reply_text("❌ Промокод неактивен")
        return
    
    if used_count >= max_uses:
        await update.message.reply_text("❌ Промокод уже использован максимальное количество раз")
        return
    
    # Начисление награды
    if reward_type == 'fixed':
        amount = int(reward_value)
        db.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (amount, user_id))
        await update.message.reply_text(f"✅ Промокод активирован! Вы получили {format_balance(amount)}")
        
    elif reward_type == 'percent':
        percent = int(reward_value)
        if percent < 0 or percent > 100:
            await update.message.reply_text("❌ Неверный процент")
            return
        # Процент на баланс
        balance = db.fetchone("SELECT balance FROM users WHERE user_id = ?", (user_id,))[0]
        amount = int(balance * percent / 100)
        db.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (amount, user_id))
        await update.message.reply_text(f"✅ Промокод активирован! Вы получили {percent}% от баланса = {format_balance(amount)}")
        
    elif reward_type == 'vip':
        # Выдача VIP статуса на 7 дней
        db.execute("UPDATE users SET vip_level = ?, vip_bonus = 30 WHERE user_id = ?", (reward_value, user_id))
        await update.message.reply_text(f"✅ Промокод активирован! Вы получили VIP статус {reward_value} на 7 дней!")
        
    elif reward_type == 'freebet':
        amount = int(reward_value)
        expires_at = int(time.time()) + 7 * 86400
        db.execute("INSERT INTO freebets (user_id, amount, created_at, expires_at) VALUES (?, ?, ?, ?)",
                   (user_id, amount, int(time.time()), expires_at))
        await update.message.reply_text(f"✅ Промокод активирован! Вы получили фрибет на {format_balance(amount)}!")
    
    # Обновляем счетчик использований
    db.execute("UPDATE promocodes SET used_count = used_count + 1 WHERE code = ?", (code,))

# ========== ОБРАБОТЧИК КНОПОК ==========
async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    data = query.data
    
    if data == "menu":
        await menu(update, context)
    elif data == "matches":
        await matches(update, context)
    elif data.startswith("match_"):
        await match_detail(update, context)
    elif data == "wheel":
        await wheel(update, context)
    elif data == "bonus":
        await bonus(update, context)
    elif data == "profile":
        await profile(update, context)
    elif data == "top":
        await top(update, context)
    elif data == "stats":
        await stats(update, context)
    elif data == "quests":
        await quests(update, context)
    elif data == "achievements":
        await achievements(update, context)
    elif data == "my_freebets":
        await my_freebets(update, context)
    elif data.startswith("bet_"):
        # Обработка ставки
        await place_bet(update, context)
    elif data == "cancel_bet":
        if "bet_data" in context.user_data:
            del context.user_data["bet_data"]
        await query.edit_message_text("❌ Ставка отменена")
    elif data.startswith("admin_"):
        if query.from_user.id not in ADMIN_IDS:
            await query.edit_message_text("⛔ Доступ запрещен")
            return
        if data == "admin_users":
            await admin_users(update, context)
        elif data == "admin_matches":
            await admin_matches(update, context)
        elif data == "admin_promocodes":
            await admin_promocodes(update, context)
        elif data == "admin_broadcast":
            await admin_broadcast(update, context)
        elif data == "admin_stats":
            await admin_stats(update, context)
        elif data == "admin_logs":
            await admin_logs(update, context)

# ========== ОСНОВНАЯ ФУНКЦИЯ ==========
def main():
    logging.basicConfig(
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        level=logging.INFO
    )
    
    app = Application.builder().token(TOKEN).build()
    
    # Команды
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("menu", menu))
    app.add_handler(CommandHandler("bonus", bonus))
    app.add_handler(CommandHandler("wheel", wheel))
    app.add_handler(CommandHandler("matches", matches))
    app.add_handler(CommandHandler("profile", profile))
    app.add_handler(CommandHandler("top", top))
    app.add_handler(CommandHandler("stats", stats))
    app.add_handler(CommandHandler("quests", quests))
    app.add_handler(CommandHandler("achievements", achievements))
    app.add_handler(CommandHandler("promo", use_promo))
    
    # Админ команды
    app.add_handler(CommandHandler("admin", admin_panel))
    app.add_handler(CommandHandler("create_match", admin_create_match))
    app.add_handler(CommandHandler("end_match", admin_end_match))
    app.add_handler(CommandHandler("create_promo", admin_create_promo))
    app.add_handler(CommandHandler("disable_promo", admin_disable_promo))
    app.add_handler(CommandHandler("broadcast_all", admin_broadcast_all))
    
    # Обработка текста (сумма ставки)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_bet_amount))
    
    # Callback'и
    app.add_handler(CallbackQueryHandler(button_handler))
    
    print("🏒 Hockey Bet Bot запущен!")
    print("Нажмите Ctrl+C для остановки")
    app.run_polling()

if __name__ == "__main__":
    main()
