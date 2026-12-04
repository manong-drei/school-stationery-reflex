"""SQLite access and business rules for the inventory app."""

import hashlib
import hmac
import os
import secrets
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from io import BytesIO
from pathlib import Path
from typing import TypedDict
from uuid import uuid4

from PIL import Image, ImageOps
from sqlalchemy import URL, create_engine, event, select, update
from sqlalchemy.orm import Session

from .models import Account, Base, Order, OrderLine, Product, UNCATEGORIZED


DATABASE = Path(os.getenv("INVENTORY_DB", Path(__file__).resolve().parents[1] / "inventory.db"))
engine = create_engine(URL.create("sqlite", database=str(DATABASE)))
CATEGORIES = ("Writing Instruments", "Notebooks & Paper", "Filing & Organization", "Desk Accessories")
PHOTO_TYPES = {"image/jpeg": [".jpg", ".jpeg"], "image/png": [".png"], "image/webp": [".webp"]}
PHOTO_LIMIT = 5 * 1024 * 1024
PHOTO_ERROR = "Choose one JPEG, PNG, or WebP photo up to 5 MB."


@event.listens_for(engine, "connect")
def enable_foreign_keys(connection, _record):
    connection.execute("PRAGMA foreign_keys=ON")


class StoreError(ValueError):
    """A business rule failure suitable for showing to the user."""


class PriceChanged(StoreError):
    pass


class ProductRow(TypedDict):
    id: int
    sku: str
    name: str
    description: str
    category: str
    image_ref: str
    featured: bool
    cents: int
    price: str
    stock: int
    low: int
    high: int
    active: bool
    badge: str


class OrderRow(TypedDict):
    id: int
    buyer: str
    total: str
    created: str
    status: str


class LineRow(TypedDict):
    name: str
    sku: str
    quantity: int
    price: str
    subtotal: str


def money(cents: int) -> str:
    pesos, remainder = divmod(cents, 100)
    return f"₱{pesos:,}.{remainder:02d}"


def stock_badge(stock: int, low: int, high: int) -> str:
    if stock == 0:
        return "Out of stock"
    if stock <= low:
        return "Low stock"
    if stock > high:
        return "Overstock"
    return "In stock"


def initialize() -> None:
    with engine.begin() as connection:
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        version = connection.exec_driver_sql("PRAGMA user_version").scalar_one()
        if version == 0:
            Base.metadata.create_all(connection)
        elif version not in (1, 2, 3):
            raise RuntimeError(f"Unsupported inventory database schema version: {version}")
        if version == 1:
            connection.exec_driver_sql("ALTER TABLE products ADD COLUMN description TEXT NOT NULL DEFAULT ''")
        if version in (1, 2):
            connection.exec_driver_sql(f"ALTER TABLE products ADD COLUMN category TEXT NOT NULL DEFAULT '{UNCATEGORIZED}'")
            connection.exec_driver_sql("ALTER TABLE products ADD COLUMN image_ref TEXT NOT NULL DEFAULT ''")
            connection.exec_driver_sql("ALTER TABLE products ADD COLUMN seed_key TEXT")
            connection.exec_driver_sql("ALTER TABLE products ADD COLUMN featured INTEGER NOT NULL DEFAULT 0")
            connection.exec_driver_sql("CREATE UNIQUE INDEX product_seed_key ON products (seed_key)")
        if version < 3:
            connection.exec_driver_sql("PRAGMA user_version=3")


@contextmanager
def write() -> Iterator[Session]:
    with Session(engine) as session, session.begin():
        # Acquire SQLite's write lock before reading the stock and price to be accepted.
        session.connection().exec_driver_sql("BEGIN IMMEDIATE")
        yield session


def password_hash(password: str, salt: bytes | None = None) -> str:
    salt = secrets.token_bytes(16) if salt is None else salt
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600_000)
    return f"{salt.hex()}:{digest.hex()}"


def authenticate(username: str, password: str) -> tuple[int, str, str] | None:
    if not isinstance(username, str) or not isinstance(password, str):
        return None
    if len(username) > 80 or len(password) > 256:
        return None
    with Session(engine) as session:
        account = session.scalar(select(Account).where(Account.username == username.strip()))
        stored = account.password_hash if account else "00" * 16 + ":" + "00" * 32
        try:
            salt = bytes.fromhex(stored.split(":", 1)[0])
        except ValueError:
            return None
        if hmac.compare_digest(password_hash(password, salt), stored) and account:
            return account.id, account.username, account.role
    return None


