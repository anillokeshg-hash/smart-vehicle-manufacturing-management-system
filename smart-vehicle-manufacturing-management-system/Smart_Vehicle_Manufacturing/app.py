"""Smart Vehicle Manufacturing Management System (Flask + SQLite)."""
import os
import sqlite3

from flask import Flask, abort, flash, g, redirect, render_template_string, request, url_for
from jinja2 import DictLoader

app = Flask(__name__)
app.secret_key = "change-this-key"
app.config["DATABASE"] = os.path.join(os.path.dirname(os.path.abspath(__file__)), "factory.db")

STAGES = ["Planned", "Assembly", "Painting", "Quality Check", "Completed"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS parts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    stock INTEGER NOT NULL CHECK (stock >= 0),
    per_vehicle INTEGER NOT NULL CHECK (per_vehicle > 0),
    reorder_level INTEGER NOT NULL CHECK (reorder_level >= 0)
);
CREATE TABLE IF NOT EXISTS employees (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    role TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    model TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    supervisor_id INTEGER REFERENCES employees(id),
    stage TEXT NOT NULL DEFAULT 'Planned'
);
CREATE TABLE IF NOT EXISTS inspections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL REFERENCES orders(id),
    result TEXT NOT NULL,
    remarks TEXT,
    checked_at TEXT DEFAULT CURRENT_TIMESTAMP
);
"""


def db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_error):
    conn = g.pop("db", None)
    if conn:
        conn.close()


def init_db():
    with app.app_context():
        conn = db()
        conn.executescript(SCHEMA)
        # Sample data, added only to an empty database
        if conn.execute("SELECT COUNT(*) FROM parts").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO parts (name, stock, per_vehicle, reorder_level) VALUES (?,?,?,?)",
                [("Engine", 50, 1, 10), ("Tyre", 200, 4, 40),
                 ("Chassis", 50, 1, 10), ("Battery", 12, 1, 15)],
            )
            conn.executemany(
                "INSERT INTO employees (name, role) VALUES (?,?)",
                [("Ravi Kumar", "Supervisor"), ("Priya Sharma", "Quality Inspector")],
            )
        conn.commit()


# ---------- Templates ----------
BASE = """
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Smart Vehicle Manufacturing</title>
<style>
 body{font-family:Arial,sans-serif;margin:0;background:#f3f5f8;color:#1f2937}
 nav{background:#12355b;padding:14px 20px}
 nav a{color:#fff;margin-right:18px;text-decoration:none;font-weight:bold}
 main{max-width:950px;margin:auto;padding:20px}
 table{width:100%;border-collapse:collapse;background:#fff;margin-top:12px}
 th,td{border:1px solid #d6dbe1;padding:9px;text-align:left}
 th{background:#e5ebf3}
 .scroll{overflow-x:auto}
 form.box{background:#fff;padding:14px;border-radius:8px;display:flex;gap:10px;flex-wrap:wrap}
 input,select,button{padding:8px}
 button{background:#1d6fb8;color:#fff;border:0;border-radius:4px;cursor:pointer}
 .cards{display:flex;gap:14px;flex-wrap:wrap}
 .card{background:#fff;padding:18px;border-radius:8px;flex:1;min-width:160px}
 .card b{display:block;font-size:30px}
 .msg{background:#fff3cd;padding:10px;border-radius:6px}
 .low{color:#b42318;font-weight:bold}
</style>
</head>
<body>
<nav>
 <a href="{{ url_for('dashboard') }}">Dashboard</a>
 <a href="{{ url_for('parts') }}">Inventory</a>
 <a href="{{ url_for('employees') }}">Employees</a>
 <a href="{{ url_for('orders') }}">Production</a>
 <a href="{{ url_for('quality') }}">Quality</a>
</nav>
<main>
 {% for m in get_flashed_messages() %}<p class="msg">{{ m }}</p>{% endfor %}
 {% block content %}{% endblock %}
</main>
</body>
</html>
"""

DASHBOARD = """
{% extends "base" %}{% block content %}
<h1>Smart Vehicle Manufacturing Management System</h1>
<div class="cards">
 <div class="card">Total Orders<b>{{ total }}</b></div>
 <div class="card">In Progress<b>{{ active }}</b></div>
 <div class="card">Vehicles Completed<b>{{ built }}</b></div>
 <div class="card">Low Stock Parts<b>{{ low|length }}</b></div>
</div>
<h2>Low Stock Alerts</h2>
{% for p in low %}<p class="low">{{ p.name }}: only {{ p.stock }} left (reorder level {{ p.reorder_level }})</p>
{% else %}<p>All parts are sufficiently stocked.</p>{% endfor %}
{% endblock %}
"""

PARTS = """
{% extends "base" %}{% block content %}
<h1>Parts Inventory</h1>
<form class="box" method="post">
 <input name="name" placeholder="Part name" required>
 <input name="stock" type="number" min="0" placeholder="Stock" required>
 <input name="per_vehicle" type="number" min="1" placeholder="Qty per vehicle" required>
 <input name="reorder_level" type="number" min="0" placeholder="Reorder level" required>
 <button>Add Part</button>
</form>
<div class="scroll"><table>
<tr><th>Part</th><th>Stock</th><th>Per Vehicle</th><th>Reorder Level</th><th>Restock</th></tr>
{% for p in rows %}
<tr><td>{{ p.name }}</td>
<td class="{{ 'low' if p.stock <= p.reorder_level }}">{{ p.stock }}</td>
<td>{{ p.per_vehicle }}</td><td>{{ p.reorder_level }}</td>
<td><form method="post" action="{{ url_for('restock', part_id=p.id) }}">
<input name="amount" type="number" min="1" required> <button>Add</button></form></td></tr>
{% endfor %}
</table></div>
{% endblock %}
"""

EMPLOYEES = """
{% extends "base" %}{% block content %}
<h1>Employees</h1>
<form class="box" method="post">
 <input name="name" placeholder="Name" required>
 <select name="role">
  <option>Supervisor</option><option>Technician</option><option>Quality Inspector</option>
 </select>
 <button>Add Employee</button>
</form>
<div class="scroll"><table><tr><th>ID</th><th>Name</th><th>Role</th></tr>
{% for e in rows %}<tr><td>{{ e.id }}</td><td>{{ e.name }}</td><td>{{ e.role }}</td></tr>{% endfor %}
</table></div>
{% endblock %}
"""

ORDERS = """
{% extends "base" %}{% block content %}
<h1>Production Orders</h1>
<form class="box" method="post">
 <input name="model" placeholder="Vehicle model" required>
 <input name="quantity" type="number" min="1" placeholder="Quantity" required>
 <select name="supervisor_id" required>
  {% for s in supervisors %}<option value="{{ s.id }}">{{ s.name }}</option>{% endfor %}
 </select>
 <button>Create Order</button>
</form>
<div class="scroll"><table>
<tr><th>ID</th><th>Model</th><th>Qty</th><th>Supervisor</th><th>Stage</th><th>Action</th></tr>
{% for o in rows %}
<tr><td>{{ o.id }}</td><td>{{ o.model }}</td><td>{{ o.quantity }}</td>
<td>{{ o.supervisor or '-' }}</td><td>{{ o.stage }}</td>
<td>{% if o.stage in ['Planned', 'Assembly', 'Painting'] %}
<form method="post" action="{{ url_for('advance', order_id=o.id) }}"><button>Next Stage</button></form>
{% elif o.stage == 'Quality Check' %}<a href="{{ url_for('quality') }}">Inspect</a>
{% else %}Done{% endif %}</td></tr>
{% endfor %}
</table></div>
{% endblock %}
"""

QUALITY = """
{% extends "base" %}{% block content %}
<h1>Quality Inspection</h1>
{% if pending %}
<form class="box" method="post">
 <select name="order_id">
  {% for o in pending %}<option value="{{ o.id }}">Order {{ o.id }} - {{ o.model }}</option>{% endfor %}
 </select>
 <select name="result"><option>Pass</option><option>Fail</option></select>
 <input name="remarks" placeholder="Remarks">
 <button>Submit</button>
</form>
{% else %}<p>No orders are waiting for inspection.</p>{% endif %}
<div class="scroll"><table><tr><th>Order</th><th>Model</th><th>Result</th><th>Remarks</th><th>Date (UTC)</th></tr>
{% for i in rows %}<tr><td>{{ i.order_id }}</td><td>{{ i.model }}</td><td>{{ i.result }}</td>
<td>{{ i.remarks }}</td><td>{{ i.checked_at }}</td></tr>{% endfor %}
</table></div>
{% endblock %}
"""

app.jinja_loader = DictLoader({"base": BASE})


def page(template, **data):
    return render_template_string(template, **data)


def whole_number(field, minimum):
    """Read an integer from the form and reject invalid values."""
    try:
        value = int(request.form[field])
    except ValueError:
        abort(400)
    if not minimum <= value <= 1_000_000:
        abort(400)
    return value


def required_text(field):
    value = request.form[field].strip()
    if not value:
        abort(400)
    return value


# ---------- Routes ----------
@app.route("/")
def dashboard():
    one = lambda sql: db().execute(sql).fetchone()[0]
    return page(
        DASHBOARD,
        total=one("SELECT COUNT(*) FROM orders"),
        active=one("SELECT COUNT(*) FROM orders WHERE stage NOT IN ('Planned','Completed')"),
        built=one("SELECT COALESCE(SUM(quantity),0) FROM orders WHERE stage='Completed'"),
        low=db().execute("SELECT * FROM parts WHERE stock <= reorder_level").fetchall(),
    )


@app.route("/parts", methods=["GET", "POST"])
def parts():
    if request.method == "POST":
        values = (required_text("name"), whole_number("stock", 0),
                  whole_number("per_vehicle", 1), whole_number("reorder_level", 0))
        try:
            with db():
                db().execute(
                    "INSERT INTO parts (name, stock, per_vehicle, reorder_level) VALUES (?,?,?,?)", values)
            flash("Part added.")
        except sqlite3.IntegrityError:
            flash("A part with that name already exists.")
        return redirect(url_for("parts"))
    return page(PARTS, rows=db().execute("SELECT * FROM parts ORDER BY name").fetchall())


@app.post("/parts/<int:part_id>/restock")
def restock(part_id):
    amount = whole_number("amount", 1)
    with db():
        db().execute("UPDATE parts SET stock = stock + ? WHERE id = ?", (amount, part_id))
    flash("Stock updated.")
    return redirect(url_for("parts"))


@app.route("/employees", methods=["GET", "POST"])
def employees():
    if request.method == "POST":
        with db():
            db().execute("INSERT INTO employees (name, role) VALUES (?,?)",
                         (required_text("name"), required_text("role")))
        flash("Employee added.")
        return redirect(url_for("employees"))
    return page(EMPLOYEES, rows=db().execute("SELECT * FROM employees").fetchall())


@app.route("/orders", methods=["GET", "POST"])
def orders():
    if request.method == "POST":
        values = (required_text("model"), whole_number("quantity", 1),
                  whole_number("supervisor_id", 1))
        try:
            with db():
                db().execute("INSERT INTO orders (model, quantity, supervisor_id) VALUES (?,?,?)", values)
            flash("Production order created.")
        except sqlite3.IntegrityError:
            flash("Invalid supervisor.")
        return redirect(url_for("orders"))
    rows = db().execute(
        "SELECT o.*, e.name AS supervisor FROM orders o "
        "LEFT JOIN employees e ON e.id = o.supervisor_id ORDER BY o.id DESC").fetchall()
    supervisors = db().execute("SELECT * FROM employees WHERE role='Supervisor'").fetchall()
    return page(ORDERS, rows=rows, supervisors=supervisors)


@app.post("/orders/<int:order_id>/advance")
def advance(order_id):
    conn = db()
    with conn:  # commits on success, rolls back on error
        conn.execute("BEGIN IMMEDIATE")
        order = conn.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
        if order is None:
            abort(404)
        if order["stage"] not in STAGES[:3]:
            flash("This order cannot be advanced from here.")
            return redirect(url_for("orders"))
        # Parts are consumed once, when production starts
        if order["stage"] == "Planned":
            short = conn.execute("SELECT name FROM parts WHERE stock < per_vehicle * ?",
                                 (order["quantity"],)).fetchall()
            if short:
                flash("Not enough stock: " + ", ".join(p["name"] for p in short))
                return redirect(url_for("orders"))
            conn.execute("UPDATE parts SET stock = stock - per_vehicle * ?", (order["quantity"],))
        next_stage = STAGES[STAGES.index(order["stage"]) + 1]
        conn.execute("UPDATE orders SET stage=? WHERE id=?", (next_stage, order_id))
    flash(f"Order {order_id} moved to {next_stage}.")
    return redirect(url_for("orders"))


@app.route("/quality", methods=["GET", "POST"])
def quality():
    conn = db()
    if request.method == "POST":
        order_id = whole_number("order_id", 1)
        result = request.form["result"]
        if result not in ("Pass", "Fail"):
            abort(400)
        # Pass completes the order; Fail sends it back to Assembly for rework
        new_stage = "Completed" if result == "Pass" else "Assembly"
        with conn:
            changed = conn.execute(
                "UPDATE orders SET stage=? WHERE id=? AND stage='Quality Check'",
                (new_stage, order_id)).rowcount
            if changed:
                conn.execute("INSERT INTO inspections (order_id, result, remarks) VALUES (?,?,?)",
                             (order_id, result, request.form.get("remarks", "").strip()))
        flash("Inspection saved." if changed else "Order is not awaiting inspection.")
        return redirect(url_for("quality"))
    pending = conn.execute("SELECT * FROM orders WHERE stage='Quality Check'").fetchall()
    rows = conn.execute(
        "SELECT i.*, o.model FROM inspections i JOIN orders o ON o.id=i.order_id "
        "ORDER BY i.id DESC").fetchall()
    return page(QUALITY, pending=pending, rows=rows)


if __name__ == "__main__":
    init_db()
    app.run(debug=False)
