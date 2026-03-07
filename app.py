import os
import json
import sqlite3
import hashlib
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, jsonify, session, redirect, url_for, send_from_directory

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'powerenough-invoice-secret-key-2026')

# Use persistent disk on Render, local path for development
if os.environ.get('RENDER'):
    DATA_DIR = '/opt/render/project/data'
    os.makedirs(DATA_DIR, exist_ok=True)
    DB_PATH = os.path.join(DATA_DIR, 'invoices.db')
else:
    DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'invoices.db')

# ─── Admin credentials (change these!) ───
ADMIN_USERNAME = 'ambadi'
ADMIN_PASSWORD_HASH = hashlib.sha256('Ambadi@2025'.encode()).hexdigest()


# ─── Database ─────────────────────────────
def get_db():
    """Get a database connection."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Initialize the database tables."""
    conn = get_db()
    conn.execute('''
        CREATE TABLE IF NOT EXISTS invoices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            invoice_number TEXT NOT NULL,
            invoice_date TEXT NOT NULL,
            customer_name TEXT NOT NULL,
            customer_data TEXT NOT NULL,
            items_data TEXT NOT NULL,
            subtotal REAL DEFAULT 0,
            shipping REAL DEFAULT 0,
            grand_total REAL DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.execute('''
        CREATE TABLE IF NOT EXISTS invoice_counter (
            id INTEGER PRIMARY KEY,
            counter INTEGER NOT NULL DEFAULT 18756
        )
    ''')
    # Initialize counter if empty
    row = conn.execute('SELECT counter FROM invoice_counter WHERE id = 1').fetchone()
    if row is None:
        conn.execute('INSERT INTO invoice_counter (id, counter) VALUES (1, 18756)')
    conn.commit()
    conn.close()


def get_next_invoice_number():
    """Get and increment the invoice counter."""
    conn = get_db()
    row = conn.execute('SELECT counter FROM invoice_counter WHERE id = 1').fetchone()
    next_num = (row['counter'] if row else 18756) + 1
    conn.execute('UPDATE invoice_counter SET counter = ? WHERE id = 1', (next_num,))
    conn.commit()
    conn.close()
    return next_num


def get_current_invoice_number():
    """Get current invoice number without incrementing."""
    conn = get_db()
    row = conn.execute('SELECT counter FROM invoice_counter WHERE id = 1').fetchone()
    conn.close()
    return (row['counter'] if row else 18756) + 1


def save_invoice(invoice_number, invoice_date, customer, items, subtotal, shipping, grand_total):
    """Save invoice to DB, keep only last 20."""
    conn = get_db()
    conn.execute('''
        INSERT INTO invoices (invoice_number, invoice_date, customer_name, customer_data, items_data, subtotal, shipping, grand_total)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        str(invoice_number),
        invoice_date,
        customer.get('name', ''),
        json.dumps(customer),
        json.dumps(items),
        subtotal,
        shipping,
        grand_total,
    ))
    # Update counter
    conn.execute('UPDATE invoice_counter SET counter = ? WHERE id = 1', (int(invoice_number),))
    # Delete oldest if more than 20
    conn.execute('''
        DELETE FROM invoices WHERE id NOT IN (
            SELECT id FROM invoices ORDER BY created_at DESC LIMIT 20
        )
    ''')
    conn.commit()
    conn.close()