def product_row(product: Product) -> ProductRow:
    return {
        "id": product.id, "sku": product.sku, "name": product.name,
        "description": product.description, "category": product.category,
        "image_ref": product.image_ref, "featured": product.featured,
        "cents": product.unit_price_centavos, "price": money(product.unit_price_centavos),
        "stock": product.stock_quantity, "low": product.low_stock_threshold,
        "high": product.high_stock_threshold, "active": product.is_active,
        "badge": stock_badge(product.stock_quantity, product.low_stock_threshold, product.high_stock_threshold),
    }


def products(admin: bool = False) -> list[ProductRow]:
    query = select(Product).order_by(Product.name, Product.id)
    if not admin:
        query = query.where(Product.is_active.is_(True))
    with Session(engine) as session:
        return [product_row(product) for product in session.scalars(query)]


def whole_number(value: str, label: str, minimum: int = 0) -> int:
    value = value.strip()
    if not value.isascii() or not value.isdecimal() or len(value) > 9:
        raise StoreError(f"Enter a whole number for {label}.")
    number = int(value)
    if number < minimum:
        raise StoreError(f"{label.capitalize()} must be at least {minimum}.")
    return number


def prepare_photo(data: bytes) -> bytes:
    if not 0 < len(data) <= PHOTO_LIMIT:
        raise StoreError(PHOTO_ERROR)
    try:
        with Image.open(BytesIO(data), formats=("JPEG", "PNG", "WEBP")) as image:
            if image.width * image.height > 24_000_000 or getattr(image, "is_animated", False):
                raise StoreError("Choose a still photo with at most 24 megapixels.")
            image = ImageOps.exif_transpose(image).convert("RGBA")
            image.thumbnail((1200, 1200))
            output = BytesIO()
            image.save(output, "WEBP", quality=85)
            return output.getvalue()
    except StoreError:
        raise
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as exc:
        raise StoreError(PHOTO_ERROR) from exc


def save_product(product_id: int, form: dict[str, str], original: ProductRow | None = None,
                 *, photo: tuple[Path, bytes] | None = None) -> None:
    sku = form.get("sku", "").strip().upper()
    name = form.get("name", "").strip()
    if not sku or len(sku) > 40 or not name or len(name) > 120:
        raise StoreError("Enter a SKU up to 40 characters and a name up to 120 characters.")
    description = form.get("description", "").strip()
    if not description or len(description) > 300:
        raise StoreError("Enter a description up to 300 characters.")
    price = form.get("price", "").strip()
    pesos, dot, fraction = price.partition(".")
    if dot and (not fraction.isascii() or not fraction.isdecimal() or len(fraction) > 2):
        raise StoreError("Enter a peso price such as 25.50.")
    cents = 100 * whole_number(pesos, "price") + int(fraction.ljust(2, "0"))
    stock = whole_number(form.get("stock", ""), "stock")
    low = whole_number(form.get("low", ""), "low threshold")
    high = whole_number(form.get("high", ""), "high threshold")
    if high <= low:
        raise StoreError("The high threshold must be greater than the low threshold.")
    category = form.get("category")
    if category is not None and category not in (*CATEGORIES, UNCATEGORIZED):
        raise StoreError("Choose a product category.")
    saved_photo = None
    try:
        with write() as session:
            if session.scalar(select(Product.id).where(Product.sku == sku, Product.id != product_id)):
                raise StoreError("That SKU is already in use.")
            product = session.get(Product, product_id) if product_id else Product()
            if product is None:
                raise StoreError("This product no longer exists.")
            if original is not None and product_row(product) != original:
                raise StoreError("This product changed while you were editing. Reopen it to see the latest values.")
            product.sku, product.name, product.unit_price_centavos = sku, name, cents
            product.description = description
            product.stock_quantity = stock
            product.low_stock_threshold, product.high_stock_threshold = low, high
            if category is not None:
                product.category = category
            if photo is not None and not product_id:
                directory, data = photo
                path = directory / f"{uuid4().hex}.webp"
                with path.open("xb") as stream:
                    saved_photo = path
                    stream.write(data)
                product.image_ref = f"upload:{path.name}"
            session.add(product)
    except BaseException:
        if saved_photo is not None:
            with suppress(OSError):
                saved_photo.unlink()
        raise


