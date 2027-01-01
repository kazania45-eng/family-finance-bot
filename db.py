"""
База данных: PostgreSQL (Neon).
Категории, товары, «для кого», подарки, маркетплейсы, отчёты.
"""
import os
from datetime import datetime
from sqlalchemy import (
    create_engine, Column, Integer, String, Float, DateTime, ForeignKey,
    Text, Boolean, inspect, text
)
from sqlalchemy.orm import declarative_base, sessionmaker, relationship

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise SystemExit("Не задан DATABASE_URL")

engine = create_engine(DATABASE_URL, echo=False, pool_pre_ping=True)
Session = sessionmaker(bind=engine, expire_on_commit=False)
Base = declarative_base()


class Member(Base):
    __tablename__ = "members"
    id = Column(Integer, primary_key=True)
    telegram_id = Column(Integer, unique=True, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    role = Column(String(20), default="adult")
    share_scope = Column(String(20), default="private")
    created_at = Column(DateTime, default=datetime.utcnow)


class Category(Base):
    __tablename__ = "categories"
    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False, index=True)
    slug = Column(String(100), index=True)
    parent_id = Column(Integer, ForeignKey("categories.id"), nullable=True)
    level = Column(Integer, default=1)
    kind = Column(String(20), default="expense")
    sort_order = Column(Integer, default=0)
    is_system = Column(Boolean, default=True)
    is_active = Column(Boolean, default=True)
    parent = relationship("Category", remote_side=[id], backref="children")


class Transaction(Base):
    __tablename__ = "transactions"
    id = Column(Integer, primary_key=True)
    member_id = Column(Integer, ForeignKey("members.id"), nullable=False, index=True)
    amount = Column(Float, nullable=False)
    type = Column(String(10), nullable=False)
    category = Column(String(100), default="прочее")
    description = Column(Text, default="")
    merchant = Column(String(200), default="")
    for_whom = Column(String(50), default="")     # я / муж / дочь / семья / питомец
    is_gift = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)


class TransactionItem(Base):
    __tablename__ = "transaction_items"
    id = Column(Integer, primary_key=True)
    transaction_id = Column(Integer, ForeignKey("transactions.id"), nullable=False, index=True)
    member_id = Column(Integer, ForeignKey("members.id"), nullable=False, index=True)
    name = Column(String(300), nullable=False)
    normalized_name = Column(String(300), index=True)
    brand = Column(String(150), default="")
    unit = Column(String(30), default="")
    price = Column(Float, nullable=False)
    quantity = Column(Float, default=1)
    category = Column(String(100), default="прочее")
    for_whom = Column(String(50), default="")
    is_gift = Column(Boolean, default=False)
    confidence = Column(Float, default=1.0)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)


class TransactionSplit(Base):
    __tablename__ = "transaction_splits"
    id = Column(Integer, primary_key=True)
    transaction_id = Column(Integer, ForeignKey("transactions.id"), nullable=False)
    member_id = Column(Integer, ForeignKey("members.id"), nullable=False)
    share = Column(Float, nullable=False)


# ── Категории по умолчанию ─────────────────────────────────────────────
DEFAULT_CATEGORIES = {
    "Продукты питания": [
        "Мясо и птица", "Рыба и морепродукты", "Молочные продукты и яйца",
        "Сыры", "Овощи и фрукты", "Хлеб и выпечка", "Крупы и макароны",
        "Сладости", "Напитки", "Алкоголь", "Кофе и чай", "Готовая еда",
        "Орехи и сухофрукты",
    ],
    "Дом и хозяйство": [
        "Бытовая химия", "Стирка и уборка", "Бумажная продукция",
        "Посуда и кухонные принадлежности", "Текстиль", "Мебель и техника",
        "Ремонт и инструменты",
    ],
    "Личные расходы": [
        "Косметика и уход", "Одежда и обувь", "Парикмахерская и салоны",
        "Хобби", "Книги", "Личные покупки",
    ],
    "Здоровье": [
        "Аптека и витамины", "Врачи и обследования", "Стоматология",
    ],
    "Семья и образование": [
        "Школа и образование", "Художественная школа и кружки", "Карманные деньги",
    ],
    "Питомцы": ["Питомцы"],
    "Транспорт": [
        "Бензин", "Такси", "Общественный транспорт",
        "Ремонт автомобиля", "Парковка",
    ],
    "Жильё и обязательные платежи": [
        "Коммунальные услуги", "Интернет и связь", "Аренда или ипотека",
        "Страхование", "Налоги",
    ],
    "Подписки": ["Подписки"],
    "Отдых и досуг": [
        "Кафе и рестораны", "Доставка еды", "Путешествия",
        "Бассейн и спорт", "Развлечения", "Подарки", "Непредвиденные расходы",
    ],
}

