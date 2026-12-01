"""
CampusProcure — College Procurement Management System
Flask + SQLAlchemy + SQLite prototype.

Roles: requester (staff), officer (procurement cell), admin (approver / head).
"""
import logging
import os
import secrets
import sys
from datetime import datetime
from functools import wraps
from pathlib import Path

from flask import (Flask, render_template, request, redirect, url_for, session,
                   flash, abort)
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

BUILD = "v1.1-standalone · 2026-11-30"
APP_NAME = "CampusProcure"


def _default_data_dir() -> Path:
    override = os.environ.get("CAMPUSPROCURE_DATA_DIR", "").strip()
    if override:
        return Path(override).expanduser()
    if sys.platform.startswith("win"):
        base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
        if base:
            return Path(base) / APP_NAME
    xdg = os.environ.get("XDG_DATA_HOME", "").strip()
    if xdg:
        return Path(xdg).expanduser() / "campusprocure"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_NAME
    return Path.home() / ".local" / "share" / "campusprocure"


DATA_DIR = _default_data_dir()
DATA_DIR.mkdir(parents=True, exist_ok=True)
(DATA_DIR / "logs").mkdir(parents=True, exist_ok=True)


def _load_or_create_secret_key() -> str:
    env_key = os.environ.get("SECRET_KEY", "").strip()
    if env_key:
        return env_key
    key_path = DATA_DIR / "secret.key"
    if key_path.exists():
        key = key_path.read_text(encoding="utf-8").strip()
        if key:
            return key
    key = secrets.token_hex(32)
    try:
        key_path.write_text(key, encoding="utf-8")
        try:
            os.chmod(key_path, 0o600)
        except OSError:
            pass
    except OSError:
        # Fall back to an ephemeral key if the data dir is not writable.
        return secrets.token_hex(32)
    return key


def _resolve_database_url() -> str:
    database_url = os.environ.get("DATABASE_URL", "").strip()
    if not database_url:
        db_path = DATA_DIR / "procurement.db"
        database_url = f"sqlite:///{db_path.as_posix()}"
    if database_url.startswith("postgres://"):
        database_url = database_url.replace("postgres://", "postgresql://", 1)
    return database_url


def _configure_logging() -> None:
    log_path = DATA_DIR / "logs" / "campusprocure.log"
    root = logging.getLogger()
    if root.handlers:
        return
    root.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    fh = logging.FileHandler(log_path, encoding="utf-8")
    fh.setFormatter(fmt)
    root.addHandler(fh)
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    root.addHandler(sh)


_configure_logging()

app = Flask(__name__)
app.config["APP_NAME"] = APP_NAME
app.config["DATA_DIR"] = str(DATA_DIR)
app.config["SECRET_KEY"] = _load_or_create_secret_key()
app.config["SQLALCHEMY_DATABASE_URI"] = _resolve_database_url()
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)

STATUSES = ["Submitted", "Under Review", "Approved", "Rejected", "Ordered", "Received"]
PO_STATUSES = ["Issued", "Received", "Cancelled"]


# ----------------------------------------------------------------- models
class Department(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, unique=True)
    code = db.Column(db.String(12), nullable=False, unique=True)
    budget_annual = db.Column(db.Integer, nullable=False, default=0)
    budget_used = db.Column(db.Integer, nullable=False, default=0)

    @property
    def available(self):
        return max(0, (self.budget_annual or 0) - (self.budget_used or 0))


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="requester")
    department_id = db.Column(db.Integer, db.ForeignKey("department.id"))

    department = db.relationship("Department", backref="users")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Vendor(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(140), nullable=False)
    email = db.Column(db.String(120), default="")
    phone = db.Column(db.String(30), default="")
    gstin = db.Column(db.String(20), default="")
    category = db.Column(db.String(60), default="General")
    status = db.Column(db.String(20), default="Active")


