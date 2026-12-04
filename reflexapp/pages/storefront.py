"""User storefront and shopping cart."""

import reflex as rx
from reflex_components_core.el.elements.base import BaseHTML

from ..state import InventoryState as S
from ..store import CATEGORIES
from .views import product_photo, shell, table


SLIDES = (
    ("slide-writing", "Write with purpose", "Pens and pencils for notes, plans, and everything between."),
    ("slide-paper", "Make space for ideas", "Notebooks and paper for your next meeting or a quiet hour of planning."),
    ("slide-desk", "Bring order to your desk", "File the loose pages and keep the tools you use within reach."),
)


class FolioCarousel(BaseHTML):
    tag = "folio-carousel"


def carousel() -> rx.Component:
    return FolioCarousel.create(
        rx.el.div(
            *(
                rx.el.div(
                    rx.el.img(src=f"/folio/{image}.webp", alt="", decoding="async", class_name="slide-photo"),
                    rx.el.div(rx.el.h2(title), rx.el.p(description), class_name="slide-copy"),
                    hidden=index != 0, class_name="carousel-slide",
                    role="group", aria_roledescription="slide", aria_label=f"{index + 1} of {len(SLIDES)}",
                )
                for index, (image, title, description) in enumerate(SLIDES)
            ), class_name="carousel-slides", aria_live="off",
        ),
        rx.el.div(
            rx.el.button(rx.icon("pause", size=17), rx.icon("play", size=17), type="button",
                         aria_label="Pause slideshow", custom_attrs={"data-rotation": ""}),
            rx.el.button(rx.icon("chevron_left", size=19), type="button",
                         aria_label="Previous slide", custom_attrs={"data-step": "-1"}),
            rx.el.div(
                *(rx.el.button(type="button", aria_label=f"Show slide {index + 1}",
                              aria_current="true" if index == 0 else "false",
                              custom_attrs={"data-slide": str(index)}) for index in range(len(SLIDES))),
                class_name="carousel-dots",
            ),
            rx.el.button(rx.icon("chevron_right", size=19), type="button",
                         aria_label="Next slide", custom_attrs={"data-step": "1"}),
            class_name="carousel-controls",
        ),
        class_name="folio-carousel", role="region", aria_label="Folio collections", aria_roledescription="carousel",
    )


def category_picker() -> rx.Component:
    return rx.el.section(
        rx.el.h2("Shop by category", class_name="section-title"),
        rx.el.div(
            *(
                rx.button(rx.icon(icon, size=20), label, variant="outline", class_name="category-button",
                          aria_pressed=S.category == category, on_click=S.choose_category(category))
                for category, label, icon in zip(
                    ("", *CATEGORIES), ("All categories", *CATEGORIES),
                    ("layout_grid", "pen_line", "notebook", "folders", "paperclip"), strict=True,
                )
            ), class_name="category-list",
        ), class_name="catalog-section category-section",
    )


def catalog_card(product) -> rx.Component:
    return rx.el.article(
        product_photo(product, "catalog-photo"),
        rx.el.div(
            rx.cond(product["description"] != "", rx.el.p(product["description"], class_name="catalog-description")),
            rx.el.div(
                rx.el.div(rx.el.h3(product["name"]), rx.el.p(product["price"], class_name="catalog-price")),
                rx.button(rx.cond(product["stock"] == 0, "Out of stock", "Add to cart"),
                          disabled=product["stock"] == 0, size="2", class_name="add-to-cart",
                          on_click=S.add_to_cart(product["id"], {"quantity": "1"}),
                          aria_label=rx.cond(product["stock"] == 0, product["name"] + " is out of stock",
                                            "Add " + product["name"] + " to cart")),
                class_name="catalog-card-bottom",
            ),
            class_name="catalog-card-detail",
        ),
        class_name="catalog-card", key=product["id"].to_string(),
    )


def catalog() -> rx.Component:
    return shell(
        "catalog", "Catalog", carousel(), category_picker(),
        rx.cond(
            S.featured_products.length() > 0,
            rx.el.section(
                rx.el.h2("Featured Products", class_name="section-title"),
                rx.el.div(rx.foreach(S.featured_products, catalog_card), class_name="catalog-grid"),
                class_name="catalog-section",
            ),
        ),
        rx.el.section(
            rx.el.h2("All Products", class_name="section-title"),
            rx.cond(
                S.matching_products.length() > 0,
                rx.el.div(rx.foreach(S.matching_products, catalog_card), class_name="catalog-grid"),
                rx.el.p(rx.cond((S.search.strip() != "") | (S.category != ""),
                               "No products match your filters.", "No products are available."),
                        class_name="empty-catalog", role="status"),
            ),
            class_name="catalog-section",
        ),
        hide_title=True,
    )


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