# Быстрый словарь до вызова ИИ
CATEGORY_RULES = {
    "молоко": "Молочные продукты и яйца",
    "кефир": "Молочные продукты и яйца",
    "творог": "Молочные продукты и яйца",
    "сметана": "Молочные продукты и яйца",
    "йогурт": "Молочные продукты и яйца",
    "яйц": "Молочные продукты и яйца",
    "сыр": "Сыры",
    "куриц": "Мясо и птица",
    "курин": "Мясо и птица",
    "говяд": "Мясо и птица",
    "свинин": "Мясо и птица",
    "фарш": "Мясо и птица",
    "рыб": "Рыба и морепродукты",
    "яблок": "Овощи и фрукты",
    "банан": "Овощи и фрукты",
    "картоф": "Овощи и фрукты",
    "помидор": "Овощи и фрукты",
    "огурец": "Овощи и фрукты",
    "хлеб": "Хлеб и выпечка",
    "батон": "Хлеб и выпечка",
    "макарон": "Крупы и макароны",
    "рис": "Крупы и макароны",
    "греч": "Крупы и макароны",
    "сахар": "Крупы и макароны",
    "соль": "Крупы и макароны",
    "шоколад": "Сладости",
    "конфет": "Сладости",
    "печень": "Сладости",
    "чай": "Кофе и чай",
    "кофе": "Кофе и чай",
    "вода": "Напитки",
    "сок": "Напитки",
        "алкоголь": "Алкоголь",
    "вино": "Алкоголь",
    "вина": "Алкоголь",
    "пиво": "Алкоголь",
    "водка": "Алкоголь",
    "виски": "Алкоголь",
    "коньяк": "Алкоголь",
    "шампанск": "Алкоголь",
    "сидр": "Алкоголь",
    "джин": "Алкоголь",
    "ликер": "Алкоголь",
    "ликёр": "Алкоголь",
    "ром": "Алкоголь",
    "текила": "Алкоголь",
    "вермут": "Алкоголь",
    "абсент": "Алкоголь",
    "самогон": "Алкоголь",
    "медовуха": "Алкоголь",
    "портвейн": "Алкоголь",
    "херес": "Алкоголь",
    "мартини": "Алкоголь",
    "бренди": "Алкоголь",
    "кальвадос": "Алкоголь",
    "граппа": "Алкоголь",
    "саке": "Алкоголь",
    "просекко": "Алкоголь",
    "коктейль": "Алкоголь",
    "сидр": "Алкоголь",
    "гель для стирки": "Стирка и уборка",
    "порошок": "Стирка и уборка",
    "шампунь": "Косметика и уход",
    "крем": "Косметика и уход",
    "зубн": "Косметика и уход",
    "мыло": "Косметика и уход",
    "туалетн": "Бумажная продукция",
    "бумаг": "Бумажная продукция",
    "салфетк": "Бумажная продукция",
    "корм": "Питомцы",
    "наполнитель": "Питомцы",
    "бензин": "Бензин",
    "такси": "Такси",
    "метро": "Общественный транспорт",
    "автобус": "Общественный транспорт",
    "аптек": "Аптека и витамины",
    "витамин": "Аптека и витамины",
    "бассейн": "Бассейн и спорт",
    "спорт": "Бассейн и спорт",
    "платье": "Одежда и обувь",
    "джинсы": "Одежда и обувь",
    "футболк": "Одежда и обувь",
    "кроссовк": "Одежда и обувь",
    "ботинк": "Одежда и обувь",
    "куртк": "Одежда и обувь",
    "игрушк": "Личные покупки",
    "конструктор": "Личные покупки",
    "тетрад": "Школа и образование",
    "ручк": "Школа и образование",
    "пенал": "Школа и образование",
    "краск": "Художественная школа и кружки",
    "подарок": "Подарки",
    "подарк": "Подарки",
    "сюрприз": "Подарки",
}


