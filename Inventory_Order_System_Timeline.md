# Inventory and Order System Development Timeline

A hands-on guide for a junior developer building a local web app with Python Reflex and SQLite. Your first end-to-end demonstration is simple: a user buys two notebooks, sees the correct total, and an admin watching in another browser sees one new order and two fewer notebooks without refreshing. Build toward that demonstration one day at a time.

## Schedule at a glance

Allow **10 working days at roughly 3–5 focused hours per day**. This is a planning estimate for one developer who knows basic Python and is learning Reflex. Give checkout and live updates extra time if their tests need it. The project runs on one computer with one local application process and one SQLite file.

| Day | Focus | What you should be able to demonstrate |
| --- | --- | --- |
| 1 | Local setup and screen map | Open the app on localhost and identify the owner of every screen. |
| 2 | Data model and sample records | Restart the app and find the same accounts and products. |
| 3 | Authentication and roles | Open a protected address directly and see the correct result for each role. |
| 4 | Admin inventory | Create, read, edit, and delete an item through the admin screen. |
| 5 | Stock badges and catalog | Change an item's stock across a threshold and explain its badge. |
| 6 | User cart | Add, change, and remove items while watching the total recalculate. |
| 7 | Checkout | Turn one cart into exactly one order, even after a repeated submission. |
| 8 | Live updates and order management | Watch a purchase appear in an open admin session and mark it fulfilled. |
| 9 | Failure cases and interface feedback | Demonstrate a last-unit race, a rejected cart, and recovery. |
| 10 | Independent walkthrough and handoff | Repeat the acceptance tests and explain the result of each one. |

At the end of each day, record the expected result, the observed result, and one piece of evidence, such as an order ID, a before-and-after quantity, or a screenshot. If a checkpoint fails, repeat the smallest failing example before adding the next feature.

## Week 1 — Build the inventory the user will buy from

### Day 1 — Set up the app and map the screens

Create an isolated Python environment, select a supported Reflex version, and record the Python and Reflex versions you actually use. Follow the installation steps for that version. Start the starter app on localhost and confirm it still opens after stopping and restarting it. Configure local access for both the frontend and backend.

Sketch the login page, inventory editor, admin order list, catalog, cart, and order confirmation. Use this permission table when wiring both the pages and their actions.

| Screen or action | Signed out | User | Admin |
| --- | --- | --- | --- |
| Login | Can sign in | Goes to catalog | Goes to inventory |
| Catalog, cart, checkout | Goes to login | Can shop with own cart | Goes to admin inventory |
| Order confirmation | Goes to login | Can read own order only | Can inspect orders in admin view |
| Inventory editor and order management | Goes to login | Goes to catalog | Can view and manage |

**Checkpoint.** Trace two journeys on your sketch. Start one at login and the other at a bookmarked admin address. For each, say which screen appears before the app has finished checking the session.

### Day 2 — Decide what SQLite remembers

Draw the relationships before creating tables. One account can place many orders. An order contains one or more lines. The same product can appear on lines from different orders. An order line records what the buyer agreed to pay.

| Record | Fields to plan | Rule to preserve |
| --- | --- | --- |
| Account | ID, unique username, password hash, role | Only admin and user are valid roles. |
| Product | ID, unique SKU, name, unit price, units on hand, low and high thresholds, active flag | Stock is a nonnegative whole number. The high threshold exceeds the low threshold. |
| Order | ID, buyer ID, submission ID, creation time, total, status | A buyer's checkout attempt can create only one order. Enforce that uniqueness in SQLite. |
| Order line | Order ID, product ID, item name and SKU at purchase, unit price at purchase, quantity | A past receipt keeps the original price and item details. Quantity is a positive whole number. |

Store prices and totals in integer minor units, such as centavos. Format them as pesos for display in this guide's examples. Enforce required fields, uniqueness, valid ranges, and relationships in the database as well as in forms. Enable SQLite foreign-key enforcement for each connection. Apply your first migration and make sure the migration tool and the running app use the same local file.

