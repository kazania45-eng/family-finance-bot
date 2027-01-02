"""
База данных: PostgreSQL (Neon).
Категории, товары, «для кого», подарки, маркетплейсы, отчёты.
"""
import os
from datetime import datetime
from sqlalchemy import (
    create_engine, Column, Integer, String, Float, DateTime, ForeignKey,
    Text, Boolean, inspect, text, BigInteger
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
    telegram_id = Column(BigInteger, unique=True, nullable=False, index=True) 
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
        "Линзы и растворы",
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
        "Обед на работе",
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
    "брынз": "Сыры",
    "сулугуни": "Сыры",
    "моцарелл": "Сыры",
    "пармезан": "Сыры",
    "чеддер": "Сыры",
    "гауда": "Сыры",
    "маасдам": "Сыры",
    "камамбер": "Сыры",
    "бри": "Сыры",
    "дорблю": "Сыры",
    "рокфор": "Сыры",
    "фета": "Сыры",
    "рикотт": "Сыры",
    "маскарпоне": "Сыры",
    "плавлен": "Сыры",
    "колбасн сыр": "Сыры",
    "адыгейск": "Сыры",
    "осетинск": "Сыры",
    "чанах": "Сыры",
    "чечил": "Сыры",
    "косичк": "Сыры",
    "куриц": "Мясо и птица",
    "курин": "Мясо и птица",
    "говяд": "Мясо и птица",
    "свинин": "Мясо и птица",
    "фарш": "Мясо и птица",
    "индейк": "Мясо и птица",
    "индюш": "Мясо и птица",
    "баранин": "Мясо и птица",
    "телятин": "Мясо и птица",
    "утк": "Мясо и птица",
    "гус": "Мясо и птица",
    "кролик": "Мясо и птица",
    "печен": "Мясо и птица",
    "сердц": "Мясо и птица",
    "желудк": "Мясо и птица",
    "бедр": "Мясо и птица",
    "крыл": "Мясо и птица",
    "грудк": "Мясо и птица",
    "окорочк": "Мясо и птица",
    "шашлык": "Мясо и птица",
    "колбас": "Мясо и птица",
    "сосиск": "Мясо и птица",
    "ветчин": "Мясо и птица",
    "бекон": "Мясо и птица",
    "рыб": "Рыба и морепродукты",
    "яблок": "Овощи и фрукты",
    "банан": "Овощи и фрукты",
    "картоф": "Овощи и фрукты",
    "помидор": "Овощи и фрукты",
    "огурец": "Овощи и фрукты",
    "морков": "Овощи и фрукты",
    "свекл": "Овощи и фрукты",
    "капуст": "Овощи и фрукты",
    "лук": "Овощи и фрукты",
    "чеснок": "Овощи и фрукты",
    "перец": "Овощи и фрукты",
    "баклажан": "Овощи и фрукты",
    "кабачок": "Овощи и фрукты",
    "тыкв": "Овощи и фрукты",
    "редис": "Овощи и фрукты",
    "редьк": "Овощи и фрукты",
    "реп": "Овощи и фрукты",
    "сельдерей": "Овощи и фрукты",
    "петрушк": "Овощи и фрукты",
    "укроп": "Овощи и фрукты",
    "салат": "Овощи и фрукты",
    "шпинат": "Овощи и фрукты",
    "щавел": "Овощи и фрукты",
    "брокколи": "Овощи и фрукты",
    "спарж": "Овощи и фрукты",
    "кукуруз": "Овощи и фрукты",
    "горох": "Овощи и фрукты",
    "фасол": "Овощи и фрукты",
    "апельсин": "Овощи и фрукты",
    "мандарин": "Овощи и фрукты",
    "лимон": "Овощи и фрукты",
    "грейпфрут": "Овощи и фрукты",
    "лайм": "Овощи и фрукты",
    "груш": "Овощи и фрукты",
    "персик": "Овощи и фрукты",
    "абрикос": "Овощи и фрукты",
    "слив": "Овощи и фрукты",
    "вишн": "Овощи и фрукты",
    "черешн": "Овощи и фрукты",
    "виноград": "Овощи и фрукты",
    "арбуз": "Овощи и фрукты",
    "дын": "Овощи и фрукты",
    "киви": "Овощи и фрукты",
    "ананас": "Овощи и фрукты",
    "гранат": "Овощи и фрукты",
    "хурм": "Овощи и фрукты",
    "авокадо": "Овощи и фрукты",
    "манго": "Овощи и фрукты",
    "клубник": "Овощи и фрукты",
    "земляник": "Овощи и фрукты",
    "малин": "Овощи и фрукты",
    "ежевик": "Овощи и фрукты",
    "черник": "Овощи и фрукты",
    "голубик": "Овощи и фрукты",
    "смородин": "Овощи и фрукты",
    "крыжовник": "Овощи и фрукты",
    "клюкв": "Овощи и фрукты",
    "брусник": "Овощи и фрукты",
    "облепих": "Овощи и фрукты",
    "рябин": "Овощи и фрукты",
    "айв": "Овощи и фрукты",
    "нектарин": "Овощи и фрукты",
    "алыч": "Овощи и фрукты",
    "макарон": "Крупы и макароны",
    "рис": "Крупы и макароны",
    "греч": "Крупы и макароны",
    "сахар": "Крупы и макароны",
    "соль": "Крупы и макароны",
    "пшен": "Крупы и макароны",
    "манк": "Крупы и макароны",
    "овсян": "Крупы и макароны",
    "перлов": "Крупы и макароны",
    "ячнев": "Крупы и макароны",
    "кукурузн круп": "Крупы и макароны",
    "булгур": "Крупы и макароны",
    "кускус": "Крупы и макароны",
    "полб": "Крупы и макароны",
    "спагетти": "Крупы и макароны",
    "вермишел": "Крупы и макароны",
    "лапш": "Крупы и макароны",
    "фунчоз": "Крупы и макароны",
    "хлопь": "Крупы и макароны",
    "геркулес": "Крупы и макароны",
    "мук": "Крупы и макароны",
    "шоколад": "Сладости",
    "конфет": "Сладости",
    "печень": "Сладости",
    "вафл": "Сладости",
    "зефир": "Сладости",
    "мармелад": "Сладости",
    "пастил": "Сладости",
    "карамел": "Сладости",
    "драже": "Сладости",
    "ирис": "Сладости",
    "пряник": "Сладости",
    "круассан": "Сладости",
    "пирожн": "Сладости",
    "торт": "Сладости",
    "рулет": "Сладости",
    "нутелл": "Сладости",
    "жевательн": "Сладости",
    "батончик": "Сладости",
    "козинак": "Сладости",
    "халва": "Сладости",
    "лукум": "Сладости",
    "рахат": "Сладости",
    "безе": "Сладости",
    "эклер": "Сладости",
    "профитрол": "Сладости",
    "маффин": "Сладости",
    "капкейк": "Сладости",
    "чизкейк": "Сладости",
    "тирамису": "Сладости",
    "морожен": "Сладости",
    "сорбет": "Сладости",
    "желе": "Сладости",
    "пудинг": "Сладости",
    "сироп": "Сладости",
    "сгущенк": "Сладости",
    "варенье": "Сладости",
    "джем": "Сладости",
    "повидл": "Сладости",
    "мед": "Сладости",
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
    "обед на работе": "Обед на работе",
    "обед": "Обед на работе",
    "бизнес-ланч": "Обед на работе",
    "ланч": "Обед на работе",
    "столовая": "Обед на работе",
    "линз": "Линзы и растворы",
    "раствор": "Линзы и растворы",
    "капли": "Линзы и растворы",
    "контактн": "Линзы и растворы",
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

# ── Дополнительные отчёты ──────────────────────────────────────────────

def price_history(member_id: int, product: str):
    """История цен на товар по normalized_name."""
    s = Session()
    try:
        rows = (s.query(TransactionItem.normalized_name, TransactionItem.name,
                        TransactionItem.price, TransactionItem.quantity,
                        TransactionItem.created_at, Transaction.merchant)
                .join(Transaction, Transaction.id == TransactionItem.transaction_id)
                .filter(TransactionItem.member_id == member_id,
                        TransactionItem.normalized_name.ilike(f"%{product.lower()}%"))
                .order_by(TransactionItem.created_at.desc())
                .limit(50).all())
        return rows
    finally:
        s.close()


def compare_months(member_id: int):
    """Сравнение текущего месяца с предыдущим по категориям."""
    now = datetime.utcnow()
    cur_start = datetime(now.year, now.month, 1)
    if now.month == 1:
        prev_start = datetime(now.year - 1, 12, 1)
        prev_end = datetime(now.year, 1, 1)
    else:
        prev_start = datetime(now.year, now.month - 1, 1)
        prev_end = cur_start

    s = Session()
    try:
        def totals(start, end):
            rows = (s.query(TransactionItem.category, TransactionItem.price, TransactionItem.quantity)
                    .filter(TransactionItem.member_id == member_id,
                            TransactionItem.created_at >= start,
                            TransactionItem.created_at < end)
                    .all())
            d = {}
            for cat, price, qty in rows:
                d[cat] = d.get(cat, 0) + (price or 0) * (qty or 1)
            return d

        cur = totals(cur_start, datetime.now())
        prev = totals(prev_start, prev_end)
        return cur, prev
    finally:
        s.close()


def basket(member_id: int, limit: int = 20):
    """Топ частых товаров: сколько раз, средняя цена, последняя цена."""
    s = Session()
    try:
        rows = (s.query(TransactionItem.normalized_name, TransactionItem.price,
                        TransactionItem.quantity, TransactionItem.created_at)
                .filter(TransactionItem.member_id == member_id)
                .all())
        stats = {}
        for name, price, qty, dt in rows:
            if not name:
                continue
            st = stats.setdefault(name, {"count": 0, "sum": 0.0, "last": None, "last_dt": None})
            st["count"] += 1
            st["sum"] += (price or 0) * (qty or 1)
            if st["last_dt"] is None or dt > st["last_dt"]:
                st["last_dt"] = dt
                st["last"] = price or 0
        result = []
        for name, st in stats.items():
            result.append((name, st["count"], st["sum"], st["last"]))
        result.sort(key=lambda x: -x[1])
        return result[:limit]
    finally:
        s.close()


def family_summary():
    """Список участников и их расходы за месяц."""
    now = datetime.utcnow()
    start = datetime(now.year, now.month, 1)
    s = Session()
    try:
        members = s.query(Member).all()
        out = []
        for m in members:
            exp = sum(t.amount for t in s.query(Transaction).filter(
                Transaction.member_id == m.id,
                Transaction.created_at >= start,
                Transaction.type == "expense"
            ).all())
            out.append((m.name, exp))
        return out
    finally:
        s.close()


def last_transaction_id(member_id: int):
    s = Session()
    try:
        tx = (s.query(Transaction)
              .filter(Transaction.member_id == member_id)
              .order_by(Transaction.created_at.desc())
              .first())
        return tx.id if tx else None
    finally:
        s.close()


def update_transaction(tx_id: int, member_id: int,
                       category: str | None = None,
                       for_whom: str | None = None,
                       is_gift: bool | None = None):
    s = Session()
    try:
        tx = s.query(Transaction).filter_by(id=tx_id, member_id=member_id).first()
        if not tx:
            return False
        if category is not None:
            tx.category = category
        if for_whom is not None:
            tx.for_whom = for_whom
        if is_gift is not None:
            tx.is_gift = is_gift
        s.commit()
        return True
    finally:
        s.close()

# ── Семейный доступ ────────────────────────────────────────────────────

class Family(Base):
    __tablename__ = "families"
    id = Column(Integer, primary_key=True)
    name = Column(String(100), default="Моя семья")
    created_at = Column(DateTime, default=datetime.utcnow)


def get_or_create_family() -> Family:
    s = Session()
    try:
        fam = s.query(Family).first()
        if not fam:
            fam = Family(name="Моя семья")
            s.add(fam)
            s.commit()
            s.refresh(fam)
        return fam
    finally:
        s.close()


def link_member_to_family(member_id: int, family_id: int):
    s = Session()
    try:
        m = s.query(Member).filter_by(id=member_id).first()
        if m:
            m.family_id = family_id
            s.commit()
    finally:
        s.close()


def family_summary():
    now = datetime.utcnow()
    start = datetime(now.year, now.month, 1)
    s = Session()
    try:
        members = s.query(Member).all()
        out = []
        for m in members:
            exp = sum(t.amount for t in s.query(Transaction).filter(
                Transaction.member_id == m.id,
                Transaction.created_at >= start,
                Transaction.type == "expense"
            ).all())
            out.append((m.name, m.id, m.role, exp))
        return out
    finally:
        s.close()


def find_member_by_tg(telegram_id: int):
    s = Session()
    try:
        return s.query(Member).filter_by(telegram_id=telegram_id).first()
    finally:
        s.close()


# ── Бюджеты ────────────────────────────────────────────────────────────

class Budget(Base):
    __tablename__ = "budgets"
    id = Column(Integer, primary_key=True)
    member_id = Column(Integer, ForeignKey("members.id"), nullable=False, index=True)
    category = Column(String(100), nullable=False)
    limit_amount = Column(Float, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)


def set_budget(member_id: int, category: str, limit_amount: float):
    s = Session()
    try:
        b = s.query(Budget).filter_by(member_id=member_id, category=category).first()
        if b:
            b.limit_amount = limit_amount
        else:
            s.add(Budget(member_id=member_id, category=category, limit_amount=limit_amount))
        s.commit()
    finally:
        s.close()


def list_budgets(member_id: int):
    now = datetime.utcnow()
    start = datetime(now.year, now.month, 1)
    s = Session()
    try:
        budgets = s.query(Budget).filter_by(member_id=member_id).all()
        out = []
        for b in budgets:
            spent = sum((it.price or 0) * (it.quantity or 1)
                        for it in s.query(TransactionItem).filter(
                            TransactionItem.member_id == member_id,
                            TransactionItem.category == b.category,
                            TransactionItem.created_at >= start
                        ).all())
            out.append((b.id, b.category, b.limit_amount, spent))
        return out
    finally:
        s.close()


def check_budget_alert(member_id: int, category: str) -> str | None:
    s = Session()
    try:
        b = s.query(Budget).filter_by(member_id=member_id, category=category).first()
        if not b:
            return None
        now = datetime.utcnow()
        start = datetime(now.year, now.month, 1)
        spent = sum((it.price or 0) * (it.quantity or 1)
                    for it in s.query(TransactionItem).filter(
                        TransactionItem.member_id == member_id,
                        TransactionItem.category == category,
                        TransactionItem.created_at >= start
                    ).all())
        if spent > b.limit_amount:
            return f"⚠️ Бюджет «{category}» превышен: {spent:.2f} / {b.limit_amount:.2f} ₽"
        return None
    finally:
        s.close()


# ── Регулярные платежи ─────────────────────────────────────────────────

class RecurringPayment(Base):
    __tablename__ = "recurring_payments"
    id = Column(Integer, primary_key=True)
    member_id = Column(Integer, ForeignKey("members.id"), nullable=False, index=True)
    amount = Column(Float, nullable=False)
    category = Column(String(100), default="прочее")
    description = Column(String(200), default="")
    day_of_month = Column(Integer, default=1)
    last_reminded = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


def add_recurring(member_id: int, amount: float, category: str,
                  description: str, day_of_month: int = 1):
    s = Session()
    try:
        s.add(RecurringPayment(
            member_id=member_id, amount=amount, category=category,
            description=description, day_of_month=day_of_month
        ))
        s.commit()
    finally:
        s.close()


def list_recurring(member_id: int):
    s = Session()
    try:
        return s.query(RecurringPayment).filter_by(member_id=member_id).all()
    finally:
        s.close()


def delete_recurring(member_id: int, rid: int) -> bool:
    s = Session()
    try:
        r = s.query(RecurringPayment).filter_by(id=rid, member_id=member_id).first()
        if not r:
            return False
        s.delete(r)
        s.commit()
        return True
    finally:
        s.close()


def due_recurring(member_id: int):
    """Платежи, у которых день месяца сегодня и ещё не напоминали."""
    now = datetime.utcnow()
    s = Session()
    try:
        rows = s.query(RecurringPayment).filter_by(member_id=member_id).all()
        out = []
        for r in rows:
            if r.day_of_month != now.day:
                continue
            if r.last_reminded and r.last_reminded.date() == now.date():
                continue
            out.append(r)
        return out
    finally:
        s.close()


def mark_recurring_reminded(rid: int):
    s = Session()
    try:
        r = s.query(RecurringPayment).filter_by(id=rid).first()
        if r:
            r.last_reminded = datetime.utcnow()
            s.commit()
    finally:
        s.close()

def find_member_by_id(member_id: int):
    s = Session()
    try:
        return s.query(Member).filter_by(id=member_id).first()
    finally:
        s.close()