def _add_missing_columns():
    """Авто-миграция: добавляет новые колонки в уже существующие таблицы."""
    inspector = inspect(engine)

    if "categories" in inspector.get_table_names():
        cols = {c["name"] for c in inspector.get_columns("categories")}
        with engine.begin() as conn:
            if "slug" not in cols:
                conn.execute(text("ALTER TABLE categories ADD COLUMN slug VARCHAR(100)"))
            if "level" not in cols:
                conn.execute(text("ALTER TABLE categories ADD COLUMN level INTEGER DEFAULT 1"))
            if "sort_order" not in cols:
                conn.execute(text("ALTER TABLE categories ADD COLUMN sort_order INTEGER DEFAULT 0"))
            if "is_system" not in cols:
                conn.execute(text("ALTER TABLE categories ADD COLUMN is_system BOOLEAN DEFAULT TRUE"))
            if "is_active" not in cols:
                conn.execute(text("ALTER TABLE categories ADD COLUMN is_active BOOLEAN DEFAULT TRUE"))

    if "transaction_items" in inspector.get_table_names():
        cols = {c["name"] for c in inspector.get_columns("transaction_items")}
        with engine.begin() as conn:
            if "brand" not in cols:
                conn.execute(text("ALTER TABLE transaction_items ADD COLUMN brand VARCHAR(150) DEFAULT ''"))
            if "unit" not in cols:
                conn.execute(text("ALTER TABLE transaction_items ADD COLUMN unit VARCHAR(30) DEFAULT ''"))
            if "confidence" not in cols:
                conn.execute(text("ALTER TABLE transaction_items ADD COLUMN confidence FLOAT DEFAULT 1.0"))
            if "for_whom" not in cols:
                conn.execute(text("ALTER TABLE transaction_items ADD COLUMN for_whom VARCHAR(50) DEFAULT ''"))
            if "is_gift" not in cols:
                conn.execute(text("ALTER TABLE transaction_items ADD COLUMN is_gift BOOLEAN DEFAULT FALSE"))

    if "transactions" in inspector.get_table_names():
        cols = {c["name"] for c in inspector.get_columns("transactions")}
        with engine.begin() as conn:
            if "merchant" not in cols:
                conn.execute(text("ALTER TABLE transactions ADD COLUMN merchant VARCHAR(200) DEFAULT ''"))
            if "for_whom" not in cols:
                conn.execute(text("ALTER TABLE transactions ADD COLUMN for_whom VARCHAR(50) DEFAULT ''"))
            if "is_gift" not in cols:
                conn.execute(text("ALTER TABLE transactions ADD COLUMN is_gift BOOLEAN DEFAULT FALSE"))


def init_db():
    Base.metadata.create_all(engine)
    _add_missing_columns()


def seed_categories():
    s = Session()
    try:
        existing = {c.name for c in s.query(Category).all()}
        for i, (parent_name, children) in enumerate(DEFAULT_CATEGORIES.items()):
            parent = s.query(Category).filter_by(name=parent_name).first()
            if not parent:
                parent = Category(
                    name=parent_name,
                    slug=parent_name.lower().replace(" ", "_").replace(",", ""),
                    level=1,
                    sort_order=i,
                )
                s.add(parent)
                s.flush()
            for j, child_name in enumerate(children):
                if child_name not in existing:
                    s.add(Category(
                        name=child_name,
                        slug=child_name.lower().replace(" ", "_").replace(",", ""),
                        parent_id=parent.id,
                        level=2,
                        sort_order=j,
                    ))
        s.commit()
    finally:
        s.close()


def get_or_create_member(telegram_id: int, name: str = "Пользователь") -> Member:
    s = Session()
    try:
        m = s.query(Member).filter_by(telegram_id=telegram_id).first()
        if not m:
            m = Member(telegram_id=telegram_id, name=name)
            s.add(m)
            s.commit()
            s.refresh(m)
        return m
    finally:
        s.close()


