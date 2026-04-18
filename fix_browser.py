import re

path = "src/browser.py"
with open(path, "r") as f:
    text = f.read()

# 1. Update init_driver signature and usage
text = text.replace(
    "def init_driver(headless: bool) -> uc.Chrome:",
    "def init_driver(headless: bool, download_dir: str = DOWNLOAD_DIR) -> uc.Chrome:"
)
text = text.replace(
    "\"download.default_directory\": DOWNLOAD_DIR,",
    "\"download.default_directory\": download_dir,"
)

text = text.replace(
    '''    driver = uc.Chrome(options=options, headless=headless, version_main=146)
    return driver''',
    '''    driver = uc.Chrome(options=options, headless=headless, version_main=146)
    driver.set_page_load_timeout(60)
    return driver'''
)

# 2. Update download_documents signature and usage
text = text.replace(
    "def download_documents(driver: uc.Chrome, period: str, logger: logging.Logger, username_display: str) -> Literal[\"success\", \"no_data\", \"error\"]:",
    "def download_documents(driver: uc.Chrome, period: str, logger: logging.Logger, username_display: str, download_dir: str = DOWNLOAD_DIR) -> Literal[\"success\", \"no_data\", \"error\"]:"
)
text = text.replace(
    "os.path.join(DOWNLOAD_DIR,",
    "os.path.join(download_dir,"
)

with open(path, "w") as f:
    f.write(text)

