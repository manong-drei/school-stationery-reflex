"""User storefront and shopping cart."""

import reflex as rx

from ..state import InventoryState as S
from .views import badge, grid, shell, table


def catalog_card(product) -> rx.Component:
    return rx.card(
        rx.vstack(
            rx.hstack(badge(product["badge"]), rx.text(product["stock"], " available", size="2"),
                      wrap="wrap"),
            rx.heading(product["name"], as_="h2", size="5"),
            rx.text(product["sku"], size="2"),
            rx.text(rx.cond(product["description"] != "", product["description"], "Description unavailable."),
                    size="2", overflow_wrap="anywhere"),
            rx.text(product["price"], size="5", weight="bold"),
            rx.form(
                rx.hstack(
                    rx.text("Qty", size="2", aria_hidden=True),
                    rx.input(name="quantity", type="number", default_value="1", min="1",
                             max=product["stock"], step="1", required=True, width="4rem",
                             disabled=product["stock"] == 0, aria_label="Quantity for " + product["name"]),
                    rx.button("Add to cart", type="submit", disabled=product["stock"] == 0,
                              aria_label="Add " + product["name"] + " to cart"),
                    align="center", spacing="2", wrap="wrap",
                ),
                on_submit=lambda form: S.add_to_cart(product["id"], form),
            ),
            align="start", spacing="3",
        ),
        size="3",
        key=product["id"].to_string(),
    )


def catalog() -> rx.Component:
    return shell("catalog", "Catalog",
                 rx.cond(S.product_rows.length() > 0, grid(rx.foreach(S.product_rows, catalog_card)),
                         rx.text("No products are available.")),
                 action=rx.link("View cart", href="/cart", weight="bold"))


def cart_row(line) -> rx.Component:
    return rx.table.row(
        rx.table.row_header_cell(
            line["name"], rx.cond(~line["available"], rx.text("Unavailable", weight="bold", size="2")),
        ),
        rx.table.cell(line["price"]),
        rx.table.cell(
            rx.form(
                rx.hstack(
                    rx.button("−", type="button", on_click=S.adjust_quantity(line["id"], -1), variant="soft",
                              disabled=S.checking_out, aria_label="Decrease quantity for " + line["name"]),
                    rx.input(name="quantity", default_value=line["quantity"], width="4rem", input_mode="numeric",
                             key=line["quantity"], aria_label="Quantity for " + line["name"],
                             disabled=S.checking_out),
                    rx.button("+", type="button", on_click=S.adjust_quantity(line["id"], 1), variant="soft",
                              disabled=S.checking_out, aria_label="Increase quantity for " + line["name"]),
                    rx.button("Update", type="submit", variant="soft", disabled=S.checking_out,
                              aria_label="Update quantity for " + line["name"]),
                    spacing="2", align="center",
                ),
                rx.cond((S.error_item == line["id"]) & (S.error != ""),
                        rx.text(S.error, role="alert", weight="bold", size="2")),
                on_submit=lambda form: S.set_quantity(line["id"], form),
            ),
        ),
        rx.table.cell(line["subtotal"]),
        rx.table.cell(rx.button("Remove", on_click=S.remove_cart_item(line["id"]),
                                disabled=S.checking_out, variant="ghost",
                                aria_label="Remove " + line["name"] + " from cart")),
        key=line["id"].to_string(),
    )


def cart() -> rx.Component:
    return shell(
        "cart", "Your cart",
        rx.cond(
            S.cart_lines.length() > 0,
            rx.vstack(
                table(["Product", "Unit price", "Quantity", "Subtotal", ""], rx.foreach(S.cart_lines, cart_row)),
                rx.flex(
                    rx.heading("Total ", S.cart_total, as_="h2", size="5"),
                    rx.button(rx.cond(S.checking_out, "Placing order…", "Checkout"),
                              on_click=S.checkout(S.checkout_key), disabled=~S.checkout_ready | S.checking_out),
                    justify="between", align="center", wrap="wrap", gap="3", width="100%",
                ),
                spacing="4", width="100%",
            ),
            rx.text("Your cart is empty."),
        ),
        action=rx.link("Continue shopping", href="/catalog", weight="bold"),
    )
