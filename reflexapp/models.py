from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


UNCATEGORIZED = "Uncategorized"


class Account(Base):
    __tablename__ = "accounts"
    __table_args__ = (
        CheckConstraint("length(trim(username)) > 0", name="account_username_required"),
        CheckConstraint("length(trim(password_hash)) > 0", name="account_hash_required"),
        CheckConstraint("role IN ('admin', 'user')", name="account_valid_role"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str]
    role: Mapped[str] = mapped_column(server_default="user")


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint("length(trim(sku)) > 0", name="product_sku_required"),
        CheckConstraint("length(trim(name)) > 0", name="product_name_required"),
        CheckConstraint(
            "typeof(unit_price_centavos) = 'integer' AND unit_price_centavos >= 0",
            name="product_valid_price",
        ),
        CheckConstraint(
            "typeof(stock_quantity) = 'integer' AND stock_quantity >= 0",
            name="product_valid_stock",
        ),
        CheckConstraint(
            "typeof(low_stock_threshold) = 'integer' AND low_stock_threshold >= 0 "
            "AND typeof(high_stock_threshold) = 'integer' "
            "AND high_stock_threshold > low_stock_threshold",
            name="product_valid_thresholds",
        ),
        CheckConstraint("is_active IN (0, 1)", name="product_valid_active_flag"),
        Index("product_seed_key", "seed_key", unique=True),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    sku: Mapped[str] = mapped_column(unique=True)
    name: Mapped[str]
    description: Mapped[str] = mapped_column(Text, server_default="")
    unit_price_centavos: Mapped[int]
    stock_quantity: Mapped[int] = mapped_column(server_default="0")
    low_stock_threshold: Mapped[int] = mapped_column(server_default="3")
    high_stock_threshold: Mapped[int] = mapped_column(server_default="10")
    is_active: Mapped[bool] = mapped_column(server_default=text("1"))
    category: Mapped[str] = mapped_column(server_default=UNCATEGORIZED)
    image_ref: Mapped[str] = mapped_column(server_default="")
    seed_key: Mapped[str | None]
    featured: Mapped[bool] = mapped_column(server_default=text("0"))


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        UniqueConstraint("buyer_id", "submission_id", name="order_unique_submission"),
        CheckConstraint(
            "length(trim(submission_id)) > 0", name="order_submission_required"
        ),
        CheckConstraint(
            "typeof(total_centavos) = 'integer' AND total_centavos >= 0",
            name="order_valid_total",
        ),
        CheckConstraint("status IN ('placed', 'fulfilled')", name="order_valid_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    buyer_id: Mapped[int] = mapped_column(ForeignKey("accounts.id", ondelete="RESTRICT"))
    submission_id: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(server_default=func.current_timestamp())
    total_centavos: Mapped[int]
    status: Mapped[str] = mapped_column(server_default="placed")


class OrderLine(Base):
    __tablename__ = "order_lines"
    __table_args__ = (
        CheckConstraint("length(trim(product_name)) > 0", name="line_name_required"),
        CheckConstraint("length(trim(product_sku)) > 0", name="line_sku_required"),
        CheckConstraint(
            "typeof(unit_price_centavos) = 'integer' AND unit_price_centavos >= 0",
            name="line_valid_price",
        ),
        CheckConstraint(
            "typeof(quantity) = 'integer' AND quantity > 0", name="line_valid_quantity"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(
        ForeignKey("orders.id", ondelete="RESTRICT"), index=True
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="RESTRICT"), index=True
    )
    product_name: Mapped[str]
    product_sku: Mapped[str]
    unit_price_centavos: Mapped[int]
    quantity: Mapped[int]
