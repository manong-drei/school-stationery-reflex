"""Reflex events for authentication, inventory, and shopping."""

import asyncio
import secrets
import time
from typing import TypedDict

import reflex as rx
from sqlalchemy.exc import SQLAlchemyError

from . import store


ROLES = {"inventory": "admin", "orders": "admin", "catalog": "user", "cart": "user"}
LANDING = {"admin": "/inventory", "user": "/catalog", "": "/login"}
LIVE_VIEWS = {"inventory", "orders", "catalog", "receipt"}
SESSION_SECONDS = 8 * 60 * 60
DATABASE_ERROR = "The database is busy or unavailable. Try again."
# The process-wide signal wakes every connected session after a SQLite commit.
change_signal = asyncio.Event()


def notify_change() -> None:
    global change_signal
    old_signal = change_signal
    change_signal = asyncio.Event()
    old_signal.set()


class CartLine(TypedDict):
    id: int
    name: str
    price: str
    quantity: str
    subtotal: str
    available: bool


class InventoryState(rx.State):
    """Server-validated identity and the current page's display data."""

    _account_id: int = 0
    _role: str = ""
    _expires_at: float = 0
    _cart: dict[int, int] = {}
    _prices: dict[int, int] = {}
    _names: dict[int, str] = {}
    _submission: str = ""
    _last_submission: str = ""
    _last_order: int = 0
    _editing_id: int = 0
    _original_product: store.ProductRow | None = None
    _remove_id: int = 0
    _receipt_id: int = 0
    _visit: int = 0
    _watching: int = 0

    username: str = ""
    view: str = ""
    login_role: str = ""
    admin_view: bool = False
    loading: bool = False
    error: str = ""
    error_item: int = 0
    product_rows: list[store.ProductRow] = []
    order_rows: list[store.OrderRow] = []
    receipt_rows: list[store.OrderRow] = []
    receipt_lines: list[store.LineRow] = []
    editor_open: bool = False
    editor_title: str = ""
    editor_key: int = 0
    editor_values: dict[str, str] = {}
    remove_name: str = ""
    cart_lines: list[CartLine] = []
    cart_total: str = store.money(0)
    checkout_key: str = ""
    checkout_ready: bool = False
    checking_out: bool = False

    def _reset_view(self) -> None:
        self._visit += 1
        self.view = ""
        self.login_role = ""
        self.admin_view = False
        self.loading = False
        self.error = ""
        self.error_item = 0
        self.product_rows = []
        self.order_rows = []
        self.receipt_rows = []
        self.receipt_lines = []
        self.editor_open = False
        self.editor_values = {}
        self._editing_id = 0
        self._original_product = None
        self.remove_name = ""
        self._remove_id = 0
        self._receipt_id = 0
        self.cart_lines = []
        self.cart_total = store.money(0)
        self.checkout_ready = False
        self.checking_out = False

    def _reset_identity(self) -> None:
        self._reset_view()
        self._account_id = 0
        self._role = ""
        self._expires_at = 0
        self.username = ""
        self._cart = {}
        self._prices = {}
        self._names = {}
        self._submission = ""
        self._last_submission = ""
        self._last_order = 0
        self.checkout_key = ""

    def _identity(self) -> str:
        if self._account_id and time.monotonic() >= self._expires_at:
            self._reset_identity()
        return self._role if self._account_id else ""

    def _allowed(self, role: str, view: str) -> bool:
        return self._identity() == role and self.view == view

    def _home(self):
        return rx.redirect(LANDING[self._identity()])

    def _load_view(self) -> None:
        if self.view == "inventory":
            self.product_rows = store.products(admin=True)
            self.order_rows = store.orders()
        elif self.view == "catalog":
            self.product_rows = store.products()
        elif self.view == "orders":
            self.order_rows = store.orders()
        elif self.view == "receipt":
            buyer = None if self._role == "admin" else self._account_id
            result = store.receipt(self._receipt_id, buyer)
            if result is None:
                self.receipt_rows, self.receipt_lines = [], []
                self.error = "This order is unavailable."
            else:
                order, self.receipt_lines = result
                self.receipt_rows = [order]
        elif self.view == "cart":
            self._refresh_cart(accept_prices=True)

    @rx.event
    def enter(self, view: str):
        self._reset_view()
        role = self._identity()
        if view == "login":
            if role:
                return self._home()
            self.view = "login"
            return None
        if not role or (view != "receipt" and ROLES.get(view) != role):
            return self._home()
        self.view = view
        self.admin_view = role == "admin"
        if view == "receipt":
            raw = self.router.url.path.rstrip("/").rsplit("/", 1)[-1]
            if not raw.isascii() or not raw.isdecimal() or len(raw) > 18:
                self.error = "This order is unavailable."
                return None
            self._receipt_id = int(raw)
        if view in LIVE_VIEWS:
            self.loading = True
            return InventoryState.watch(self._visit)
        try:
            self._load_view()
        except SQLAlchemyError:
            self.error = DATABASE_ERROR
        return None

    @rx.event
    def choose_login_role(self, role: str):
        if self.view == "login":
            self.login_role = role
            self.error = ""

    @rx.event
    def login_open_changed(self, is_open: bool):
        if not is_open:
            self.choose_login_role("")

    @rx.event
    async def sign_in(self, form: dict[str, str]):
        if self._identity():
            return self._home()
        if self.view != "login":
            return self._home()
        selected_role = form.get("role", "")
        if selected_role not in ("Admin", "User"):
            self.error = "Choose Buyer or Admin to log in."
            return None
        try:
            account = await asyncio.to_thread(
                store.authenticate, form.get("username", ""), form.get("password", "")
            )
        except SQLAlchemyError:
            self.error = DATABASE_ERROR
            return None
        # The selector describes the intended login. The stored account grants the role.
        if account is None or account[2] != selected_role.lower():
            self.error = "The username, password, or role is incorrect."
            return None
        self._reset_identity()
        self._account_id, self.username, self._role = account
        self._expires_at = time.monotonic() + SESSION_SECONDS
        return [rx.toast.success("Signed in."), self._home()]

    @rx.event
    def sign_out(self):
        self._reset_identity()
        return [rx.toast.success("Signed out."), rx.redirect("/login")]

    @rx.event(background=True)
    async def watch(self, visit: int):
        from .reflexapp import app

        signal = None
        async with self:
            if visit != self._visit or self._watching == visit or not self._identity():
                return
            self._watching = visit
            token = self.router.session.client_token
        try:
            while True:
                async with self:
                    if visit != self._visit:
                        return
                    if not self._identity():
                        event = rx.redirect("/login")
                    else:
                        event = None
                        namespace = app.event_namespace
                        if namespace is None or token not in namespace.token_to_sid:
                            return
                        if signal is not change_signal:
                            # Subscribe before reading so a commit during the read wakes us again.
                            signal = change_signal
                            try:
                                self._load_view()
                            except SQLAlchemyError:
                                self.error = DATABASE_ERROR
                            self.loading = False
                if event is not None:
                    yield event
                    return
                try:
                    await asyncio.wait_for(signal.wait(), timeout=1)
                except TimeoutError:
                    pass
        finally:
            async with self:
                if self._watching == visit:
                    self._watching = 0

    @rx.event
    def edit_product(self, product_id: int):
        if not self._allowed("admin", "inventory"):
            return self._home()
        self.error = ""
        self.remove_name = ""
        self._remove_id = 0
        if product_id:
            try:
                product = store.cart_products([product_id]).get(product_id)
            except SQLAlchemyError:
                self.error = DATABASE_ERROR
                return None
            if product is None:
                self.error = "This product no longer exists."
                return None
            pesos, cents = divmod(product["cents"], 100)
            self.editor_values = {
                "sku": product["sku"], "name": product["name"], "description": product["description"],
                "price": f"{pesos}.{cents:02d}",
                "stock": str(product["stock"]), "low": str(product["low"]), "high": str(product["high"]),
            }
            self._original_product = product
        else:
            self.editor_values = {
                "sku": "", "name": "", "description": "", "price": "", "stock": "0", "low": "9", "high": "100",
            }
            self._original_product = None
        self._editing_id = product_id
        self.editor_title = "Edit product" if product_id else "Add product"
        self.editor_key += 1
        self.editor_open = True
        return None

    @rx.event
    def cancel_edit(self):
        if not self._allowed("admin", "inventory"):
            return self._home()
        self.editor_open = False
        self.error = ""
        return None

    @rx.event
    def save_product(self, key: int, form: dict[str, str]):
        if not self._allowed("admin", "inventory"):
            return self._home()
        if not self.editor_open or key != self.editor_key:
            return None
        try:
            store.save_product(self._editing_id, form, self._original_product)
        except store.StoreError as exc:
            self.error = str(exc)
            return None
        except SQLAlchemyError:
            self.error = DATABASE_ERROR
            return None
        self.error = ""
        self.editor_open = False
        notify_change()
        return rx.toast.success("Product updated." if self._editing_id else "Product added.")

    @rx.event
    def ask_remove(self, product_id: int):
        if not self._allowed("admin", "inventory"):
            return self._home()
        self.error = ""
        self.remove_name = ""
        self._remove_id = 0
        try:
            product = store.cart_products([product_id]).get(product_id)
        except SQLAlchemyError:
            self.error = DATABASE_ERROR
            return None
        if not product or not product["active"]:
            self.error = "This product is no longer available to archive."
            return None
        self.editor_open = False
        self._remove_id = product_id
        self.remove_name = product["name"]
        return None

    @rx.event
    def cancel_remove(self):
        if not self._allowed("admin", "inventory"):
            return self._home()
        self.remove_name = ""
        self._remove_id = 0
        self.error = ""
        return None

    @rx.event
    def confirm_remove(self):
        if not self._allowed("admin", "inventory"):
            return self._home()
        if not self._remove_id:
            return None
        product_id = self._remove_id
        self.remove_name = ""
        self._remove_id = 0
        try:
            store.archive_product(product_id)
        except store.StoreError as exc:
            self.error = str(exc)
            return None
        except SQLAlchemyError:
            self.error = DATABASE_ERROR
            return None
        self.error = ""
        notify_change()
        return rx.toast.success("Product archived.")

    def _refresh_cart(self, *, accept_prices: bool,
                      products: dict[int, store.ProductRow] | None = None) -> None:
        if products is None:
            products = store.cart_products(list(self._cart))
        rows: list[CartLine] = []
        total = 0
        for product_id, quantity in self._cart.items():
            product = products.get(product_id)
            available = bool(product and product["active"] and product["stock"] >= quantity)
            if product:
                self._names[product_id] = product["name"]
                if accept_prices or product_id not in self._prices:
                    self._prices[product_id] = product["cents"]
            price = self._prices.get(product_id, 0)
            total += price * quantity
            rows.append({"id": product_id, "name": self._names[product_id], "price": store.money(price),
                         "quantity": str(quantity), "subtotal": store.money(price * quantity),
                         "available": available})
        self.cart_lines = rows
        self.cart_total = store.money(total)
        self.checkout_ready = bool(rows) and all(row["available"] for row in rows)
        if rows and not self._submission:
            self._submission = secrets.token_urlsafe(18)
        self.checkout_key = self._submission

    def _update_cart(self, product_id: int, quantity: int) -> None:
        products = store.cart_products(list(self._cart.keys() | {product_id}))
        # A stale cart can always be reduced, even if several units went out of stock.
        if quantity > self._cart.get(product_id, 0):
            product = products.get(product_id)
            if not product or not product["active"]:
                raise store.StoreError("This product is no longer available.")
            if quantity > product["stock"]:
                raise store.StoreError(f"Only {product['stock']} available for {product['name']}.")
        if quantity:
            self._cart[product_id] = quantity
        else:
            self._cart.pop(product_id, None)
            self._names.pop(product_id, None)
            self._prices.pop(product_id, None)
        self._submission = ""
        self._refresh_cart(accept_prices=False, products=products)

    def _change_cart(self, product_id: int, quantity: int, message: str):
        self.error = ""
        self.error_item = product_id if self.view == "cart" else 0
        try:
            self._update_cart(product_id, quantity)
        except store.StoreError as exc:
            self.error = str(exc)
            return None
        except SQLAlchemyError:
            self.error = DATABASE_ERROR
            return None
        return rx.toast.success(message)

    @rx.event
    def add_to_cart(self, product_id: int, form: dict[str, str]):
        if not self._allowed("user", "catalog"):
            return self._home()
        try:
            quantity = store.whole_number(form.get("quantity", ""), "quantity", 1)
        except store.StoreError as exc:
            self.error = str(exc)
            self.error_item = 0
            return None
        return self._change_cart(product_id, self._cart.get(product_id, 0) + quantity, "Added to cart.")

    @rx.event
    def set_quantity(self, product_id: int, form: dict[str, str]):
        if not self._allowed("user", "cart"):
            return self._home()
        if product_id not in self._cart or self.checking_out:
            return None
        try:
            quantity = store.whole_number(form.get("quantity", ""), "quantity", 1)
        except store.StoreError as exc:
            self.error = str(exc)
            self.error_item = product_id
            return None
        return self._change_cart(product_id, quantity, "Quantity updated.")

    @rx.event
    def adjust_quantity(self, product_id: int, delta: int):
        if not self._allowed("user", "cart"):
            return self._home()
        if product_id not in self._cart or self.checking_out or type(delta) is not int or delta not in (-1, 1):
            return None
        quantity = self._cart[product_id] + delta
        return self._change_cart(product_id, quantity, "Quantity updated." if quantity else "Item removed.")

    @rx.event
    def remove_cart_item(self, product_id: int):
        if not self._allowed("user", "cart"):
            return self._home()
        if product_id not in self._cart or self.checking_out:
            return None
        return self._change_cart(product_id, 0, "Item removed.")

    @rx.event
    async def checkout(self, submission: str):
        if self._identity() != "user":
            yield self._home()
            return
        if submission and submission == self._last_submission:
            yield rx.redirect(f"/receipt/{self._last_order}")
            return
        if not self._allowed("user", "cart") or not self._cart or self.checking_out:
            return
        if submission != self._submission:
            self.error_item = 0
            self.error = "Your cart changed. Review it before checking out."
            return
        self.error = ""
        self.error_item = 0
        self.checking_out = True
        yield
        try:
            order_id = await asyncio.to_thread(
                store.place_order, self._account_id, submission, dict(self._cart), dict(self._prices)
            )
        except store.StoreError as exc:
            self.error = str(exc)
            try:
                self._refresh_cart(accept_prices=isinstance(exc, store.PriceChanged))
                if isinstance(exc, store.PriceChanged):
                    self._submission = self.checkout_key = secrets.token_urlsafe(18)
            except SQLAlchemyError:
                self.error = DATABASE_ERROR
            return
        except SQLAlchemyError:
            self.error = DATABASE_ERROR
            return
        finally:
            self.checking_out = False
        total = self.cart_total
        self._last_submission, self._last_order = submission, order_id
        self._cart.clear()
        self._prices.clear()
        self._names.clear()
        self._submission = ""
        self.checkout_key = ""
        self.cart_lines = []
        self.cart_total = store.money(0)
        self.checkout_ready = False
        notify_change()
        yield [rx.toast.success(f"Order #{order_id} placed. Total {total}."), rx.redirect(f"/receipt/{order_id}")]

    @rx.event
    def fulfill(self, order_id: int):
        if self._identity() != "admin" or self.view not in {"inventory", "orders"}:
            return self._home()
        try:
            updated = store.fulfill(order_id)
        except SQLAlchemyError:
            self.error = DATABASE_ERROR
            return None
        if not updated:
            self.error = "This order is already fulfilled or unavailable."
            return None
        self.error = ""
        notify_change()
        return rx.toast.success("Order fulfilled.")
