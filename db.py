"""
База данных: SQLite-файл family.db рядом с ботом.
На старте — три независимых аккаунта (member_id), общая аналитика отключена.
"""
import os
from datetime import datetime
from sqlalchemy import (
    create_engine, Column, Integer, String, Float, DateTime, ForeignKey, Text
)
from sqlalchemy.orm import declarative_base, sessionmaker

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "family.db")
engine = create_engine(f"sqlite:///{DB_PATH}", echo=False)
Session = sessionmaker(bind=engine)
Base = declarative_base()


class Member(Base):
    """Член семьи. На старте — независимый аккаунт."""
    __tablename__ = "members"
    id = Column(Integer, primary_key=True)
    telegram_id = Column(Integer, unique=True, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    role = Column(String(20), default="adult")          # owner / adult / child
    share_scope = Column(String(20), default="private") # private / family_aggregate / family_full
    created_at = Column(DateTime, default=datetime.utcnow)


class Transaction(Base):
    """Одна финансовая операция (расход или доход)."""
    __tablename__ = "transactions"
    id = Column(Integer, primary_key=True)
    member_id = Column(Integer, ForeignKey("members.id"), nullable=False, index=True)
    amount = Column(Float, nullable=False)        # в рублях; позже перейдём на копейки
    type = Column(String(10), nullable=False)     # expense / income
    category = Column(String(100), default="прочее")
    description = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.utcnow, index=True)


class TransactionSplit(Base):
    """Заглушка под будущие общие покупки. В MVP не используется."""
    __tablename__ = "transaction_splits"
    id = Column(Integer, primary_key=True)
    transaction_id = Column(Integer, ForeignKey("transactions.id"), nullable=False)
    member_id = Column(Integer, ForeignKey("members.id"), nullable=False)
    share = Column(Float, nullable=False)  # доля 0..1


def init_db():
    Base.metadata.create_all(engine)


def get_or_create_member(telegram_id: int, name: str = "Пользователь") -> Member:
    """Регистрирует пользователя при первом /start."""
    s = Session()
    m = s.query(Member).filter_by(telegram_id=telegram_id).first()
    if not m:
        m = Member(telegram_id=telegram_id, name=name)
        s.add(m)
        s.commit()
    s.close()
    return m


def add_transaction(member_id: int, amount: float, tx_type: str,
                    category: str, description: str = "") -> Transaction:
    s = Session()
    tx = Transaction(
        member_id=member_id, amount=amount, type=tx_type,
        category=category, description=description
    )
    s.add(tx)
    s.commit()
    s.refresh(tx)
    s.close()
    return tx


def month_sum(member_id: int):
    """Сумма расходов и доходов за текущий месяц по одному member_id."""
    now = datetime.utcnow()
    start = datetime(now.year, now.month, 1)
    s = Session()
    txs = s.query(Transaction).filter(
        Transaction.member_id == member_id,
        Transaction.created_at >= start
    ).all()
    s.close()
    expense = sum(t.amount for t in txs if t.type == "expense")
    income = sum(t.amount for t in txs if t.type == "income")
    return expense, income, len(txs)


def last_transactions(member_id: int, limit: int = 10):
    s = Session()
    txs = (s.query(Transaction)
           .filter(Transaction.member_id == member_id)
           .order_by(Transaction.created_at.desc())
           .limit(limit).all())
    s.close()
    return txs