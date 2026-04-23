import os
import sys
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# --- DİZİN VE EXE UYUMU KONTROLÜ ---
# Program PyInstaller vb. ile .exe yapıldığında ana dizini doğru bulabilmesi için
if getattr(sys, 'frozen', False):
    BASE_DIR = Path(sys.executable).parent
else:
    BASE_DIR = Path(__file__).parent.parent

# --- ÇEVRE DEĞİŞKENLERİ VE AYARLAR ---
HEADLESS_STR = os.environ.get("HEADLESS", "false").lower()
HEADLESS = HEADLESS_STR in ("true", "1", "yes")

DOWNLOAD_DIR = str((BASE_DIR / "default_download").resolve())
MODEL_DIR = str((BASE_DIR / "CHAMPION_V2").resolve())

# --- PORTABLE CHROMIUM TESPİTİ ---
CANDIDATES = [
    BASE_DIR / "chrome-win64" / "chrome.exe",
    BASE_DIR / "chromium" / "chrome.exe",
]

if sys.platform == "darwin":
    CANDIDATES.append(BASE_DIR / "chromium" / "Chromium.app" / "Contents" / "MacOS" / "Chromium")

CHROMIUM_PATH = next((p for p in CANDIDATES if p.exists()), None)
CHROMIUM_EXECUTABLE = str(CHROMIUM_PATH) if CHROMIUM_PATH else None