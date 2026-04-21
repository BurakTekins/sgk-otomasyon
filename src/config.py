import os
import sys
import subprocess
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()
BASE_DIR = Path(__file__).parent.parent

HEADLESS_STR = os.environ.get("HEADLESS", "false").lower()
HEADLESS = HEADLESS_STR in ("true", "1", "yes")

# EXE UYUMU
if getattr(sys, 'frozen', False):
    BASE_DIR = Path(sys.executable).parent
    TOR_EXECUTABLE = os.path.join(os.path.dirname(sys.executable), "bin", "tor")
else:
    BASE_DIR = Path(__file__).parent.parent
    TOR_EXECUTABLE = str(BASE_DIR / "bin" / "tor")

DOWNLOAD_DIR = str((BASE_DIR / "default_download").resolve())
MODEL_DIR = str((BASE_DIR / "CHAMPION_V2").resolve())

# Chrome path detection
CANDIDATES = [
    BASE_DIR / "chrome-win64" / "chrome.exe",
    BASE_DIR / "chromium" / "chrome.exe",
]

if sys.platform == "darwin":
    CANDIDATES.append(BASE_DIR / "chromium" / "Chromium.app" / "Contents" / "MacOS" / "Chromium")

CHROMIUM_PATH = next((p for p in CANDIDATES if p.exists()), None)
CHROMIUM_EXECUTABLE = str(CHROMIUM_PATH) if CHROMIUM_PATH else None