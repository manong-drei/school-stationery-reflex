# Folio

A local Reflex and SQLite stationery store. Admins manage inventory and see incoming orders on their dashboard. Buyers browse four product categories, shop with a separate cart, and receive a receipt at checkout.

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
| Admin | `admin1` | `password123` |
| Buyer | `user1` | `password123` |

Use a regular window and a private window to see the Admin and Buyer views at the same time. Sessions and live notifications run in one local Reflex process. The demo sessions last eight hours or until logout or server restart.

App startup and the seed command migrate older databases. The seed command adds 20 photographed stationery products, including four featured items. It preserves edits, stock, and archive status when rerun. Existing products without photos display a placeholder. Set `$env:INVENTORY_DB = "$PWD\inventory-demo.db"` before seeding and starting Reflex to use a separate demo database.

To add a product photo, choose a JPEG, PNG, or WebP up to 5 MB, click **Attach photo**, then save the product. Reflex stores validated photos in `uploaded_files/` by default. Keep this directory with the SQLite database when moving local demo data.

New products default to **Out of stock** at zero units, **Low stock** from 1 to 9, **In stock** from 10 to 100, and **Overstock** above 100. Admins can adjust the low and high thresholds per product.

## Verify the app

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\reflex.exe compile --dry
```

1. As a Buyer, visit `/inventory`. The app returns you to the catalog.
2. As Admin, create a product with a category and a photo. Find it by SKU, edit it, and archive it. Its inventory row gets an **Archived** badge and its storefront card disappears. Click **Unarchive** to restore it.
3. As a Buyer, add a Navy Gel Pen and increase the quantity to two. Check that the cart shows ₱130.00.
4. Keep the Admin dashboard open and check out in the Buyer window. The Buyer sees a ₱130.00 receipt and an empty cart. In a fresh demo database, the Navy Gel Pen drops from five units to three, changes from **Overstock** to **Low stock**, and the order appears under **Incoming orders** on the open dashboard.

## Follow a checkout through the code

The cart in `reflexapp/pages/storefront.py` calls `InventoryState.checkout`. The event checks the session and passes the cart and submission ID to `place_order` in `reflexapp/store.py`. SQLite saves the order, receipt lines, and stock deductions in one transaction. After the commit, a Reflex background event refreshes inventory and order data for connected Admin sessions over WebSockets.
