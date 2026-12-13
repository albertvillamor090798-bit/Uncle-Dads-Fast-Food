
from flask import Flask, request, jsonify
from flask_cors import CORS
import subprocess
import os
import sqlite3
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP

app = Flask(
    __name__,
    static_folder="../frontend",
    static_url_path=""
)

CORS(app)

# =============================================
# CONFIGURATION
# =============================================

PROJECT_FOLDER = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)

COBOL_FILE = os.path.join(
    PROJECT_FOLDER, "cobol", "order_processor.cob"
)

EXECUTABLE = "/tmp/uncle_dads_order"

DATABASE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "orders.db"
)

VAT_RATE = Decimal("0.03")

PRODUCTS = {
    1: {"name": "Uncle Dads Burger", "price": 99},
    2: {"name": "Cheese Burger", "price": 119},
    3: {"name": "Chicken Meal", "price": 149},
    4: {"name": "French Fries", "price": 59},
    5: {"name": "Spaghetti", "price": 89},
    6: {"name": "Iced Tea", "price": 39},
    7: {"name": "Chicken Nuggets", "price": 89},
    8: {"name": "Hotdog Sandwich", "price": 69},
    9: {"name": "Onion Rings", "price": 79},
    10: {"name": "Chocolate Milkshake", "price": 110}
}

DELIVERY_FEES = {
    "Makati City": 40,
    "Mandaluyong City": 50,
    "Pasay City": 50,
    "Taguig City": 60,
    "Pasig City": 60,
    "Manila City": 70,
    "Quezon City": 80
}


# =============================================
# DATABASE
# =============================================

