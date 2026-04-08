import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
HEADLESS_STR = os.environ.get("HEADLESS", "false").lower()
HEADLESS = HEADLESS_STR in ("true", "1", "yes")
DOWNLOAD_DIR = str((Path(__file__).parent.parent / "downloads").resolve())
