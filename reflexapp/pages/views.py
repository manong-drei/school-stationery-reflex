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


def navigation_link(label, href, current):
    return rx.link(label, href=href, aria_current=rx.cond(current, "page", "false"),
                   weight=rx.cond(current, "bold", "regular"),
                   underline=rx.cond(current, "always", "hover"))


def shell(view, title, *children, action=None):
    return rx.cond(
        S.view == view,
        rx.box(
            rx.el.header(
                rx.flex(
                    rx.link("Inventory & Orders", href="/", weight="bold", size="2"),
                    rx.spacer(),
                    rx.cond(
                        S.admin_view,
                        rx.hstack(navigation_link("Inventory", "/inventory", S.view == "inventory"),
                                  navigation_link("Orders", "/orders", S.view == "orders"), spacing="4"),
                        rx.hstack(navigation_link("Catalog", "/catalog", S.view == "catalog"),
                                  navigation_link("Cart", "/cart", S.view == "cart"), spacing="4"),
                    ),
                    rx.hstack(
                        rx.text(S.username, size="2"),
                        rx.button("Log out", on_click=S.sign_out, variant="soft"),
                        align="center", spacing="3",
                    ),
                    wrap="wrap", align="center", gap="1rem", max_width="1120px", margin="auto",
                    padding="0.75rem 1.25rem",
                ),
                class_name="app-header",
            ),
            rx.el.main(
                rx.flex(rx.heading(title, as_="h1", size="7"), action,
                        justify="between", align="center", wrap="wrap", gap="0.75rem", width="100%"),
                error_message(),
                rx.cond(
                    S.loading,
                    rx.hstack(rx.spinner(), rx.text("Loading…"), role="status"),
                    rx.vstack(*children, width="100%", spacing="4"),
                ),
                display="flex", flex_direction="column", gap="1.25rem",
                max_width="1120px", margin="auto", padding="2rem 1.25rem",
            ),
            min_height="100vh",
        ),
        rx.center(rx.hstack(rx.spinner(), rx.text("Checking session…")),
                  min_height="100vh", role="status"),
    )


def badge(label):
    return rx.badge(
        label, size="1", variant="soft",
        class_name=rx.match(label, ("Low stock", "low-stock"), ("In stock", "in-stock"), ""),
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
