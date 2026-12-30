"""
База данных: PostgreSQL (Neon).
Иерархия категорий + товары из чеков.
"""
import os
from datetime import datetime
from sqlalchemy import (
    create_engine, Column, Integer, String, Float, DateTime, ForeignKey, Text, Boolean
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
    """Иерархия категорий: parent_id -> родительская категория."""
    __tablename__ = "categories"
    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False, index=True)
    parent_id = Column(Integer, ForeignKey("categories.id"), nullable=True)
    kind = Column(String(20), default="expense")  # expense / income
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
    created_at = Column(DateTime, default=datetime.utcnow, index=True)


class TransactionItem(Base):
    """Товар из чека: название, цена, количество, категория."""
    __tablename__ = "transaction_items"
    id = Column(Integer, primary_key=True)
    transaction_id = Column(Integer, ForeignKey("transactions.id"), nullable=False, index=True)
    member_id = Column(Integer, ForeignKey("members.id"), nullable=False, index=True)
    name = Column(String(300), nullable=False)
    normalized_name = Column(String(300), index=True)   # для истории цен
    price = Column(Float, nullable=False)
    quantity = Column(Float, default=1)
    category = Column(String(100), default="прочее")
    created_at = Column(DateTime, default=datetime.utcnow, index=True)


class TransactionSplit(Base):
    __tablename__ = "transaction_splits"
    id = Column(Integer, primary_key=True)
    transaction_id = Column(Integer, ForeignKey("transactions.id"), nullable=False)
    member_id = Column(Integer, ForeignKey("members.id"), nullable=False)
    share = Column(Float, nullable=False)


def init_db():
    Base.metadata.create_all(engine)


# ── Категории по умолчанию ─────────────────────────────────────────────
DEFAULT_CATEGORIES = {
    "продукты": ["мясо", "рыба", "овощи и фрукты", "молочное", "хлеб и выпечка",
                 "сладости", "напитки", "бакалея", "заморозка", "детское питание"],
    "бытовая химия": ["стирка", "уборка", "посуда", "бумага и гигиена"],
    "косметика": ["уход за кожей", "декоративная", "парфюм", "волосы"],
    "одежда": ["взрослая", "детская", "обувь", "аксессуары"],
    "wildberries": ["одежда", "обувь", "косметика", "дом", "детское", "электроника"],
    "ozon": ["одежда", "обувь", "косметика", "дом", "детское", "электроника", "книги"],
    "дети": ["кружки и секции", "школа", "одежда", "развлечения", "карманные деньги", "канцелярия"],
    "развлечения": ["кафе и рестораны", "кино", "подписки", "игры", "поездки"],
    "транспорт": ["бензин", "общественный", "такси", "парковка", "ремонт авто"],
    "спорт": ["абонемент", "экипировка", "добавки"],
    "здоровье": ["аптека", "врачи", "анализы", "стоматология"],
    "жильё": ["квартплата", "электричество", "интернет", "ремонт", "мебель"],
    "связь": ["мобильная", "интернет"],
    "образование": ["курсы", "книги", "обучение"],
    "подарки": ["праздники", "цветы"],
    "прочее": [],
}


def seed_categories():
    """Создаёт категории по умолчанию, если их ещё нет."""
    s = Session()
    try:
        existing = {c.name for c in s.query(Category).all()}
        for parent_name, children in DEFAULT_CATEGORIES.items():
            if parent_name not in existing:
                parent = Category(name=parent_name, kind="expense")
                s.add(parent)
                s.flush()
                for child_name in children:
                    if child_name not in existing:
                        s.add(Category(name=child_name, parent_id=parent.id, kind="expense"))
            else:
                parent = s.query(Category).filter_by(name=parent_name).first()
                for child_name in children:
                    if child_name not in existing:
                        s.add(Category(name=child_name, parent_id=parent.id, kind="expense"))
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
                    merchant: str = "") -> Transaction:
    s = Session()
    try:
        tx = Transaction(
            member_id=member_id, amount=amount, type=tx_type,
            category=category, description=description, merchant=merchant
        )
        s.add(tx)
        s.commit()
        s.refresh(tx)
        return tx
    finally:
        s.close()


def add_items(transaction_id: int, member_id: int, items: list):
    """items: список dict {name, price, quantity, category}."""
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
                normalized_name=name.lower().strip(),
                price=float(it.get("price") or 0),
                quantity=float(it.get("quantity") or 1),
                category=it.get("category", "прочее"),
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


def category_report(member_id: int):
    """Сумма расходов по категориям за текущий месяц."""
    now = datetime.utcnow()
    start = datetime(now.year, now.month, 1)
    s = Session()
    try:
        rows = (s.query(TransactionItem.category, TransactionItem.price, TransactionItem.quantity)
                .filter(TransactionItem.member_id == member_id,
                        TransactionItem.created_at >= start)
                .all())
        totals = {}
        for cat, price, qty in rows:
            totals[cat] = totals.get(cat, 0) + (price or 0) * (qty or 1)
        return sorted(totals.items(), key=lambda x: -x[1])
    finally:
        s.close()