def set_product_active(product_id: int, active: bool) -> None:
    with write() as session:
        product = session.get(Product, product_id)
        if product is None or product.is_active == active:
            action = "restore" if active else "archive"
            raise StoreError(f"This product is no longer available to {action}.")
        product.is_active = active


def archive_product(product_id: int) -> None:
    set_product_active(product_id, False)


def cart_products(ids: list[int]) -> dict[int, ProductRow]:
    if not ids:
        return {}
    with Session(engine) as session:
        return {product.id: product_row(product) for product in session.scalars(
            select(Product).where(Product.id.in_(ids))
        )}


def place_order(buyer: int, submission: str, quantities: dict[int, int],
                shown_prices: dict[int, int]) -> int:
    with write() as session:
        account = session.get(Account, buyer)
        if not account or account.role != "user":
            raise StoreError("Sign in as a buyer to place an order.")
        prior = session.scalar(select(Order.id).where(
            Order.buyer_id == buyer, Order.submission_id == submission
        ))
        if prior is not None:
            return prior
        if not quantities:
            raise StoreError("Add an item to your cart before checking out.")
        purchased: list[tuple[Product, int]] = []
        for product_id, quantity in quantities.items():
            product = session.get(Product, product_id)
            if not product or not product.is_active:
                raise StoreError("A cart item is no longer available. Remove it and try again.")
            if type(quantity) is not int or not 0 < quantity <= product.stock_quantity:
                raise StoreError(f"Only {product.stock_quantity} available for {product.name}. Adjust your cart.")
            purchased.append((product, quantity))
        if any(shown_prices.get(product.id) != product.unit_price_centavos for product, _ in purchased):
            raise PriceChanged("A price changed. Review the updated total, then confirm checkout again.")
        total = sum(product.unit_price_centavos * quantity for product, quantity in purchased)
        if total > 2**63 - 1:
            raise StoreError("The order total is too large. Reduce the quantities and try again.")
        order = Order(buyer_id=buyer, submission_id=submission, total_centavos=total)
        session.add(order)
        session.flush()
        for product, quantity in purchased:
            result = session.execute(update(Product).where(
                Product.id == product.id, Product.is_active.is_(True), Product.stock_quantity >= quantity
            ).values(stock_quantity=Product.stock_quantity - quantity))
            if result.rowcount != 1:
                raise StoreError(f"Stock changed for {product.name}. Review your cart and try again.")
            session.add(OrderLine(order_id=order.id, product_id=product.id, product_name=product.name,
                                  product_sku=product.sku, unit_price_centavos=product.unit_price_centavos,
                                  quantity=quantity))
        return order.id


def order_row(order: Order, username: str) -> OrderRow:
    return {"id": order.id, "buyer": username, "status": order.status.capitalize(),
            "created": order.created_at.strftime("%b %d, %Y %H:%M UTC"),
            "total": money(order.total_centavos)}


def orders() -> list[OrderRow]:
    with Session(engine) as session:
        return [order_row(order, username) for order, username in session.execute(
            select(Order, Account.username).join(Account).order_by(Order.id.desc())
        )]


def receipt(order_id: int, buyer_id: int | None) -> tuple[OrderRow, list[LineRow]] | None:
    query = select(Order, Account.username).join(Account).where(Order.id == order_id)
    if buyer_id is not None:
        query = query.where(Order.buyer_id == buyer_id)
    with Session(engine) as session:
        row = session.execute(query).one_or_none()
        if row is None:
            return None
        order, username = row
        lines: list[LineRow] = [
            {"name": line.product_name, "sku": line.product_sku, "quantity": line.quantity,
             "price": money(line.unit_price_centavos),
             "subtotal": money(line.unit_price_centavos * line.quantity)}
            for line in session.scalars(select(OrderLine).where(OrderLine.order_id == order_id).order_by(OrderLine.id))
        ]
        return order_row(order, username), lines


def fulfill(order_id: int) -> bool:
    with write() as session:
        result = session.execute(update(Order).where(Order.id == order_id, Order.status == "placed")
                                 .values(status="fulfilled"))
        return result.rowcount == 1
