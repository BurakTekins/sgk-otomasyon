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
