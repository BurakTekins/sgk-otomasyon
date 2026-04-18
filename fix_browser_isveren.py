with open("src/browser_isveren.py", "r") as f:
    text = f.read()

text = text.replace(
    '''    driver = uc.Chrome(options=options, headless=headless, version_main=146)
    return driver''',
    '''    driver = uc.Chrome(options=options, headless=headless, version_main=146)
    driver.set_page_load_timeout(60)
    return driver'''
)

with open("src/browser_isveren.py", "w") as f:
    f.write(text)

