"""jahez: addresses, timings and labels."""
import hashlib, json, os, re, time, requests
from playwright.sync_api import sync_playwright
from collectors.common import settings

settings.init("jahez", "~/chrome-jahez-profile", "jahez_snapshots")
PLATFORM = settings.PLATFORM
PORTAL_ID = settings.PORTAL_ID
DEFAULT_ACC = settings.DEFAULT_ACC
SNAP = settings.SNAP
PROFILE = settings.PROFILE
STORE = "jahez"
_last = {}

_last = {}   # remembers what was already written, to skip repeat writes

PLATFORM = "jahez"
PORTAL_ID = os.environ.get("PORTAL_ID", PLATFORM)     # one value per portal login
DEFAULT_ACC = PORTAL_ID == PLATFORM

def _branch_id(text):
    t = re.sub(r'\s+', ' ', str(text or '')).strip().lower()
    return hashlib.md5(f'{PORTAL_ID}|{t}'.encode('utf-8')).hexdigest()[:10] if t else ''

def _tag_ids(path, data):
    data["portalId"] = PORTAL_ID
    if path in ("/api/orders", "/api/refunds"):
        data["branchId"] = _branch_id(data.get("branch") or data.get("restaurant"))
    elif path == "/api/menu":
        for it in data.get("items", []):
            it["portalId"] = PORTAL_ID
            it["branchId"] = _branch_id(it.get("branch"))

# Separate Chrome profile (used only when the hub Chrome is not running)
PROFILE = os.path.expanduser("~/chrome-jahez-profile" if DEFAULT_ACC else f"~/chrome-jahez-profile-{PORTAL_ID}")
FLASK = "http://127.0.0.1:5001"
# the logged-in portal; signing out sends you to the old login page at portal.jahez.net
BASE = "https://restaurant-portal.jahez.net/orders-remote/history"
ORDERS_URL = "https://restaurant-portal.jahez.net/orders-remote/history"
MENU_URL = os.environ.get(
    "JAHEZ_MENU_URL",
    "https://restaurant-portal.jahez.net/menu-remote?tabIndex=0",
)
LOGIN_URL = "https://portal.jahez.net//restaurant-login.htm"
# the login page (old portal) - also its bare address, which shows the login form
LANDING = re.compile(r"restaurant-login|//portal\.jahez\.net/*(\?.*)?$", re.I)
STORE = "jahez"
POLL = 30
SECTION_EVERY = 900
REFUND_EVERY = 300          # refunds checked every 5 min (right after orders)
SNAP = "jahez_snapshots" if DEFAULT_ACC else f"jahez_snapshots_{PORTAL_ID}"
os.makedirs(SNAP, exist_ok=True)

# menu names to look for (English + Arabic); the first run prints every menu item it finds
ORDERS_RE = re.compile(r"\border(s| history)?\b|الطلبات|سجل الطلبات|طلبات", re.I)
REFUNDS_RE = re.compile(r"refund|return|complaint|dispute|compensation|شكاوى|الشكاوى|استرجاع|استرداد|مرتجع|المرتجعات|تعويض", re.I)
HOME_RE = re.compile(r"^(home|dashboard|overview)$|الرئيسية|لوحة التحكم|نظرة عامة", re.I)

urls = {"home": None, "orders": ORDERS_URL, "menu": MENU_URL, "refunds": None}
FIXED = {"orders", "menu"}          # pages with a known address: never guessed from the menu
AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩٫٬", "0123456789.,")

nav_names = []
nav_links = {}
external_names = set()
left_portal = set()