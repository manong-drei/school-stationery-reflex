"""Create the local demo accounts and starter inventory."""

from sqlalchemy import select

from .models import Account, Product
from .store import CATEGORIES, initialize, password_hash, write


CATALOG = (
    (
        ("gel-pen", "Navy Gel Pen", 65, "A smooth 0.5 mm retractable pen for everyday notes."),
        ("mechanical-pencil", "Brass Mechanical Pencil", 220, "A weighted 0.5 mm pencil with a knurled grip."),
        ("highlighter-set", "Pastel Highlighter Set", 145, "Three chisel-tip colors for marking up documents."),
        ("fineliner-set", "Precision Fineliner Set", 185, "Three fine tips for clear diagrams and annotations."),
        ("rollerball-pen", "Forest Rollerball Pen", 155, "A capped rollerball with a smooth, even ink flow."),
    ),
    (
        ("linen-notebook", "Linen Hardcover Notebook", 345, "An A5 linen notebook with 160 ruled pages."),
        ("grid-notepad", "Grid Notepad", 120, "A tear-off grid pad for sketches and calculations."),
        ("sticky-notes", "Pastel Sticky Notes", 85, "Three repositionable pads for quick reminders."),
        ("index-cards", "Ruled Index Cards", 95, "Fifty ruled cards for meeting prompts and lists."),
        ("meeting-pad", "A4 Meeting Pad", 195, "A top-bound ruled pad for taking meeting notes."),
    ),
    (
        ("document-folder", "String-Tie Document Folder", 160, "An A4 wallet with a button-and-string closure."),
        ("file-dividers", "Tabbed File Dividers", 110, "Five colored tabs for sorting binder sections."),
        ("ring-binder", "Cobalt Ring Binder", 260, "A sturdy A4 two-ring binder with a finger pull."),
        ("expanding-file", "Expanding File Organizer", 375, "An accordion folder for loose papers and receipts."),
        ("desk-tray", "Steel Letter Tray", 490, "A powder-coated inbox tray sized for A4 paper."),
    ),
    (
        ("pen-cup", "Terracotta Pen Cup", 240, "A matte ceramic cup for pens and small tools."),
        ("binder-clips", "Brass Binder Clip Set", 95, "Four reusable clips for keeping papers together."),
        ("steel-ruler", "Stainless Steel Ruler", 115, "A slim 15 cm ruler with etched markings."),
        ("desk-scissors", "Sage Desk Scissors", 155, "Stainless steel office scissors with soft grips."),
        ("desk-stapler", "Compact Desk Stapler", 210, "A compact stapler with a stable metal base."),
    ),
)


def main() -> None:
    initialize()
    with write() as session:
        for username, password, role in (
            ("user1", "password123", "user"),
            ("admin1", "password123", "admin"),
        ):
            if session.scalar(select(Account.id).where(Account.username == username)) is None:
                session.add(Account(username=username, password_hash=password_hash(password), role=role))
        existing = session.execute(select(Product.seed_key, Product.sku)).all()
        seeded = {key for key, _ in existing}
        used_skus = {sku for _, sku in existing}
        for category, items in zip(CATEGORIES, CATALOG, strict=True):
            for index, (key, name, pesos, description) in enumerate(items):
                if key in seeded:
                    continue
                base_sku = f"FL-{key.upper()}"
                sku, suffix = base_sku, 2
                while sku in used_skus:
                    sku = f"{base_sku}-{suffix}"
                    suffix += 1
                used_skus.add(sku)
                session.add(Product(
                    seed_key=key, sku=sku, name=name, description=description, category=category,
                    unit_price_centavos=pesos * 100, stock_quantity=5 if index == 0 else 12,
                    low_stock_threshold=3, high_stock_threshold=4 if index == 0 else 15,
                    image_ref=f"catalog/{key}.webp", featured=index == 0,
                ))
    print("Demo accounts and products are ready.")


if __name__ == "__main__":
    main()
