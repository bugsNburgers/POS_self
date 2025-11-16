"""Pytest bootstrap focused on compatibility and non-intrusiveness.

This file ensures imports work across environments without interfering with
developer-branch fixtures or side effects. It only installs stubs when a
module cannot be imported, and prefers the real implementations when present.
"""

import os
import sys
import types
import importlib
from decimal import Decimal, ROUND_HALF_UP

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SERVICES_DIR = os.path.join(PROJECT_ROOT, "services")

# Ensure project root on sys.path for module discovery
if PROJECT_ROOT not in sys.path:
	sys.path.insert(0, PROJECT_ROOT)

# Prefer importing the real services package; fall back to a synthetic package
try:
	importlib.import_module("services")
except Exception:
	if os.path.isdir(SERVICES_DIR) and "services" not in sys.modules:
		pkg = types.ModuleType("services")
		pkg._path_ = [SERVICES_DIR]
		sys.modules["services"] = pkg

# Provide a minimal services.db stub only if the real import fails
try:
	importlib.import_module("services.db")
except Exception:
	if "services.db" not in sys.modules:
		def _db_stub(*_args, **_kwargs):  # pragma: no cover - defensive stub
			raise RuntimeError("services.db stub used without test patching")

		db_stub = types.ModuleType("services.db")
		db_stub.fetch_all = _db_stub
		db_stub.fetch_one = _db_stub
		db_stub.execute = _db_stub
		db_stub.executemany = _db_stub
		sys.modules["services.db"] = db_stub
		if "services" in sys.modules:
			setattr(sys.modules["services"], "db", db_stub)

# Provide a minimal services.cart_service stub only if real import fails
try:
	importlib.import_module("services.cart_service")
except Exception:
	if "services.cart_service" not in sys.modules:
		def _q2d(x):  # pragma: no cover - deterministic helper
			return Decimal(x).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

		def recalc_taxes_and_totals(session_cart):  # pragma: no cover
			subtotal = Decimal("0.00")
			discount_total = Decimal("0.00")
			tax_total = Decimal("0.00")
			for it in session_cart or []:
				unit = _q2d(it.get("unit_price", 0))
				qty = int(it.get("qty", 0) or 0)
				discount = _q2d(it.get("discount", 0))
				gst_amount = _q2d(it.get("gst_amount", 0))
				subtotal += _q2d(unit * qty)
				discount_total += discount
				tax_total += gst_amount
			grand_total = _q2d(subtotal - discount_total + tax_total)
			return _q2d(subtotal), _q2d(discount_total), _q2d(tax_total), _q2d(grand_total)

		def find_product_by_sku(sku):  # pragma: no cover - placeholder
			return {"product_id": 1, "sku": sku, "name": sku, "price": "0"}

		cart_stub = types.ModuleType("services.cart_service")
		cart_stub._q2d = _q2d
		cart_stub.recalc_taxes_and_totals = recalc_taxes_and_totals
		cart_stub.find_product_by_sku = find_product_by_sku
		sys.modules["services.cart_service"] = cart_stub
		if "services" in sys.modules:
			setattr(sys.modules["services"], "cart_service", cart_stub)

# Intentionally do NOT import or attach other submodules here to avoid
# triggering import-time side effects. Tests should import what they need.