Create an admin and two regular test accounts. Seed a Notebook at ₱25.50 with 8 units and a Pen at ₱12.00 with 6 units. Give both a low threshold of 3 and a high threshold of 10. Use a disposable local test database when a test needs these exact starting values.

**Checkpoint.** Restart the app, retrieve both products, and explain which fields an admin could edit tomorrow without changing yesterday's receipt.

### Day 3 — Protect routes and the events behind them

Use a maintained password-hashing library to store and verify salted password hashes. On successful sign-in, establish a server-validated session tied to the account. Keep the identity and role in server-controlled state. Show a neutral loading view while resolving the session on a page load or refresh. Load protected data only after checking permission.

Use the same authorization decision when a protected event runs. An admin inventory write checks the current admin role. A checkout gets its buyer from the authenticated session. A receipt lookup checks ownership before returning any details. On logout, invalidate the session and clear role-specific data, including the cart. Choose a session lifetime and document when the user must sign in again.

**Checkpoint.** Use separate browser profiles for admin and user. Follow the permission table, including a pasted admin address and Back after logout. With a handler-level test, verify that an inventory change requested under a regular user's session is denied and the stored item stays the same. Confirm that one user cannot read the second user's receipt once orders exist.

### Day 4 — Build admin inventory through Reflex State

Start with one product and one complete edit. Let a State event load the product, validate the submitted fields, save the change, then reload the saved row. Build create, list, detail, and delete around that same sequence. Keep unsaved form input separate from the displayed row so Cancel really discards the edit.

Reject a blank name, a repeated SKU, a negative price or stock count, fractional stock, and invalid thresholds. Use a confirmation dialog that names the item being deleted. Permanently delete a product that has never been ordered. For a product referenced by an order, offer to archive it instead and identify that action by name. An archived product disappears from the catalog and remains available in old receipts.

**Checkpoint.** Create a test item, reload, edit it, cancel a second edit, and delete it. Reopen the list after each save. Try a duplicate SKU and confirm the form explains the problem while preserving the other fields.

### Day 5 — Make stock levels readable

Use a single derived stock rule anywhere a product appears. The table gives the project defaults. Test the boundaries before choosing badge colors. Show the label and available quantity together so the meaning is clear in grayscale.

| Units available | Badge | Example with thresholds 3 and 10 |
| --- | --- | --- |
| Zero | Out of stock | 0 |
| Positive and at or below the low threshold | Low stock | 1 to 3 |
| Above the low threshold through the high threshold | In stock | 4 to 10 |
| Above the high threshold | Overstock | 11 or more |

Build a catalog with standard Reflex cards or a table, a badge, a price, and an Add to cart button. Disable adding an out-of-stock item. Recalculate badges after stock edits and checkout.

**Checkpoint.** Change stock through 0, 1, 3, 4, 10, and 11. Check each label. Then change the thresholds while holding stock constant and confirm the label follows the new limits.

## Week 2 — Complete and verify the order flow

### Day 6 — Give each user a cart with live totals

Keep a cart in the signed-in user's own session. Identify products by their stable IDs. Adding a product twice should increase the quantity on one line. Provide quantity editing and a separate Remove action. Decide how the form handles an empty quantity while someone is typing. Accept only a positive whole number when they confirm the edit, and explain any rejected value.

Derive line subtotals and the cart total from the current lines. A user adding to a cart does not reserve or deduct stock. Build the empty-cart view and disable checkout until the cart has a valid line.

**Checkpoint.** Add two notebooks and one pen. Expect **₱63.00**. Reduce notebooks to one and expect **₱37.50**. Remove the pen and expect **₱25.50**. Verify inventory still shows 8 notebooks and a second user opens an empty cart.

### Day 7 — Make checkout one database operation

Walk through a two-item purchase on paper. If the pen sells out while the buyer is reviewing the cart, what should happen to the notebooks? Use that answer to define your transaction, the set of changes SQLite saves or reverses together.

