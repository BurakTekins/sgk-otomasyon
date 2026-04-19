import os
import sys
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

HEADLESS_STR = os.environ.get("HEADLESS", "false").lower()
HEADLESS = HEADLESS_STR in ("true", "1", "yes")

# EXE UYUMU: sys.frozen kontrolü ile kök dizini bulma
if getattr(sys, 'frozen', False):
    BASE_DIR = Path(sys.executable).parent
else:
    BASE_DIR = Path(__file__).parent.parent

DOWNLOAD_DIR = str((BASE_DIR / "testpdf").resolve())
MODEL_DIR = str((BASE_DIR / "CHAMPION_V2").resolve())

# Opsiyonel: Taşınabilir Chromium (Eğer exe'nin veya dizinin yanında "chromium" klasörü varsa)
# Mac için .app içindeki executable yolunu, Windows için chrome.exe'yi kontrol edebiliriz
import platform
if sys.platform == "darwin":
    _chr_path = BASE_DIR / "chromium" / "Chromium.app" / "Contents" / "MacOS" / "Chromium"
else:
    _chr_path = BASE_DIR / "chromium" / "chrome.exe"

CHROMIUM_PATH = _chr_path
CHROMIUM_EXECUTABLE = str(CHROMIUM_PATH) if CHROMIUM_PATH.exists() else None
