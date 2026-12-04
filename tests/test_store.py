import asyncio
import tempfile
import unittest
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from threading import Barrier

from PIL import Image
from reflex import BaseStateToken
from sqlalchemy import create_engine, event

from reflexapp import seed, store
from reflexapp.models import Account, Product
from reflexapp.reflexapp import app
from reflexapp.state import InventoryState


class StoreTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        original = store.engine
        engine = create_engine("sqlite:///" + str(Path(directory.name) / "test.db"))
        event.listen(engine, "connect", store.enable_foreign_keys)
        store.engine = engine
        self.addCleanup(setattr, store, "engine", original)
        self.addCleanup(engine.dispose)
        store.initialize()
        with store.write() as session:
            accounts = [
                Account(username="buyer1", password_hash=store.password_hash("BuyerOne!2026")),
                Account(username="buyer2", password_hash="test-only"),
                Account(username="admin", password_hash="test-only", role="admin"),
            ]
            products = [
                Product(sku="NB", name="Notebook", unit_price_centavos=2550, stock_quantity=8),
                Product(sku="PN", name="Pen", unit_price_centavos=1200, stock_quantity=6),
            ]
            session.add_all(accounts + products)
            session.flush()
            self.first, self.second, self.admin = [account.id for account in accounts]
            self.notebook, self.pen = [product.id for product in products]
        self.prices = {self.notebook: 2550, self.pen: 1200}

    def stock(self, product_id):
        return store.cart_products([product_id])[product_id]["stock"]

    def test_login_and_buyer_access(self):
        self.assertEqual(store.authenticate("buyer1", "BuyerOne!2026"), (self.first, "buyer1", "user"))
        self.assertIsNone(store.authenticate("buyer1", "incorrect"))
        with self.assertRaises(store.StoreError):
            store.place_order(self.admin, "admin", {self.notebook: 1}, self.prices)
        order = store.place_order(self.first, "first", {self.notebook: 2}, self.prices)
        self.assertIsNone(store.receipt(order, self.second))
        self.assertEqual(store.receipt(order, self.first)[0]["total"], "₱51.00")

    def test_route_access_cart_isolation_and_sign_out(self):
        async def exercise():
            async def browser(token):
                root = await app.state_manager.get_state(BaseStateToken(ident=token, cls=InventoryState))
                return await root.get_state(InventoryState)

            buyer = await browser("first")
            other = await browser("second")
            InventoryState.enter.fn(buyer, "inventory")
            self.assertEqual(buyer.view, "")
            InventoryState.enter.fn(buyer, "login")
            credentials = {"username": "buyer1", "password": "BuyerOne!2026"}
            InventoryState.choose_login_role.fn(buyer, "Admin")
            await InventoryState.sign_in.fn(buyer, credentials | {"role": buyer.login_role})
            self.assertEqual(buyer.username, "")
            self.assertIn("role is incorrect", buyer.error)
            InventoryState.login_open_changed.fn(buyer, False)
            self.assertEqual(buyer.login_role, "")
            self.assertEqual(buyer.error, "")
            InventoryState.choose_login_role.fn(buyer, "User")
            await InventoryState.sign_in.fn(buyer, credentials | {"role": buyer.login_role})
            self.assertEqual(buyer.username, "buyer1")
            InventoryState.enter.fn(buyer, "inventory")
            InventoryState.edit_product.fn(buyer, self.notebook)
            self.assertFalse(buyer.editor_open)
            self.assertFalse(buyer.order_rows)
            InventoryState.enter.fn(buyer, "catalog")
            InventoryState.add_to_cart.fn(buyer, self.notebook, {"quantity": "2"})
            InventoryState.add_to_cart.fn(buyer, self.notebook, {"quantity": "7"})
            self.assertIn("Only 8 available", buyer.error)
            InventoryState.add_to_cart.fn(buyer, self.notebook, {"quantity": "1.5"})
            self.assertIn("whole number", buyer.error)
            InventoryState.add_to_cart.fn(buyer, self.pen, {"quantity": "1"})
            InventoryState.enter.fn(buyer, "cart")
            self.assertEqual(buyer.cart_total, "₱63.00")
            self.assertEqual(other.cart_lines, [])
            InventoryState.adjust_quantity.fn(buyer, self.notebook, 1)
            self.assertEqual(buyer.cart_total, "₱88.50")
            InventoryState.adjust_quantity.fn(buyer, self.notebook, -1)
            self.assertEqual(buyer.cart_total, "₱63.00")
            InventoryState.set_quantity.fn(buyer, self.notebook, {"quantity": "8"})
            InventoryState.adjust_quantity.fn(buyer, self.notebook, 1)
            self.assertIn("Only 8 available", buyer.error)
            self.assertEqual(buyer.cart_total, "₱216.00")
            InventoryState.set_quantity.fn(buyer, self.notebook, {"quantity": "1.5"})
            self.assertIn("whole number", buyer.error)
            InventoryState.set_quantity.fn(buyer, self.notebook, {"quantity": "1"})
            self.assertEqual(buyer.cart_total, "₱37.50")
            InventoryState.remove_cart_item.fn(buyer, self.pen)
            self.assertEqual(buyer.cart_total, "₱25.50")
            self.assertEqual(self.stock(self.notebook), 8)
            InventoryState.adjust_quantity.fn(buyer, self.notebook, -1)
            self.assertFalse(buyer.checkout_ready)
            self.assertEqual(buyer.cart_lines, [])
            InventoryState.enter.fn(buyer, "catalog")
            InventoryState.add_to_cart.fn(buyer, self.pen, {"quantity": "1"})
            InventoryState.sign_out.fn(buyer)
            self.assertEqual(buyer.username, "")
            self.assertEqual(buyer.cart_lines, [])
            InventoryState.enter.fn(buyer, "cart")
            self.assertEqual(buyer.view, "")

        asyncio.run(exercise())

    def test_crud_badges_and_archiving(self):
        self.assertEqual([store.stock_badge(value, 3, 10) for value in [0, 1, 3, 4, 10, 11]],
                         ["Out of stock", "Low stock", "Low stock", "In stock", "In stock", "Overstock"])
        form = {"sku": "LOCK", "name": "Lock", "description": "Small keyed lock",
                "price": "5.20", "stock": "4", "low": "3", "high": "10"}
        with self.assertRaisesRegex(store.StoreError, "description"):
            store.save_product(0, form | {"description": " "})
        store.save_product(0, form)
        lock = next(product for product in store.products() if product["sku"] == "LOCK")
        with self.assertRaisesRegex(store.StoreError, "already in use"):
            store.save_product(0, form)
        store.save_product(lock["id"], form | {"description": "Lock with two keys", "low": "4"})
        updated = store.cart_products([lock["id"]])[lock["id"]]
        self.assertEqual(updated["description"], "Lock with two keys")
        self.assertEqual(updated["badge"], "Low stock")
        with self.assertRaisesRegex(store.StoreError, "changed while you were editing"):
            store.save_product(lock["id"], form, lock)
        order = store.place_order(self.first, "archived", {self.notebook: 1}, self.prices)
        store.archive_product(lock["id"])
        store.archive_product(self.notebook)
        self.assertEqual([product["id"] for product in store.products()], [self.pen])
        self.assertEqual({p["id"] for p in store.products(admin=True) if not p["active"]}, {lock["id"], self.notebook})
        with self.assertRaisesRegex(store.StoreError, "no longer available"):
            store.place_order(self.second, "stale-cart", {self.notebook: 1}, self.prices)
        self.assertEqual(store.receipt(order, self.first)[1][0]["name"], "Notebook")
        self.assertTrue(store.fulfill(order))
        self.assertFalse(store.fulfill(order))
        self.assertEqual(self.stock(self.notebook), 7)

    def check_migration(self, version):
        order = store.place_order(self.first, "before-migration", {self.notebook: 2}, self.prices)
        store.archive_product(self.notebook)
        with store.engine.begin() as connection:
            connection.exec_driver_sql("UPDATE products SET description = 'Existing description'")
            connection.exec_driver_sql("DROP INDEX product_seed_key")
            for column in ("category", "image_ref", "seed_key", "featured"):
                connection.exec_driver_sql(f"ALTER TABLE products DROP COLUMN {column}")
            if version == 1:
                connection.exec_driver_sql("ALTER TABLE products DROP COLUMN description")
            connection.exec_driver_sql(f"PRAGMA user_version={version}")
        store.initialize()
        store.initialize()
        notebook = store.cart_products([self.notebook])[self.notebook]
        self.assertEqual(notebook["description"], "" if version == 1 else "Existing description")
        self.assertEqual((notebook["id"], notebook["stock"], notebook["active"]), (self.notebook, 6, False))
        self.assertEqual((notebook["category"], notebook["image_ref"], notebook["featured"]),
                         (store.UNCATEGORIZED, "", False))
        self.assertEqual(store.receipt(order, self.first)[0]["total"], "₱51.00")
        self.assertEqual(store.receipt(order, self.first)[1][0]["sku"], "NB")

    def test_migration_from_version_one(self):
        self.check_migration(1)

    def test_migration_from_version_two(self):
        self.check_migration(2)

    def test_seed_rerun_preserves_edits_and_resolves_existing_sku(self):
        with store.write() as session:
            session.get(Product, self.pen).sku = "FL-GEL-PEN"
        seed.main()
        rows = [product for product in store.products() if product["image_ref"]]
        self.assertEqual(Counter(row["category"] for row in rows), dict.fromkeys(store.CATEGORIES, 5))
        self.assertEqual(sum(row["featured"] for row in rows), 4)
        assets = Path(__file__).resolve().parents[1] / "assets"
        for row in rows:
            with Image.open(assets / row["image_ref"]) as image:
                self.assertEqual(image.format, "WEBP")
                image.verify()

        gel = next(row for row in rows if row["image_ref"] == "catalog/gel-pen.webp")
        self.assertEqual(gel["sku"], "FL-GEL-PEN-2")
        with store.write() as session:
            product = session.get(Product, gel["id"])
            product.sku, product.name, product.stock_quantity, product.is_active = "GEL-EDITED", "Edited Pen", 1, False
        seed.main()
        self.assertEqual(len(store.products(admin=True)), 22)
        current = store.cart_products([gel["id"]])[gel["id"]]
        self.assertEqual((current["sku"], current["name"], current["stock"], current["active"]),
                         ("GEL-EDITED", "Edited Pen", 1, False))

    def test_product_photo_validation_and_restore(self):
        with self.assertRaisesRegex(store.StoreError, "JPEG, PNG, or WebP"):
            store.prepare_photo(b"not a photo")
        with self.assertRaisesRegex(store.StoreError, "up to 5 MB"):
            store.prepare_photo(b"x" * (store.PHOTO_LIMIT + 1))
        photo = BytesIO()
        Image.new("RGB", (3, 3), "blue").save(photo, "PNG")
        data = store.prepare_photo(photo.getvalue())
        form = {"sku": "PHOTO", "name": "Photo Product", "description": "Blue", "price": "75",
                "stock": "5", "low": "3", "high": "4", "category": store.CATEGORIES[1]}

        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            with self.assertRaises(OSError):
                store.save_product(0, form, photo=(folder / "missing", data))
            self.assertFalse(any(row["sku"] == "PHOTO" for row in store.products(admin=True)))

            def fail_commit(_connection):
                raise OSError("Commit failed")

            event.listen(store.engine, "commit", fail_commit, once=True)
            with self.assertRaisesRegex(OSError, "Commit failed"):
                store.save_product(0, form, photo=(folder, data))
            self.assertEqual(list(folder.iterdir()), [])
            self.assertFalse(any(row["sku"] == "PHOTO" for row in store.products(admin=True)))

            store.save_product(0, form, photo=(folder, data))
            row = next(row for row in store.products() if row["sku"] == "PHOTO")
            path = folder / row["image_ref"].removeprefix("upload:")
            self.assertEqual(path.read_bytes(), data)
            self.assertEqual(row["badge"], "Overstock")
            with self.assertRaisesRegex(store.StoreError, "already in use"):
                store.save_product(0, form, photo=(folder, data))
            self.assertEqual(list(folder.iterdir()), [path])
            store.archive_product(row["id"])
            self.assertNotIn(row["id"], [product["id"] for product in store.products()])
            store.set_product_active(row["id"], True)
            self.assertEqual(store.cart_products([row["id"]])[row["id"]], row)

    def test_retry_and_failed_cart_leave_stock_consistent(self):
        order = store.place_order(self.first, "retry", {self.notebook: 2}, self.prices)
        self.assertEqual(store.place_order(self.first, "retry", {}, {}), order)
        self.assertEqual(self.stock(self.notebook), 6)
        with self.assertRaisesRegex(store.StoreError, "Only 6 available for Pen"):
            store.place_order(self.first, "failed", {self.notebook: 2, self.pen: 7}, self.prices)
        self.assertEqual(self.stock(self.notebook), 6)
        self.assertEqual(len(store.orders()), 1)

    def test_price_change_requires_confirmation(self):
        with store.write() as session:
            session.get(Product, self.pen).unit_price_centavos = 1500
        with self.assertRaises(store.PriceChanged):
            store.place_order(self.first, "repriced", {self.pen: 1}, self.prices)
        self.assertEqual(self.stock(self.pen), 6)
        updated = self.prices | {self.pen: 1500}
        order = store.place_order(self.first, "repriced", {self.pen: 1}, updated)
        self.assertEqual(store.receipt(order, self.first)[0]["total"], "₱15.00")

    def test_two_buyers_race_for_last_unit(self):
        with store.write() as session:
            session.get(Product, self.notebook).stock_quantity = 1
        ready = Barrier(2)

        def buy(buyer):
            ready.wait(timeout=5)
            try:
                store.place_order(buyer, "race", {self.notebook: 1}, self.prices)
            except store.StoreError as exc:
                return str(exc)
            return "purchased"

        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(buy, [self.first, self.second]))
        self.assertCountEqual(results, ["purchased", "Only 0 available for Notebook. Adjust your cart."])
        self.assertEqual(self.stock(self.notebook), 0)
        self.assertEqual(len(store.orders()), 1)