1. Give each checkout attempt a stable submission ID. Reuse it if the same submission is retried. Disable the submit button and show progress while it is pending.
2. Verify the session and buyer. Check for an already completed attempt and return its existing confirmation. Load current product records, prices, availability, and quantities on the server. If a displayed price changed, show the revised total and ask the user to confirm it.
3. In one short write transaction, validate all lines, deduct each quantity only when enough stock remains, and check that each deduction succeeded. Save the order and its lines with the accepted prices. Treat a duplicate submission as the same purchase.
4. If a line fails or the database is busy, roll back the attempt. Preserve the cart, explain what the user can change or retry, and release the busy indicator. After a successful commit, show the order ID and total, clear the purchased cart, and notify the live views.

**Checkpoint.** Buy two notebooks from a fresh stock of 8. Expect one ₱51.00 order and 6 units left. Repeat the same submission and check for the same order ID and stock count. Next, make the second line of a two-line cart unavailable and verify that the first line's stock and the order count both stay unchanged.

### Day 8 — Update a second browser and manage the order

Reflex gives each client its own State. SQLite holds the shared order, but saving the order does not itself update the admin's open page. Use a small change notification inside the single local server process. Send it **after the transaction commits**. Send a change signal only. Each authorized view reads the details it is allowed to see.

For a first implementation, have each live view register one listener and load a fresh snapshot when it opens. Register before the initial read so a checkout during startup is observed. When a signal arrives, the listener reads a fresh snapshot from SQLite and updates its own Reflex State using the framework's background-event locking rules. Wait for signals outside that lock. Stop the listener on departure or disconnect, prevent duplicates on revisit, and read a fresh snapshot after reconnecting. Apply the same notification rule after admin inventory edits.

Build the admin order list with order ID, buyer, total, time, and status. Let the admin open the lines and move a **Placed** order to **Fulfilled** once. Fulfillment changes the status only. Stock was deducted at checkout.

**Checkpoint.** Keep the admin order list open in one browser window and inventory open in another. Buy two notebooks in a separate user profile. Without clicking or reloading either admin view, verify that both show the committed change. Use **within one second on the same machine** as a suggested acceptance target. Fulfill the order, then reconnect an admin view and confirm the saved status and stock.

### Day 9 — Exercise failures and refine feedback

| Action or condition | What the person using the app should see |
| --- | --- |
| Sign in or sign out | The correct landing page and a short confirmation. Invalid credentials leave the form available with a general error. |
| Create, edit, delete, or archive | A toast naming the saved action. Cancel returns to the previous view with the item intact. |
| Add, adjust, or remove a cart line | Updated quantity and total, with a brief confirmation. Invalid input shows a message beside the field. |
| Checkout succeeds or fails | A receipt with order ID on success. On failure, the cart stays visible with the affected line and a next step. |
| Stock or order status changes | A text badge with the new status. The admin sees confirmation after fulfilling an order. |

Use standard Reflex inputs with labels, buttons for actions, alerts or dialogs for confirmation, badges for status, and toasts for short-lived feedback. Keep important errors visible long enough to correct them. Check keyboard navigation, visible focus, narrow windows, and loading and empty states.

**Checkpoint.** Set stock to one and let two regular users attempt to buy it at nearly the same time. Exactly one should receive a receipt. The other should see that the item is unavailable, and the admin should see one order and zero units. Check the server logs for unhandled state errors during this test and during rapid quantity edits.

### Day 10 — Review the architecture and hand off the app

Trace one button press from the screen to the State event, through the database operation, and back to both browser sessions. Use the following ownership map during review.

