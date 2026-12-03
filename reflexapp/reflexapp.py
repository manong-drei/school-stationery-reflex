"""Register the local Reflex application routes."""

import reflex as rx

from .pages import admin, storefront, views
from .pages.login import login_screen
from .state import InventoryState
from .store import initialize


app = rx.App(stylesheets=["/app.css"])
app.register_lifespan_task(initialize)
app.add_page(login_screen, route="/", title="Inventory & Orders", on_load=InventoryState.enter("login"))
app.add_page(lambda: login_screen(open_on_load=True), route="/login",
             title="Log in | Inventory & Orders", on_load=InventoryState.enter("login"))
for route, title, page, view in (
    ("/inventory", "Inventory", admin.inventory, "inventory"),
    ("/orders", "Orders", admin.orders, "orders"),
    ("/catalog", "Catalog", storefront.catalog, "catalog"),
    ("/cart", "Cart", storefront.cart, "cart"),
    ("/receipt/[order_number]", "Receipt", views.receipt, "receipt"),
):
    app.add_page(page, route=route, title=f"{title} | Inventory & Orders", on_load=InventoryState.enter(view))