def add_transaction(member_id: int, amount: float, tx_type: str,
                    category: str, description: str = "",
                    merchant: str = "", for_whom: str = "",
                    is_gift: bool = False) -> Transaction:
    s = Session()
    try:
        tx = Transaction(
            member_id=member_id, amount=amount, type=tx_type,
            category=category, description=description, merchant=merchant,
            for_whom=(for_whom or "").strip().lower(), is_gift=bool(is_gift)
        )
        s.add(tx)
        s.commit()
        s.refresh(tx)
        return tx
    finally:
        s.close()


def add_items(transaction_id: int, member_id: int, items: list):
    s = Session()
    try:
        for it in items:
            name = (it.get("name") or "").strip()
            if not name:
                continue
            s.add(TransactionItem(
                transaction_id=transaction_id,
                member_id=member_id,
                name=name,
                normalized_name=(it.get("normalized_name") or name.lower()).strip(),
                brand=(it.get("brand") or "").strip(),
                unit=(it.get("unit") or "").strip(),
                price=float(it.get("price") or 0),
                quantity=float(it.get("quantity") or 1),
                category=it.get("category", "прочее"),
                for_whom=(it.get("for_whom") or "").strip().lower(),
                is_gift=bool(it.get("is_gift")),
                confidence=float(it.get("confidence") or 1.0),
            ))
        s.commit()
    finally:
        s.close()


def month_sum(member_id: int):
    now = datetime.utcnow()
    start = datetime(now.year, now.month, 1)
    s = Session()
    try:
        txs = s.query(Transaction).filter(
            Transaction.member_id == member_id,
            Transaction.created_at >= start
        ).all()
        expense = sum(t.amount for t in txs if t.type == "expense")
        income = sum(t.amount for t in txs if t.type == "income")
        return expense, income, len(txs)
    finally:
        s.close()


def last_transactions(member_id: int, limit: int = 10):
    s = Session()
    try:
        txs = (s.query(Transaction)
               .filter(Transaction.member_id == member_id)
               .order_by(Transaction.created_at.desc())
               .limit(limit).all())
        return txs
    finally:
        s.close()


# ── Отчёты ─────────────────────────────────────────────────────────────

def report_by_category(member_id: int, merchant: str | None = None):
    now = datetime.utcnow()
    start = datetime(now.year, now.month, 1)
    s = Session()
    try:
        q = (s.query(TransactionItem.category, TransactionItem.price, TransactionItem.quantity)
             .join(Transaction, Transaction.id == TransactionItem.transaction_id)
             .filter(TransactionItem.member_id == member_id,
                     TransactionItem.created_at >= start))
        if merchant:
            q = q.filter(Transaction.merchant == merchant)
        totals = {}
        for cat, price, qty in q.all():
            totals[cat] = totals.get(cat, 0) + (price or 0) * (qty or 1)
        return sorted(totals.items(), key=lambda x: -x[1])
    finally:
        s.close()


def report_by_merchant(member_id: int):
    now = datetime.utcnow()
    start = datetime(now.year, now.month, 1)
    s = Session()
    try:
        rows = (s.query(Transaction.merchant, Transaction.amount)
                .filter(Transaction.member_id == member_id,
                        Transaction.created_at >= start)
                .all())
        totals = {}
        for merch, amt in rows:
            key = merch or "не указан"
            totals[key] = totals.get(key, 0) + (amt or 0)
        return sorted(totals.items(), key=lambda x: -x[1])
    finally:
        s.close()


def report_by_whom(member_id: int, category: str | None = None):
    now = datetime.utcnow()
    start = datetime(now.year, now.month, 1)
    s = Session()
    try:
        q = (s.query(TransactionItem.for_whom, TransactionItem.price, TransactionItem.quantity)
             .filter(TransactionItem.member_id == member_id,
                     TransactionItem.created_at >= start))
        if category:
            q = q.filter(TransactionItem.category == category)
        totals = {}
        for whom, price, qty in q.all():
            key = whom or "не указано"
            totals[key] = totals.get(key, 0) + (price or 0) * (qty or 1)
        return sorted(totals.items(), key=lambda x: -x[1])
    finally:
        s.close()