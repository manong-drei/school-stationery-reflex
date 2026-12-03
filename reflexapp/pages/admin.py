"""Admin inventory editor and order log."""

import reflex as rx

from ..state import InventoryState as S
from .views import badge, field, grid, shell, table


def product_table_row(product) -> rx.Component:
    return rx.table.row(
        rx.table.row_header_cell(
            product["name"],
            rx.text(product["sku"], size="1"),
            rx.text(product["description"], size="2", weight="regular",
                    max_width="26rem", overflow_wrap="anywhere"),
        ),
        rx.table.cell(product["price"]),
        rx.table.cell(product["stock"]),
        rx.table.cell(
            rx.hstack(badge(product["badge"]), rx.cond(~product["active"], badge("Archived")), wrap="wrap"),
        ),
        rx.table.cell(product["low"], " / ", product["high"]),
        rx.table.cell(
            rx.hstack(
                rx.button("Edit", on_click=S.edit_product(product["id"]), variant="soft",
                          aria_label="Edit " + product["name"]),
                rx.cond(product["active"],
                        rx.button("Archive", on_click=S.ask_remove(product["id"]), variant="ghost",
                                  aria_label="Archive " + product["name"])),
                spacing="3",
            ),
        ),
    )


def product_editor() -> rx.Component:
    return rx.cond(
        S.editor_open,
        rx.card(
            rx.heading(S.editor_title, as_="h2", size="5", margin_bottom="0.75rem"),
            rx.form(
                rx.vstack(
                    grid(field("SKU", "sku", default=S.editor_values["sku"]),
                         field("Product name", "name", default=S.editor_values["name"]),
                         field("Price (₱)", "price", default=S.editor_values["price"]),
                         field("Units on hand", "stock", default=S.editor_values["stock"]),
                         field("Low threshold", "low", default=S.editor_values["low"]),
                         field("High threshold", "high", default=S.editor_values["high"])),
                    rx.vstack(
                        rx.el.label("Description", html_for="description", font_size="0.875rem", font_weight="600"),
                        rx.text_area(id="description", name="description", default_value=S.editor_values["description"],
                                     required=True, max_length=300, rows="3", width="100%"),
                        spacing="1", width="100%",
                    ),
                    rx.hstack(rx.button("Save product", type="submit"),
                              rx.button("Cancel", type="button", on_click=S.cancel_edit, variant="soft")),
                    spacing="4",
                ),
                on_submit=lambda form: S.save_product(S.editor_key, form), key=S.editor_key.to_string(),
            ),
            width="100%", size="3",
        ),
    )


def inventory() -> rx.Component:
    return shell(
        "inventory", "Inventory",
        product_editor(),
        rx.cond(
            S.remove_name != "",
            rx.card(
                rx.heading("Archive ", S.remove_name, "?", as_="h2", size="5"),
                rx.text("Archived products are hidden from the storefront.", margin_y="0.65rem"),
                rx.hstack(rx.button("Archive product", on_click=S.confirm_remove),
                          rx.button("Cancel", on_click=S.cancel_remove, variant="soft")),
                width="100%",
            ),
        ),
        rx.cond(S.product_rows.length() > 0,
                table(["Product", "Price", "Units", "Stock status", "Low / high", "Actions"],
                      rx.foreach(S.product_rows, product_table_row)),
                rx.text("No products yet. Add a product to get started.", size="3")),
        rx.vstack(
            rx.heading("Incoming orders", as_="h2", size="5"),
            order_log(),
            width="100%", spacing="3", margin_top="0.75rem",
        ),
        action=rx.button("Add product", on_click=S.edit_product(0), size="3"),
    )


def order_table_row(order) -> rx.Component:
    return rx.table.row(
        rx.table.row_header_cell(rx.link("#", order["id"], href="/receipt/" + order["id"].to_string(),
                                        aria_label="Open order " + order["id"].to_string())),
        rx.table.cell(order["buyer"]),
        rx.table.cell(order["created"]),
        rx.table.cell(order["total"]),
        rx.table.cell(badge(order["status"])),
        rx.table.cell(
            rx.cond(order["status"] == "Placed", rx.button("Mark fulfilled", on_click=S.fulfill(order["id"]),
                                                         variant="soft")),
        ),
    )


def order_log() -> rx.Component:
    return rx.cond(
        S.order_rows.length() > 0,
        table(["Order", "Buyer", "Placed", "Total", "Status", ""], rx.foreach(S.order_rows, order_table_row)),
        rx.text("No orders have been placed."),
    )


def orders() -> rx.Component:
    return shell("orders", "Orders", order_log())
