import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

HEADLESS_STR = os.environ.get("HEADLESS", "false").lower()
HEADLESS = HEADLESS_STR in ("true", "1", "yes")
DOWNLOAD_DIR = "/Users/buraktekin/Desktop/testpdf"
MODEL_DIR = str((Path(__file__).parent.parent / "CHAMPION_V2").resolve())
