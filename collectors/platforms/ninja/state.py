"""ninja: state."""
import os, re, json, time, requests
from playwright.sync_api import sync_playwright
import hashlib
from collectors.platforms.ninja.config import DETAILS_FILE
from collectors.platforms.ninja.core import _load


order_details, detail_tries = _load(DETAILS_FILE), {}   # orders already read are not opened again
