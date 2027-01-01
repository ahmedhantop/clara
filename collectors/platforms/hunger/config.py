import os, re

PLATFORM = "hungerstation"

PORTAL_ID = os.environ.get("PORTAL_ID", PLATFORM)     # one value per portal login

DEFAULT_ACC = PORTAL_ID == PLATFORM

PROFILE = os.path.expanduser(
    "~/chrome-hungerstation-profile"
    if DEFAULT_ACC
    else f"~/chrome-hungerstation-profile-{PORTAL_ID}"
)

FLASK = "http://127.0.0.1:5001"

BASE = "https://partner-app.hungerstation.com/"

DEFAULT_VENDOR_ID = os.environ.get("HUNGERSTATION_VENDOR_ID", "200748")
DEFAULT_CATALOG_ID = os.environ.get("HUNGERSTATION_CATALOG_ID", "112088")

# Extra store numbers (comma separated), for stores the menu reader does not find by itself.
VENDOR_IDS = [v.strip() for v in os.environ.get("HUNGERSTATION_VENDOR_IDS", DEFAULT_VENDOR_ID).split(",") if v.strip()]

MENU_URL = os.environ.get(
    "HUNGERSTATION_MENU_URL",
    f"{BASE}menu-management-v2?vendor=HS_SA%3B{DEFAULT_VENDOR_ID}&activeMenuId={DEFAULT_CATALOG_ID}",
)

CATALOG_API_BASE = os.environ.get(
    "HUNGERSTATION_CATALOG_API_BASE",
    "https://vendor-api-sa.me.restaurant-partners.com/api/5/platforms/HS_SA/vendors",
)

STORE = "hungerstation"

POLL = 30

REFUND_EVERY = 300          # refunds checked every 5 min (right after orders)

SNAP = "hungerstation_snapshots" if DEFAULT_ACC else f"hungerstation_snapshots_{PORTAL_ID}"

os.makedirs(SNAP, exist_ok=True)

ORDERS_RE = re.compile(r"\border(s| history)?\b|الطلبات|سجل الطلبات|طلبات", re.I)

REFUNDS_RE = re.compile(r"refund|return|compensation|issues|claims|استرجاع|استرداد|مرتجع|المرتجعات|تعويض", re.I)

HOME_RE = re.compile(r"^(home|dashboard|overview)$|الرئيسية|لوحة التحكم|نظرة عامة", re.I)

# Exclude "Menu" here so the generic section scraper does not overwrite menu/hungerstation with 0 items.
SECTIONS = [
    "Performance",
    "Sales",
    "Operations",
    "Customers",
    "Reviews",
    "Reports",
    "Advertising",
    "Promotions",
    "Finance",
]

urls = {"home": None, "orders": None, "menu": MENU_URL, "refunds": None}

AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩٫٬", "0123456789.,")

def to_float(v):
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v)
    s = (s or "").translate(AR_DIGITS)
    m = re.search(r"[-+]?\d[\d,]*(\.\d+)?", s)
    return float(m.group(0).replace(",", "")) if m else 0.0

nav_names = []

nav_links = {}          # menu entry -> its link (opened directly, no clicking through pop-ups)

external_names = set()  # menu entries that lead to other websites (skipped)

left_portal = set()     # entries whose click left the portal once: never clicked again while running

ORDER_STATUS_RE = re.compile(r"complet|deliver|cancel|accept|prepar|picked|on the way|ready|"
                             r"مكتمل|تم التوصيل|ملغي|قيد", re.I)

SECTION_EVERY = 900
