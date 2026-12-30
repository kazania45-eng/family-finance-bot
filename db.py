"""
База данных: PostgreSQL (Neon).
Три независимых аккаунта. Семейная аналитика отключена (share_scope=private).
"""
import os
from datetime import datetime
from sqlalchemy import (
    create_engine, Column, Integer, String, Float, DateTime, ForeignKey, Text
)
from sqlalchemy.orm import declarative_base, sessionmaker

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


class Transaction(Base):
    __tablename__ = "transactions"
    id = Column(Integer, primary_key=True)
    member_id = Column(Integer, ForeignKey("members.id"), nullable=False, index=True)
    amount = Column(Float, nullable=False)
    type = Column(String(10), nullable=False)
    category = Column(String(100), default="прочее")
    description = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.utcnow, index=True)


class TransactionSplit(Base):
    __tablename__ = "transaction_splits"
    id = Column(Integer, primary_key=True)
    transaction_id = Column(Integer, ForeignKey("transactions.id"), nullable=False)
    member_id = Column(Integer, ForeignKey("members.id"), nullable=False)
    share = Column(Float, nullable=False)


def init_db():
    Base.metadata.create_all(engine)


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
                    category: str, description: str = "") -> Transaction:
    s = Session()
    try:
        tx = Transaction(
            member_id=member_id, amount=amount, type=tx_type,
            category=category, description=description
        )
        s.add(tx)
        s.commit()
        s.refresh(tx)
        return tx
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