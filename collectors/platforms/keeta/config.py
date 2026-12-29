"""Keeta: addresses, timings and labels."""
import os
from collectors.common import settings

settings.init("keeta", "~/chrome-scraper-profile", "keeta_snapshots")

HOME = "https://merchant.mykeeta.com/m/web/app/home"
ORDERS = "https://merchant.mykeeta.com/m/web/mach/b_pc_order_history_list"
MENU_URL = os.environ.get(
    "KEETA_MENU_URL",
    "https://merchant.mykeeta.com/m/web/product",
)
POLL = 30
SECTION_EVERY = 900
REFUND_EVERY = 300          # refunds checked every 5 min (right after orders)
MAX_NEW_DETAILS = 6
MAX_TRIES = 3
SECTIONS = ["Performance", "TOP programme", "Financials", "Reviews", "Reports",
            "Store status", "Settings", "Traffic boost", "My promotions"]
PERF_TABS = ["Business", "Customers", "Promotions", "Services", "Items"]
PERIODS = ["Today", "Yesterday", "Last 7 days", "Last 30 days"]

# fees shown on an order (summed into cards on Home)
EPAY = r"رسوم\s*الدفع\s*ال[اإ]?لكترون[يى]|online\s*payment\s*fee|e-?payment\s*fee|payment\s*processing\s*fee"
FEES = {"رسوم التوصيل": r"رسوم\s*التوصيل|delivery\s*fee", "رسوم الدفع الالكتروني": EPAY,
        "العمولة": r"عمولة|commission",
        "القسيمة": r"القسيمة|قسيمة|قسائم|voucher|coupon"}

# sidebar labels, English first, then Arabic
LABEL_ALIASES = {
    "Menu": ["Menu", "القائمة"], "Performance": ["Performance", "الأداء"],
    "Reviews": ["Reviews", "التقييمات"], "Reports": ["Reports", "التقارير"],
    "Settings": ["Settings", "الإعدادات"], "Store status": ["Store status", "حالة المتجر"],
    "Financials": ["Financials", "الشؤون المالية"], "TOP programme": ["TOP programme", "برنامج TOP"],
    "Refund orders": ["Refund orders", "طلبات الاسترداد", "طلبات استرجاع"],
}
BRANCH_EVERY = 3600   # discover branches once an hour