def get_recent_invoices():
    """Get last 20 invoices."""
    conn = get_db()
    rows = conn.execute(
        'SELECT invoice_number, invoice_date, customer_name, grand_total, created_at FROM invoices ORDER BY created_at DESC LIMIT 20'
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ─── Auth ─────────────────────────────────
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('logged_in'):
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated


@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        username = request.form.get('username', '')
        password = request.form.get('password', '')
        password_hash = hashlib.sha256(password.encode()).hexdigest()

        if username == ADMIN_USERNAME and password_hash == ADMIN_PASSWORD_HASH:
            session['logged_in'] = True
            return redirect(url_for('index'))
        else:
            error = 'Invalid username or password'

    return render_template('login.html', error=error)


@app.route('/logout')
def logout():
    session.pop('logged_in', None)
    return redirect(url_for('login'))


# ─── Routes ───────────────────────────────
@app.route('/')
@login_required
def index():
    """Serve the admin form page."""
    invoice_number = get_current_invoice_number()
    today = datetime.now().strftime('%Y-%m-%d')  # HTML date input format
    today_display = datetime.now().strftime('%d-%m-%Y')
    recent = get_recent_invoices()
    return render_template('index.html', invoice_number=invoice_number, today=today, today_display=today_display, recent_invoices=recent)


@app.route('/generate', methods=['POST'])
@login_required
def generate():
    """Render the invoice as a standalone page for PDF generation."""
    data = request.get_json()

    invoice_number = data.get('invoice_number', get_next_invoice_number())
    invoice_date = data.get('invoice_date', datetime.now().strftime('%d-%m-%Y'))

    customer = {
        'name': data.get('customer_name', ''),
        'address': data.get('customer_address', ''),
        'phone': data.get('customer_phone', ''),
        'email': data.get('customer_email', ''),
        'gst_no': data.get('customer_gst', ''),
    }

    items = data.get('items', [])
    subtotal = sum(float(item.get('total', 0)) for item in items)
    shipping = float(data.get('shipping', 0))
    grand_total = subtotal + shipping
    empty_rows = max(0, 6 - len(items))

    # Save to database
    save_invoice(invoice_number, invoice_date, customer, items, subtotal, shipping, grand_total)

    # Build filename: CustomerName_DD-MM-YYYY
    safe_name = customer['name'].strip().replace(' ', '_')
    filename = f"{safe_name}_{invoice_date}"

    html = render_template(
        'invoice_pdf.html',
        invoice_number=invoice_number,
        invoice_date=invoice_date,
        customer=customer,
        items=items,
        subtotal=subtotal,
        shipping=shipping,
        grand_total=grand_total,
        empty_rows=empty_rows,
        pdf_filename=filename,
    )

    return html


@app.route('/api/invoices')
@login_required
def api_invoices():
    """Return recent invoices as JSON."""
    return jsonify(get_recent_invoices())


@app.route('/redownload/<invoice_number>')
@login_required
def redownload(invoice_number):
    """Re-render a previously generated invoice for PDF download."""
    conn = get_db()
    row = conn.execute(
        'SELECT * FROM invoices WHERE invoice_number = ? ORDER BY created_at DESC LIMIT 1',
        (str(invoice_number),)
    ).fetchone()
    conn.close()

    if not row:
        return 'Invoice not found', 404

    customer = json.loads(row['customer_data'])
    items = json.loads(row['items_data'])
    empty_rows = max(0, 6 - len(items))
    safe_name = customer.get('name', 'Invoice').strip().replace(' ', '_')
    filename = f"{safe_name}_{row['invoice_date']}"

    return render_template(
        'invoice_pdf.html',
        invoice_number=row['invoice_number'],
        invoice_date=row['invoice_date'],
        customer=customer,
        items=items,
        subtotal=row['subtotal'],
        shipping=row['shipping'],
        grand_total=row['grand_total'],
        empty_rows=empty_rows,
        pdf_filename=filename,
    )


# ─── PWA ──────────────────────────────────
@app.route('/service-worker.js')
def service_worker():
    return send_from_directory(app.static_folder, 'service-worker.js',
                               mimetype='application/javascript')


@app.route('/manifest.json')
def manifest():
    return send_from_directory(app.static_folder, 'manifest.json',
                               mimetype='application/manifest+json')


# ─── Init ─────────────────────────────────
init_db()

if __name__ == '__main__':
    app.run(debug=True, port=5000)