def get_db():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database():

    connection = get_db()

    try:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_number TEXT UNIQUE,
                total REAL NOT NULL,
                item_count INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'Completed',
                created_at TEXT NOT NULL
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS order_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL,
                product_id INTEGER NOT NULL,
                product_name TEXT NOT NULL,
                price REAL NOT NULL,
                quantity INTEGER NOT NULL,
                subtotal REAL NOT NULL,
                FOREIGN KEY(order_id) REFERENCES orders(id)
            )
        """)

        # Add new billing columns to existing databases.
        existing_columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(orders)"
            ).fetchall()
        }

        new_columns = {
            "product_subtotal": "REAL NOT NULL DEFAULT 0",
            "delivery_fee": "REAL NOT NULL DEFAULT 0",
            "vat": "REAL NOT NULL DEFAULT 0",
            "delivery_location": "TEXT NOT NULL DEFAULT ''"
        }

        for column, definition in new_columns.items():
            if column not in existing_columns:
                connection.execute(
                    f"ALTER TABLE orders ADD COLUMN {column} {definition}"
                )

        connection.commit()
        print("Database initialized successfully!")

    finally:
        connection.close()


# =============================================
# HELPER FUNCTIONS
# =============================================

def money(value):
    return Decimal(str(value)).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )


def money_float(value):
    return float(money(value))


# =============================================
# HOMEPAGE
# =============================================

@app.route("/", methods=["GET"])
def homepage():
    return app.send_static_file("index.html")


@app.route("/api", methods=["GET"])
def home():
    return jsonify({
        "success": True,
        "message": "Uncle Dad's Fast Food API is running!"
    })


# =============================================
# DELIVERY LOCATIONS
# =============================================

@app.route("/api/delivery-locations", methods=["GET"])
def delivery_locations():

    return jsonify({
        "success": True,
        "locations": [
            {
                "name": location,
                "fee": fee
            }
            for location, fee in DELIVERY_FEES.items()
        ]
    })


# =============================================
# CHECKOUT
# =============================================

@app.route("/api/checkout", methods=["POST"])
def checkout():

    data = request.get_json(silent=True)

    if not data or not isinstance(data.get("items"), list):
        return jsonify({
            "success": False,
            "message": "Invalid order information."
        }), 400

    items = data["items"]

    if not 1 <= len(items) <= 10:
        return jsonify({
            "success": False,
            "message": "Order must contain 1 to 10 products."
        }), 400

    delivery_location = data.get("delivery_location")

    if delivery_location not in DELIVERY_FEES:
        return jsonify({
            "success": False,
            "message": "Please select a valid delivery location."
        }), 400

    delivery_fee = DELIVERY_FEES[delivery_location]

    product_subtotal = Decimal("0.00")
    total_items = 0
    validated_items = []
    seen_ids = set()

    order_input = [str(len(items))]

    for item in items:

        if not isinstance(item, dict):
            return jsonify({
                "success": False,
                "message": "Invalid product information."
            }), 400

        product_id = item.get("id")
        quantity = item.get("quantity")

        if type(product_id) is not int or product_id not in PRODUCTS:
            return jsonify({
                "success": False,
                "message": "Invalid product ID."
            }), 400

        if product_id in seen_ids:
            return jsonify({
                "success": False,
                "message": "Duplicate product in order."
            }), 400

        seen_ids.add(product_id)

        if type(quantity) is not int or not 1 <= quantity <= 99:
            return jsonify({
                "success": False,
                "message": "Invalid quantity."
            }), 400

        product = PRODUCTS[product_id]
        price = Decimal(str(product["price"]))
        item_subtotal = price * quantity

        product_subtotal += item_subtotal
        total_items += quantity

        validated_items.append({
            "id": product_id,
            "name": product["name"],
            "price": money_float(price),
            "quantity": quantity,
            "subtotal": money_float(item_subtotal)
        })

        order_input.extend([
            str(product_id),
            str(quantity)
        ])

    # Add delivery fee as the final COBOL input.
    order_input.append(str(delivery_fee))

    # Calculate expected billing amounts.
    taxable_amount = product_subtotal + Decimal(delivery_fee)

    expected_vat = money(taxable_amount * VAT_RATE)

    expected_total = money(taxable_amount + expected_vat)

    try:

        # =====================================
        # COMPILE COBOL
        # =====================================

        if not os.path.isfile(COBOL_FILE):
            return jsonify({
                "success": False,
                "message": "COBOL source file not found.",
                "error": COBOL_FILE
            }), 500

        compilation = subprocess.run(
            [
                "cobc",
                "-x",
                "-free",
                COBOL_FILE,
                "-o",
                EXECUTABLE
            ],
            capture_output=True,
            text=True,
            timeout=30
        )

        if compilation.returncode != 0:
            return jsonify({
                "success": False,
                "message": "COBOL compilation failed.",
                "error": compilation.stderr
            }), 500

        # =====================================
        # RUN COBOL
        # =====================================

        result = subprocess.run(
            [EXECUTABLE],
            input="\n".join(order_input) + "\n",
            capture_output=True,
            text=True,
            timeout=30
        )

        if result.returncode != 0:
            return jsonify({
                "success": False,
                "message": "COBOL execution failed.",
                "error": result.stderr
            }), 500

        cobol_output = result.stdout.strip()

        if not cobol_output.startswith("SUCCESS|"):
            return jsonify({
                "success": False,
                "message": cobol_output or "Order rejected."
            }), 400

        # COBOL returns:
        # SUCCESS|subtotal|delivery|vat|grand total

        parts = cobol_output.split("|")

        if len(parts) != 5:
            return jsonify({
                "success": False,
                "message": "Invalid response from COBOL."
            }), 500

        try:
            cobol_subtotal = money(parts[1].strip())
            cobol_delivery = money(parts[2].strip())
            cobol_vat = money(parts[3].strip())
            cobol_total = money(parts[4].strip())

        except Exception:
            return jsonify({
                "success": False,
                "message": "Unable to read COBOL billing result."
            }), 500

        # Verify COBOL calculations against Python.
        if (
            cobol_subtotal != money(product_subtotal)
            or cobol_delivery != money(delivery_fee)
            or cobol_vat != expected_vat
            or cobol_total != expected_total
        ):
            return jsonify({
                "success": False,
                "message": "Billing verification failed.",
                "expected_total": money_float(expected_total),
                "cobol_total": money_float(cobol_total)
            }), 500

        # =====================================
        # SAVE ORDER
        # =====================================

        created_at = datetime.now().astimezone().isoformat(
            timespec="seconds"
        )

        connection = get_db()

        try:

            cursor = connection.execute(
                """
                INSERT INTO orders (
                    order_number,
                    total,
                    item_count,
                    status,
                    created_at,
                    product_subtotal,
                    delivery_fee,
                    vat,
                    delivery_location
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    None,
                    money_float(cobol_total),
                    total_items,
                    "Completed",
                    created_at,
                    money_float(cobol_subtotal),
                    money_float(cobol_delivery),
                    money_float(cobol_vat),
                    delivery_location
                )
            )

            order_id = cursor.lastrowid
            order_number = f"ORD-{order_id:06d}"

            connection.execute(
                """
                UPDATE orders
                SET order_number = ?
                WHERE id = ?
                """,
                (order_number, order_id)
            )

            for item in validated_items:
                connection.execute(
                    """
                    INSERT INTO order_items (
                        order_id,
                        product_id,
                        product_name,
                        price,
                        quantity,
                        subtotal
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        order_id,
                        item["id"],
                        item["name"],
                        item["price"],
                        item["quantity"],
                        item["subtotal"]
                    )
                )

            connection.commit()

        except Exception:
            connection.rollback()
            raise

        finally:
            connection.close()

        # =====================================
        # SUCCESS RESPONSE
        # =====================================

        return jsonify({
            "success": True,
            "message": "Order processed successfully!",
            "order_id": order_id,
            "order_number": order_number,
            "created_at": created_at,
            "items": validated_items,
            "item_count": total_items,
            "product_subtotal": money_float(cobol_subtotal),
            "delivery_location": delivery_location,
            "delivery_fee": money_float(cobol_delivery),
            "vat_rate": 3,
            "vat": money_float(cobol_vat),
            "total": money_float(cobol_total),
            "status": "Completed"
        }), 200

    except FileNotFoundError as error:
        return jsonify({
            "success": False,
            "message": "COBOL compiler or executable not found.",
            "error": str(error)
        }), 500

    except subprocess.TimeoutExpired:
        return jsonify({
            "success": False,
            "message": "Order processing timed out."
        }), 500

    except Exception as error:
        app.logger.exception("Checkout error")
        return jsonify({
            "success": False,
            "message": "An unexpected error occurred.",
            "error": str(error)
        }), 500


# =============================================
# SALES DASHBOARD
# =============================================

@app.route("/api/dashboard", methods=["GET"])
def dashboard():

    connection = get_db()

    try:

        total_orders = connection.execute("""
            SELECT COUNT(*)
            FROM orders
            WHERE status = 'Completed'
        """).fetchone()[0]

        total_sales = connection.execute("""
            SELECT COALESCE(SUM(total), 0)
            FROM orders
            WHERE status = 'Completed'
        """).fetchone()[0]

        total_items_sold = connection.execute("""
            SELECT COALESCE(SUM(item_count), 0)
            FROM orders
            WHERE status = 'Completed'
        """).fetchone()[0]

        recent_orders = connection.execute("""
            SELECT
                id,
                order_number,
                created_at,
                item_count,
                total,
                status,
                delivery_location
            FROM orders
            WHERE status = 'Completed'
            ORDER BY id DESC
            LIMIT 50
        """).fetchall()

        orders = []

        for order in recent_orders:
            orders.append({
                "order_id": order["id"],
                "order_number": order["order_number"],
                "created_at": order["created_at"],
                "item_count": order["item_count"],
                "total": order["total"],
                "status": order["status"],
                "delivery_location": order["delivery_location"]
            })

        return jsonify({
            "success": True,
            "total_orders": total_orders,
            "total_sales": money_float(total_sales),
            "total_items_sold": total_items_sold,
            "orders": orders
        })

    except Exception as error:
        app.logger.exception("Dashboard error")
        return jsonify({
            "success": False,
            "message": "Unable to retrieve sales information.",
            "error": str(error)
        }), 500

    finally:
        connection.close()


# =============================================
# INDIVIDUAL ORDER DETAILS
# =============================================

@app.route("/api/orders/<int:order_id>", methods=["GET"])
def get_order(order_id):

    connection = get_db()

    try:

        order = connection.execute(
            "SELECT * FROM orders WHERE id = ?",
            (order_id,)
        ).fetchone()

        if not order:
            return jsonify({
                "success": False,
                "message": "Order not found."
            }), 404

        items = connection.execute(
            """
            SELECT
                product_id,
                product_name,
                price,
                quantity,
                subtotal
            FROM order_items
            WHERE order_id = ?
            """,
            (order_id,)
        ).fetchall()

        return jsonify({
            "success": True,
            "order": {
                "order_id": order["id"],
                "order_number": order["order_number"],
                "product_subtotal": order["product_subtotal"],
                "delivery_location": order["delivery_location"],
                "delivery_fee": order["delivery_fee"],
                "vat": order["vat"],
                "total": order["total"],
                "item_count": order["item_count"],
                "status": order["status"],
                "created_at": order["created_at"]
            },
            "items": [dict(item) for item in items]
        })

    except Exception as error:
        app.logger.exception("Order details error")
        return jsonify({
            "success": False,
            "message": "Unable to retrieve order details.",
            "error": str(error)
        }), 500

    finally:
        connection.close()


# =============================================
# START SERVER
# =============================================

if __name__ == "__main__":

    initialize_database()

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=True
    )
