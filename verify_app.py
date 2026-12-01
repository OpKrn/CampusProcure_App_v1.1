"""Route-level checks for CampusProcure. Run: python verify_app.py"""
import os
import shutil
import sys
import tempfile

VERIFY_DIR = tempfile.mkdtemp(prefix="cp_verify_")
os.environ.setdefault("CAMPUSPROCURE_DATA_DIR", VERIFY_DIR)
os.environ.setdefault("DATABASE_URL", "sqlite:///" + os.path.join(VERIFY_DIR, "cp_verify.db"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import app as A

A.app.config["SERVER_NAME"] = "localhost"
c = A.app.test_client()
ok, fail = [], []

def check(name, cond):
    (ok if cond else fail).append(name)

def get(path, want, who=""):
    r = c.get(path)
    check(f"{who}GET {path} -> {want}", r.status_code == want)
    return r

with A.app.app_context():
    A.db.create_all(); A.seed_data()

# public
for p in ["/", "/login", "/register", "/manifest.webmanifest", "/sw.js",
          "/static/css/app.css", "/static/js/app.js", "/static/icons/icon-192.png"]:
    get(p, 200, "public ")
get("/nope", 404, "public ")
get("/dashboard", 302, "anon   ")
get("/officer", 302, "anon   ")

# requester
c.post("/login", data={"email": "ravi.menon@college.edu", "password": "Ravi@123"})
for p in ["/dashboard", "/requisitions", "/requisitions/new"]:
    get(p, 200, "requester ")
get("/officer", 403, "requester ")
get("/vendors", 403, "requester ")
r = c.post("/requisitions/new", data={"title": "20 lab chairs", "justification": "Broken and unsafe.",
           "category": "Furniture", "estimated_cost": "45000", "needed_by": "2026-12-20"}, follow_redirects=True)
check("requester creates a requisition", r.status_code == 200)
r = c.post("/requisitions/new", data={"title": "", "justification": "", "estimated_cost": "0"})
check("empty requisition refused", b"required" in r.data.lower())
c.get("/logout")

# officer: the full cycle
c.post("/login", data={"email": "officer@campusprocure.demo", "password": "Officer@123"})
for p in ["/officer", "/requisitions", "/vendors", "/vendors/new", "/orders",
          "/requisitions/1", "/requisitions/1/quotes/new", "/requisitions/1/compare"]:
    get(p, 200, "officer ")

with A.app.app_context():
    review = A.url_for("review_requisition", req_id=1)
r = c.post(review, data={"status": "Approved", "officer_note": "Sanctioned."}, follow_redirects=True)
check("officer approves", b"Approved" in r.data)

with A.app.app_context():
    for n, g in [("Alpha Traders", "19AAAAA1111A1Z1"), ("Beta Supplies", "19BBBBB2222B1Z2")]:
        A.db.session.add(A.Vendor(name=n, category="Furniture", gstin=g, status="Active"))
    A.db.session.commit()
    vids = [v.id for v in A.Vendor.query.order_by(A.Vendor.id).all()]
    quote_url = A.url_for("quote_new", req_id=1)

for vid, amt in ((vids[-2], 44000), (vids[-1], 41000)):
    c.post(quote_url, data={"vendor_id": vid, "amount": amt, "delivery_days": 10, "notes": "ok"})
with A.app.app_context():
    check("two quotations stored", A.Quote.query.filter_by(requisition_id=1).count() == 2)

r = c.post(quote_url, data={"vendor_id": vids[-1], "amount": 40000, "delivery_days": 5}, follow_redirects=True)
check("duplicate quotation refused", b"already quoted" in r.data.lower())

with A.app.app_context():
    low = A.Quote.query.filter_by(requisition_id=1).order_by(A.Quote.amount).first()
    order_url = A.url_for("issue_order", req_id=1, quote_id=low.id)
r = c.post(order_url, follow_redirects=True)
check("purchase order issued", b"PO-" in r.data)

with A.app.app_context():
    o = A.PurchaseOrder.query.first()
    recv = A.url_for("receive_order", order_id=o.id)
    before = A.db.session.get(A.Department, 1).budget_used
c.post(recv, follow_redirects=True)
with A.app.app_context():
    after = A.db.session.get(A.Department, 1).budget_used
    check("budget committed once", before == after and before > 0)

# over-budget refusal
c.post("/logout")
c.post("/login", data={"email": "ravi.menon@college.edu", "password": "Ravi@123"})
c.post("/requisitions/new", data={"title": "Servers for the data centre", "justification": "New lab.",
       "category": "Computers", "estimated_cost": "99999999"}, follow_redirects=True)
c.get("/logout")
c.post("/login", data={"email": "officer@campusprocure.demo", "password": "Officer@123"})
with A.app.app_context():
    big = A.Requisition.query.filter_by(title="Servers for the data centre").first()
    c.post(A.url_for("review_requisition", req_id=big.id), data={"status": "Approved", "officer_note": "ok"})
    v = A.Vendor.query.filter_by(status="Active").first()
    c.post(A.url_for("quote_new", req_id=big.id), data={"vendor_id": v.id, "amount": 99999999, "delivery_days": 5})
    q = A.Quote.query.filter_by(requisition_id=big.id).first()
with A.app.app_context():
    over_url = A.url_for("issue_order", req_id=big.id, quote_id=q.id)
r = c.post(over_url, follow_redirects=True)
check("over-budget order refused", b"Insufficient budget" in r.data)

print(f"{len(ok)} passed, {len(fail)} failed")
for f in fail:
    print("  FAILED:", f)

try:
    shutil.rmtree(VERIFY_DIR, ignore_errors=True)
except Exception:
    pass

sys.exit(1 if fail else 0)
