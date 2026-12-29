"""Which portal and which login (account) this process collects. Set once by <portal>/config.py."""
import os

PLATFORM = ""
PORTAL_ID = ""
DEFAULT_ACC = True
SNAP = ""
PROFILE = ""


def init(platform, profile_base, snap_base):
    global PLATFORM, PORTAL_ID, DEFAULT_ACC, SNAP, PROFILE
    PLATFORM = platform
    PORTAL_ID = os.environ.get("PORTAL_ID", platform)      # one value per portal login
    DEFAULT_ACC = PORTAL_ID == platform
    PROFILE = os.path.expanduser(profile_base if DEFAULT_ACC else f"{profile_base}-{PORTAL_ID}")
    SNAP = snap_base if DEFAULT_ACC else f"{snap_base}_{PORTAL_ID}"
    os.makedirs(SNAP, exist_ok=True)
