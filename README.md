# Inventory & Orders

A local Reflex and SQLite storefront. Admins manage inventory and see incoming orders on their dashboard. Buyers shop with a separate cart and receive a receipt at checkout.

## Run locally on Windows

Open PowerShell in the project folder with Python 3.14 and uv available. The first setup needs access to the Python and frontend package registries.

```powershell
uv sync --locked
.\.venv\Scripts\python.exe -m reflexapp.seed
.\.venv\Scripts\reflex.exe run --env prod --single-port
```

If you use pip, run `python -m pip install -r requirements.txt` in a Python 3.14 virtual environment, then run `python -m reflexapp.seed` and `reflex run --env prod --single-port` from the project folder.

If Bun reports a linking error on Windows, use Node.js and set `$env:REFLEX_USE_NPM = "true"` before starting Reflex. [Reflex environment variables](https://reflex.dev/docs/api-reference/environment-variables/)

Open the loopback URL printed by Reflex. Select **Log in**, then choose **Buyer login** or **Admin login** for the demo account you want to use.

| Role | Username | Demo password |
| --- | --- | --- |
| Admin | `admin` | `AdminDemo!2026` |
| Buyer | `buyer1` | `BuyerOne!2026` |
| Buyer | `buyer2` | `BuyerTwo!2026` |

Use a regular window and a private window to see the Admin and Buyer views at the same time. Sessions and live notifications run in one local Reflex process. The demo sessions last eight hours or until logout or server restart.

The seed command and app startup automatically add the description column to older databases. Use **Edit** to fill in descriptions for existing products. Set `$env:INVENTORY_DB = "$PWD\inventory-demo.db"` before seeding and starting Reflex to use a separate demo database. A fresh database contains eight notebooks at ₱25.50 and six pens at ₱12.00.

New products default to **Out of stock** at zero units, **Low stock** from 1 to 9, **In stock** from 10 to 100, and **Overstock** above 100. Admins can adjust the low and high thresholds per product.

## Verify the app

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\reflex.exe compile --dry
```

1. As a Buyer, visit `/inventory`. The app returns you to the catalog.
2. As Admin, create a product with a description and edit its details. Archive it and check that its row stays on the dashboard with an **Archived** badge while its storefront card disappears.
3. As a Buyer, add two notebooks and one pen. Use the quantity buttons and remove the pen. Check that the cart shows ₱51.00 for two notebooks.
4. Keep the Admin dashboard open and check out in the Buyer window. The Buyer sees a ₱51.00 receipt and an empty cart. Notebook stock drops from eight to six and the order appears under **Incoming orders** on the open dashboard.

## Follow a checkout through the code

The cart in `reflexapp/pages/storefront.py` calls `InventoryState.checkout`. The event checks the session and passes the cart and submission ID to `place_order` in `reflexapp/store.py`. SQLite saves the order, receipt lines, and stock deductions in one transaction. After the commit, a Reflex background event refreshes inventory and order data for connected Admin sessions over WebSockets.
