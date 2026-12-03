"""Public landing page and role-based local login."""

import reflex as rx

from ..state import InventoryState as S
from .views import error_message, field


def login_dialog(open_on_load: bool) -> rx.Component:
    return rx.dialog.root(
        rx.dialog.trigger(
            rx.button("Log in", rx.icon("arrow_right", size=16), class_name="login-cta"),
        ),
        rx.dialog.content(
            rx.dialog.title(
                rx.match(S.login_role, ("User", "Buyer login"), ("Admin", "Admin login"), "Log in"),
                size="5", margin_bottom="0.25rem",
            ),
            rx.dialog.description(
                rx.cond(S.login_role == "", "Choose how to log in.", "Enter your username and password."),
                class_name=rx.cond(S.login_role == "", "login-description", "visually-hidden"),
            ),
            rx.cond(
                S.login_role == "",
                rx.vstack(
                    rx.button("Buyer login", on_click=S.choose_login_role("User"), variant="outline",
                              class_name="login-choice"),
                    rx.button("Admin login", on_click=S.choose_login_role("Admin"),
                              class_name="login-choice"),
                    spacing="3", width="100%",
                ),
                rx.form(
                    rx.el.input(type="hidden", name="role", value=S.login_role),
                    rx.vstack(
                        error_message(),
                        field("Username", "username", autocomplete="username", required=True, auto_focus=True),
                        field("Password", "password", kind="password", autocomplete="current-password",
                              required=True),
                        rx.button("Log in", type="submit", class_name="login-choice"),
                        rx.button(rx.icon("arrow_left", size=14), "Back to login options",
                                  type="button", on_click=S.choose_login_role(""), variant="ghost"),
                        spacing="3", width="100%",
                    ),
                    on_submit=S.sign_in,
                ),
            ),
            rx.dialog.close(
                rx.icon_button(rx.icon("x", size=19), aria_label="Close login", variant="ghost",
                               class_name="login-close"),
            ),
            class_name="login-dialog", max_width="400px",
        ),
        default_open=open_on_load, on_open_change=S.login_open_changed,
    )


def inventory_art() -> rx.Component:
    return rx.box(
        rx.box(class_name="inventory-platform"),
        rx.box(class_name="inventory-parcel parcel-large"),
        rx.box(class_name="inventory-parcel parcel-small"),
        rx.box(class_name="inventory-parcel parcel-top"),
        rx.box(
            rx.icon("clipboard_list", size=24),
            rx.hstack(rx.icon("check", size=13), rx.box(), class_name="inventory-check"),
            rx.hstack(rx.icon("check", size=13), rx.box(), class_name="inventory-check"),
            class_name="inventory-checklist",
        ),
        class_name="inventory-art", aria_hidden=True,
    )


def login_screen(open_on_load: bool = False) -> rx.Component:
    return rx.el.main(
        rx.hstack(
            rx.box(rx.icon("package", size=17), class_name="landing-mark"),
            rx.text("Inventory & Orders", weight="bold"),
            align="center", spacing="2",
        ),
        rx.box(
            rx.box(
                rx.heading("Product inventory", as_="h1", class_name="landing-title"),
                rx.text("Browse products, place orders, and manage stock in one place.",
                        class_name="landing-description"),
                login_dialog(open_on_load),
            ),
            inventory_art(),
            class_name="landing-hero",
        ),
        class_name="landing-page",
    )