| Part | Responsibility | Review question |
| --- | --- | --- |
| Pages and reusable UI components | Arrange screens, display values, and bind user actions to events. | Can the same stock badge appear in the catalog and admin table? |
| Reflex State classes | Own session identity, inventory forms, cart inputs, and admin order views in focused classes. | Can you name the class responsible for a quantity edit? |
| Database models and operations | Own relationships, constraints, short-lived database sessions, and the checkout transaction. | Where is the one operation that saves an entire purchase? |
| Derived values and live updates | Calculate totals and badges once. Signal committed changes and reload authorized views. | What wakes the admin's screen after checkout? |

Annotate State fields, collections, event arguments, derived values, and helper results with meaningful types. Keep database connections and live ORM records out of browser-facing state. Review names and module boundaries with the junior. Ask them to show where they would change a stock rule and how they would test its effect.

**Final walkthrough.** Run all six checks below on the local app. Record a pass or failure and the evidence for each. Include local startup, test-account setup, and sample-data reset instructions in the junior's handoff notes.

- [ ] **Access.** Signed-out and wrong-role visits follow the route matrix. Protected events reject an unauthorized session, logout clears private data, and one buyer cannot open another's receipt.
- [ ] **Inventory.** All four CRUD operations survive a reload. Archiving a purchased item preserves its receipt. Boundary quantities and threshold edits produce the expected badges.
- [ ] **Cart.** The Day 6 totals match, the two users' carts stay separate, and invalid edits or rapid clicks produce clear feedback without an unhandled error.
- [ ] **Order integrity.** A retry returns the original receipt. A rejected multi-item order leaves all stock intact. A last-unit race creates one order.
- [ ] **Live updates.** With admin and buyer views already open, checkout updates stock and the order list automatically. Fulfillment leaves stock unchanged, and reconnecting restores current data.
- [ ] **Architecture and usability.** The junior can trace checkout across modules, identify the typed State fields, and complete both role journeys using labeled controls and visible feedback.

## How to use this guide with an AI mentor

**Junior's prompt.** “I am on Day __. I expected __. I observed __. My smallest repeatable example is __. I already checked __. My Reflex version is __. Explain the concept, give me one hint, and suggest a test I can run myself. Leave the implementation to me.”

**Mentor's role.** Start from the day's checkpoint. Ask for the smallest missing observation, explain the relevant concept in plain language, and give one diagnostic step at a time. Keep replies code-free, including pseudocode and ready-made functions. Ask the junior to predict the outcome, run the check, and report what changed. Preserve the local Reflex and SQLite scope when suggesting a fix.

| If the junior reports this symptom | Ask this first | Evidence that narrows the cause |
| --- | --- | --- |
| “The admin sees the order only after refreshing.” | Does a manual reload show the correct order and quantity? | If yes, follow the post-commit signal and the admin listener. If no, inspect the saved transaction and database file. |
| “Checkout deducted stock twice.” | Did the two confirmations have the same submission ID and order ID? | Compare the request identity, saved order count, and stock before and after the retry. |
| “The cart total is wrong after an edit.” | Which line subtotal first differs from a hand calculation? | Compare quantity and price in minor units, then trace the computed total. |
| “A user can see an admin page.” | Is the user seeing navigation, previously loaded data, or an authorized database result? | Check the route guard, the loading view, and the server-side permission check separately. |

## Technical references

Use the documentation that matches the installed Reflex version. These references explain the framework behavior and database guarantees behind the checkpoints.

- Local setup and database configuration — [Reflex installation](https://reflex.dev/docs/getting-started/installation/) and [database overview](https://reflex.dev/docs/database/overview/).
- Client-specific state, route checks, and live listeners — [Reflex State overview](https://reflex.dev/docs/state/overview/), [event triggers](https://reflex.dev/docs/api-reference/event-triggers/), and [background events](https://reflex.dev/docs/events/background-events/).
- Checkout consistency and concurrent writers — [SQLite transactions](https://www.sqlite.org/lang_transaction.html) and [isolation in SQLite](https://sqlite.org/isolation.html).
- Login and server-side permissions — [OWASP password storage guidance](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) and [OWASP authorization guidance](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).