class Requisition(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    requester_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    department_id = db.Column(db.Integer, db.ForeignKey("department.id"), nullable=False)
    title = db.Column(db.String(160), nullable=False)
    justification = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(60), default="General")
    estimated_cost = db.Column(db.Integer, nullable=False, default=0)
    needed_by = db.Column(db.String(30), default="")
    status = db.Column(db.String(30), default="Submitted")
    officer_note = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    requester = db.relationship("User", backref="requisitions")
    department = db.relationship("Department", backref="requisitions")

    @property
    def lowest_quote(self):
        return min(self.quotes, key=lambda q: q.amount) if self.quotes else None


class Quote(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    requisition_id = db.Column(db.Integer, db.ForeignKey("requisition.id"), nullable=False)
    vendor_id = db.Column(db.Integer, db.ForeignKey("vendor.id"), nullable=False)
    amount = db.Column(db.Integer, nullable=False, default=0)
    delivery_days = db.Column(db.Integer, default=0)
    notes = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    requisition = db.relationship("Requisition", backref="quotes")
    vendor = db.relationship("Vendor", backref="quotes")
    __table_args__ = (db.UniqueConstraint("requisition_id", "vendor_id",
                                          name="unique_requisition_vendor"),)


class PurchaseOrder(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    requisition_id = db.Column(db.Integer, db.ForeignKey("requisition.id"), nullable=False, unique=True)
    quote_id = db.Column(db.Integer, db.ForeignKey("quote.id"), nullable=False)
    vendor_id = db.Column(db.Integer, db.ForeignKey("vendor.id"), nullable=False)
    po_number = db.Column(db.String(30), unique=True, nullable=False)
    amount = db.Column(db.Integer, nullable=False, default=0)
    status = db.Column(db.String(20), default="Issued")
    issued_on = db.Column(db.DateTime, default=datetime.utcnow)
    received_on = db.Column(db.DateTime)

    requisition = db.relationship("Requisition", backref=db.backref("order", uselist=False))
    quote = db.relationship("Quote")
    vendor = db.relationship("Vendor")


# ----------------------------------------------------------------- helpers
def current_user():
    if "user_id" not in session:
        return None
    return db.session.get(User, session["user_id"])


@app.context_processor
def inject_globals():
    return {"current_user": current_user(), "now_year": datetime.now().year,
            "STATUSES": STATUSES, "BUILD": BUILD}


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user():
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper


def roles_required(*roles):
    def deco(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = current_user()
            if not user:
                return redirect(url_for("login"))
            if user.role not in roles:
                abort(403)
            return fn(*args, **kwargs)
        return wrapper
    return deco


# ----------------------------------------------------------------- PWA
@app.route("/manifest.webmanifest")
def manifest():
    return app.send_static_file("manifest.webmanifest")


@app.route("/sw.js")
def service_worker():
    resp = app.make_response(app.send_static_file("sw.js"))
    resp.headers["Content-Type"] = "application/javascript"
    resp.headers["Service-Worker-Allowed"] = "/"
    return resp


# ----------------------------------------------------------------- public
@app.route("/")
def index():
    stats = {
        "open_requisitions": Requisition.query.filter(
            Requisition.status.in_(["Submitted", "Under Review", "Approved"])).count(),
        "vendors": Vendor.query.filter_by(status="Active").count(),
        "orders": PurchaseOrder.query.count(),
    }
    return render_template("index.html", stats=stats)


@app.route("/register", methods=["GET", "POST"])
def register():
    departments = Department.query.order_by(Department.name).all()
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        dept_id = request.form.get("department_id", "")
        if not name or not email or len(password) < 6:
            flash("Enter your name, email and a password of at least 6 characters.", "danger")
            return render_template("register.html", departments=departments)
        if User.query.filter_by(email=email).first():
            flash("An account with this email already exists.", "danger")
            return render_template("register.html", departments=departments)
        dept = db.session.get(Department, int(dept_id)) if dept_id.isdigit() else None
        if not dept:
            flash("Choose your department.", "danger")
            return render_template("register.html", departments=departments)
        user = User(name=name, email=email, role="requester", department_id=dept.id)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        session["user_id"] = user.id
        flash("Your requisition account is ready.", "success")
        return redirect(url_for("requester_dashboard"))
    return render_template("register.html", departments=departments)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(password):
            session["user_id"] = user.id
            flash(f"Welcome back, {user.name.split()[0]}!", "success")
            return redirect(url_for("officer_dashboard" if user.role in ("officer", "admin")
                                    else "requester_dashboard"))
        flash("Email or password is incorrect.", "danger")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))


# ----------------------------------------------------------------- requester
@app.route("/dashboard")
@login_required
def requester_dashboard():
    user = current_user()
    if user.role in ("officer", "admin"):
        return redirect(url_for("officer_dashboard"))
    mine = Requisition.query.filter_by(requester_id=user.id) \
        .order_by(Requisition.created_at.desc()).all()
    dept = user.department
    return render_template("dashboard.html", mine=mine, dept=dept)


@app.route("/requisitions")
@login_required
def requisitions():
    user = current_user()
    if user.role in ("officer", "admin"):
        items = Requisition.query.order_by(Requisition.created_at.desc()).all()
    else:
        items = Requisition.query.filter_by(requester_id=user.id) \
            .order_by(Requisition.created_at.desc()).all()
    return render_template("requisitions.html", items=items)


@app.route("/requisitions/new", methods=["GET", "POST"])
@login_required
@roles_required("requester")
def requisition_new():
    user = current_user()
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        justification = request.form.get("justification", "").strip()
        category = request.form.get("category", "General").strip()
        needed_by = request.form.get("needed_by", "").strip()
        try:
            cost = int(request.form.get("estimated_cost", "0"))
        except ValueError:
            cost = 0
        if not title or not justification or cost <= 0:
            flash("A title, a justification and an estimated cost above zero are required.", "danger")
            return render_template("requisition_new.html", dept=user.department)
        req = Requisition(requester_id=user.id, department_id=user.department_id,
                          title=title, justification=justification, category=category,
                          estimated_cost=cost, needed_by=needed_by, status="Submitted")
        db.session.add(req)
        db.session.commit()
        flash("Requisition submitted to the procurement cell.", "success")
        return redirect(url_for("requisition_detail", req_id=req.id))
    return render_template("requisition_new.html", dept=user.department)


@app.route("/requisitions/<int:req_id>")
@login_required
def requisition_detail(req_id):
    req = db.session.get(Requisition, req_id)
    if not req:
        abort(404)
    user = current_user()
    if user.role == "requester" and req.requester_id != user.id:
        abort(403)
    quotes = sorted(req.quotes, key=lambda q: q.amount)
    return render_template("requisition_detail.html", req=req, quotes=quotes,
                           lowest=quotes[0] if quotes else None)


# ----------------------------------------------------------------- officer
@app.route("/officer")
@login_required
@roles_required("officer", "admin")
def officer_dashboard():
    counters = {
        "submitted": Requisition.query.filter_by(status="Submitted").count(),
        "review": Requisition.query.filter_by(status="Under Review").count(),
        "approved": Requisition.query.filter_by(status="Approved").count(),
        "orders": PurchaseOrder.query.filter_by(status="Issued").count(),
        "vendors": Vendor.query.filter_by(status="Active").count(),
    }
    pending = Requisition.query.filter(Requisition.status.in_(["Submitted", "Under Review", "Approved"])) \
        .order_by(Requisition.created_at.asc()).all()
    return render_template("officer.html", counters=counters, pending=pending,
                           departments=Department.query.order_by(Department.code).all())


@app.route("/officer/requisition/<int:req_id>/review", methods=["POST"])
@login_required
@roles_required("officer", "admin")
def review_requisition(req_id):
    req = db.session.get(Requisition, req_id)
    if not req:
        abort(404)
    status = request.form.get("status", "")
    note = request.form.get("officer_note", "").strip()
    if status not in ["Under Review", "Approved", "Rejected"]:
        flash("Invalid review decision.", "danger")
    else:
        req.status = status
        req.officer_note = note
        db.session.commit()
        flash(f"Requisition marked {status}.", "success")
    return redirect(url_for("officer_dashboard"))


# ----------------------------------------------------------------- vendors
@app.route("/vendors")
@login_required
@roles_required("officer", "admin")
def vendors():
    q = request.args.get("q", "").strip()
    cat = request.args.get("category", "").strip()
    query = Vendor.query
    if q:
        query = query.filter(Vendor.name.ilike(f"%{q}%"))
    if cat:
        query = query.filter(Vendor.category == cat)
    cats = sorted({v.category for v in Vendor.query.all()})
    return render_template("vendors.html", vendors=query.order_by(Vendor.name).all(),
                           q=q, cat=cat, cats=cats)


@app.route("/vendors/new", methods=["GET", "POST"])
@login_required
@roles_required("officer", "admin")
def vendor_new():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        phone = request.form.get("phone", "").strip()
        gstin = request.form.get("gstin", "").strip().upper()
        category = request.form.get("category", "General").strip()
        if not name:
            flash("A vendor name is required.", "danger")
            return render_template("vendor_new.html")
        if gstin and len(gstin) != 15:
            flash("A GSTIN must be exactly 15 characters.", "danger")
            return render_template("vendor_new.html")
        db.session.add(Vendor(name=name, email=email, phone=phone, gstin=gstin,
                              category=category, status="Active"))
        db.session.commit()
        flash("Vendor registered.", "success")
        return redirect(url_for("vendors"))
    return render_template("vendor_new.html")


@app.route("/vendors/<int:vendor_id>/toggle", methods=["POST"])
@login_required
@roles_required("officer", "admin")
def vendor_toggle(vendor_id):
    v = db.session.get(Vendor, vendor_id)
    if not v:
        abort(404)
    v.status = "Blacklisted" if v.status == "Active" else "Active"
    db.session.commit()
    flash(f"{v.name} is now {v.status.lower()}.", "success")
    return redirect(url_for("vendors"))


# ----------------------------------------------------------------- quotes
@app.route("/requisitions/<int:req_id>/quotes/new", methods=["GET", "POST"])
@login_required
@roles_required("officer", "admin")
def quote_new(req_id):
    req = db.session.get(Requisition, req_id)
    if not req:
        abort(404)
    active = Vendor.query.filter_by(status="Active").order_by(Vendor.name).all()
    if request.method == "POST":
        vendor_id = request.form.get("vendor_id", "")
        try:
            amount = int(request.form.get("amount", "0"))
            days = int(request.form.get("delivery_days", "0") or 0)
        except ValueError:
            amount, days = 0, 0
        vendor = db.session.get(Vendor, int(vendor_id)) if vendor_id.isdigit() else None
        if not vendor or vendor.status != "Active" or amount <= 0:
            flash("Choose an active vendor and enter an amount above zero.", "danger")
            return render_template("quote_new.html", req=req, vendors=active)
        if Quote.query.filter_by(requisition_id=req.id, vendor_id=vendor.id).first():
            flash("This vendor has already quoted for this requisition.", "warning")
            return redirect(url_for("requisition_detail", req_id=req.id))
        db.session.add(Quote(requisition_id=req.id, vendor_id=vendor.id, amount=amount,
                             delivery_days=days, notes=request.form.get("notes", "").strip()))
        db.session.commit()
        flash("Quotation recorded.", "success")
        return redirect(url_for("requisition_detail", req_id=req.id))
    return render_template("quote_new.html", req=req, vendors=active)


@app.route("/requisitions/<int:req_id>/compare")
@login_required
@roles_required("officer", "admin")
def compare(req_id):
    req = db.session.get(Requisition, req_id)
    if not req:
        abort(404)
    quotes = sorted(req.quotes, key=lambda q: q.amount)
    return render_template("compare.html", req=req, quotes=quotes,
                           lowest=quotes[0] if quotes else None)


# ----------------------------------------------------------------- orders
@app.route("/requisitions/<int:req_id>/order/<int:quote_id>", methods=["POST"])
@login_required
@roles_required("officer", "admin")
def issue_order(req_id, quote_id):
    req = db.session.get(Requisition, req_id)
    quote = db.session.get(Quote, quote_id)
    if not req or not quote or quote.requisition_id != req.id:
        abort(404)
    if req.status != "Approved":
        flash("Only an approved requisition can be ordered.", "warning")
        return redirect(url_for("requisition_detail", req_id=req.id))
    if req.order:
        flash("A purchase order already exists for this requisition.", "warning")
        return redirect(url_for("requisition_detail", req_id=req.id))
    dept = req.department
    if quote.amount > dept.available:
        flash(f"Insufficient budget: {dept.code} has only Rs {dept.available:,} available.", "danger")
        return redirect(url_for("requisition_detail", req_id=req.id))
    po_number = "PO-%d-%04d" % (datetime.now().year, (PurchaseOrder.query.count() + 1))
    order = PurchaseOrder(requisition_id=req.id, quote_id=quote.id, vendor_id=quote.vendor_id,
                          po_number=po_number, amount=quote.amount, status="Issued")
    dept.budget_used = (dept.budget_used or 0) + quote.amount
    req.status = "Ordered"
    db.session.add(order)
    db.session.commit()
    flash(f"Purchase order {po_number} issued to {quote.vendor.name}.", "success")
    return redirect(url_for("orders"))


@app.route("/orders")
@login_required
@roles_required("officer", "admin")
def orders():
    items = PurchaseOrder.query.order_by(PurchaseOrder.issued_on.desc()).all()
    return render_template("orders.html", items=items)


@app.route("/orders/<int:order_id>/receive", methods=["POST"])
@login_required
@roles_required("officer", "admin")
def receive_order(order_id):
    order = db.session.get(PurchaseOrder, order_id)
    if not order:
        abort(404)
    if order.status != "Issued":
        flash("Only an issued order can be received.", "warning")
        return redirect(url_for("orders"))
    order.status = "Received"
    order.received_on = datetime.utcnow()
    order.requisition.status = "Received"
    db.session.commit()
    flash(f"{order.po_number} marked as received.", "success")
    return redirect(url_for("orders"))


# ----------------------------------------------------------------- errors
@app.errorhandler(403)
def forbidden(_):
    return render_template("error.html", code=403,
                           message="You don't have permission to access this page."), 403


@app.errorhandler(404)
def not_found(_):
    return render_template("error.html", code=404, message="We couldn't find that page."), 404


# ----------------------------------------------------------------- seeding
def seed_data():
    if Department.query.count() == 0:
        db.session.add_all([
            Department(name="Computer Science and Engineering", code="CSE",
                       budget_annual=1200000, budget_used=0),
            Department(name="Electronics and Communication", code="ECE",
                       budget_annual=900000, budget_used=0),
            Department(name="Mechanical Engineering", code="ME",
                       budget_annual=750000, budget_used=0),
        ])
        db.session.commit()

    if not User.query.filter_by(email="officer@campusprocure.demo").first():
        cse = Department.query.filter_by(code="CSE").first()
        officer = User(name="Procurement Officer", email="officer@campusprocure.demo",
                       role="officer", department_id=cse.id)
        officer.set_password("Officer@123")
        admin = User(name="Procurement Head", email="admin@campusprocure.demo",
                     role="admin", department_id=cse.id)
        admin.set_password("Admin@123")
        staff = User(name="Ravi Menon", email="ravi.menon@college.edu", role="requester",
                     department_id=cse.id)
        staff.set_password("Ravi@123")
        db.session.add_all([officer, admin, staff])
        db.session.commit()

    if Vendor.query.count() == 0:
        db.session.add_all([
            Vendor(name="Bharat Office Supplies", email="sales@bharatoffice.in",
                   phone="022-40001122", gstin="27AABCB1234C1Z5", category="Stationery"),
            Vendor(name="TechServe Systems", email="orders@techserve.in",
                   phone="080-25556677", gstin="29AACCT5678D1Z2", category="IT Equipment"),
            Vendor(name="Precision Lab Instruments", email="info@precisionlab.in",
                   phone="033-26667788", gstin="19AADCP9012E1Z9", category="Laboratory"),
        ])
        db.session.commit()


def init_app():
    with app.app_context():
        db.create_all()
        seed_data()
    logging.getLogger(__name__).info("Data directory: %s", DATA_DIR)
    logging.getLogger(__name__).info("Database: %s", app.config["SQLALCHEMY_DATABASE_URI"])
    return app


init_app()

if __name__ == "__main__":
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "5000"))
    app.run(host=host, port=port, debug=False)
