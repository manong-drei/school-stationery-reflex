"""Shared page components and the order receipt."""

import reflex as rx

from ..state import InventoryState as S


def field(label, name, *, default="", kind="text", field_id=None, autocomplete=None,
          required=False, auto_focus=False):
    field_id = field_id if field_id is not None else name
    return rx.vstack(
        rx.el.label(label, html_for=field_id, font_size="0.875rem", font_weight="600"),
        rx.input(id=field_id, name=name, default_value=default, type=kind,
                 auto_complete=autocomplete, required=required, auto_focus=auto_focus, width="100%"),
        spacing="1", width="100%",
    )


def error_message():
    return rx.cond(
        (S.error != "") & (S.error_item == 0),
        rx.callout(S.error, icon="circle_alert", variant="outline", role="alert", width="100%"),
    )


def wordmark(href):
    return rx.link("Folio", href=href, class_name="wordmark")


def navbar():
    search_label = rx.cond(S.admin_view, "Search inventory by name or SKU", "Search products")
    return rx.el.header(
        rx.el.nav(
            wordmark(rx.cond(S.admin_view, "/inventory", "/catalog")),
            rx.form(
                rx.el.button(rx.icon("search", size=17), type="submit", aria_label=search_label),
                rx.el.input(name="search", type="search", value=S.search, on_change=S.search_products,
                            placeholder=search_label, aria_label=search_label, max_length=120),
                on_submit=S.submit_search, class_name="nav-search", role="search",
            ),
            rx.hstack(
                rx.cond(
                    S.admin_view,
                    rx.link("Orders", href="/orders", aria_current=rx.cond(S.view == "orders", "page", "false")),
                    rx.link(rx.icon("shopping_cart", size=20),
                            rx.cond(S.cart_count > 0, rx.text(S.cart_count, class_name="cart-count")),
                            href="/cart", class_name="cart-link", aria_label="View cart",
                            aria_current=rx.cond(S.view == "cart", "page", "false")),
                ),
                rx.button("Log out", on_click=S.sign_out, variant="outline", size="2"),
                align="center", spacing="4", class_name="nav-actions",
            ),
            class_name="app-nav page-width", aria_label="Main navigation",
        ),
        class_name="app-header",
    )


def product_photo(product, class_name):
    reference = product["image_ref"]
    return rx.cond(
        reference == "",
        rx.box(rx.icon("image", size=23), class_name=f"photo-placeholder {class_name}",
               role="img", aria_label="No photo"),
        rx.el.img(
            src=rx.cond(reference.startswith("upload:"), rx.get_upload_url(reference.split(":")[1]), "/" + reference),
            alt=product["name"], loading="lazy", class_name=class_name,
        ),
    )


def shell(view, title, *children, action=None, hide_title=False):
    return rx.cond(
        S.view == view,
        rx.box(
            navbar(),
            rx.el.main(
                rx.heading(title, as_="h1", class_name="visually-hidden") if hide_title else
                rx.flex(rx.heading(title, as_="h1", class_name="page-title"), action,
                        justify="between", align="center", wrap="wrap", gap="0.75rem", width="100%"),
                error_message(),
                rx.cond(
                    S.loading,
                    rx.hstack(rx.spinner(), rx.text("Loading…"), role="status"),
                    rx.vstack(*children, width="100%", spacing="5"),
                ),
                class_name="page-width app-main",
            ),
            min_height="100vh",
        ),
        rx.center(rx.hstack(rx.spinner(), rx.text("Checking session…")),
                  min_height="100vh", role="status"),
    )


def badge(label):
    return rx.badge(
        label, size="1", variant="soft",
        class_name=rx.match(label, ("Low stock", "stock-attention"), ("Out of stock", "stock-attention"), ""),
    )


def grid(*children):
    return rx.grid(
        *children, width="100%", gap="1rem",
        grid_template_columns="repeat(auto-fit, minmax(min(100%, 250px), 1fr))",
    )


def table(headers, rows):
    return rx.box(
        rx.table.root(
            rx.table.header(rx.table.row(*(rx.table.column_header_cell(title) for title in headers))),
            rx.table.body(rows), width="100%", variant="surface", size="2",
        ),
        overflow_x="auto", width="100%",
    )


def receipt_line(line):
    return rx.table.row(
        rx.table.row_header_cell(line["name"], rx.text(line["sku"], size="1")),
        rx.table.cell(line["price"]),
        rx.table.cell(line["quantity"]),
        rx.table.cell(line["subtotal"]),
    )


def receipt_summary(order):
    return rx.card(
        rx.flex(
            rx.vstack(rx.heading("Order #", order["id"], as_="h2", size="5"),
                      rx.text(order["buyer"], " · ", order["created"], size="2"),
                      spacing="1"),
            rx.vstack(badge(order["status"]), rx.text(order["total"], size="5", weight="bold"), spacing="2"),
            justify="between", align="center", wrap="wrap", gap="3",
        ),
        width="100%", size="3",
    )


def receipt():
    return shell(
        "receipt", "Receipt",
        rx.cond(S.receipt_rows.length() > 0,
                rx.vstack(rx.foreach(S.receipt_rows, receipt_summary),
                          table(["Product", "Unit price", "Quantity", "Subtotal"],
                                rx.foreach(S.receipt_lines, receipt_line)), width="100%", spacing="4")),
        action=rx.cond(S.admin_view, rx.link("Back to orders", href="/orders", weight="bold"),
                       rx.link("Back to catalog", href="/catalog", weight="bold")),
    )
