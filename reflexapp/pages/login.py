"""Public landing page and role-based local login."""

import reflex as rx

from ..state import InventoryState as S
from .views import error_message, field, wordmark


def login_dialog(open_on_load: bool) -> rx.Component:
    return rx.dialog.root(
        rx.dialog.trigger(
            rx.button("Log in", class_name="login-cta"),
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
                        rx.button("Back to login options",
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


def login_screen(open_on_load: bool = False) -> rx.Component:
    return rx.el.div(
        rx.el.header(rx.el.div(wordmark("/"), class_name="page-width landing-nav"), class_name="app-header"),
        rx.el.main(
            rx.el.div(
                rx.el.h1("Tools for a better workday", class_name="landing-title"),
                rx.el.p("Find dependable pens, paper, and desk essentials for everything from your first meeting "
                        "to the last task of the day.", class_name="landing-description"),
                login_dialog(open_on_load),
                class_name="landing-copy",
            ),
            rx.el.img(src="/folio/landing.webp", alt="", class_name="landing-photo", fetch_priority="high"),
            class_name="landing-hero",
        ),
        class_name="landing-page",
    )
