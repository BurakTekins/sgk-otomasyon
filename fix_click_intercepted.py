import re

with open("src/browser_isveren.py", "r", encoding="utf-8") as f:
    text = f.read()

# Add a safe click wrapper
safe_click = """def safe_click(driver, element):
    try:
        element.click()
    except Exception:
        from selenium.webdriver.common.action_chains import ActionChains
        ActionChains(driver).move_to_element(element).click().perform()"""

text = text.replace("def wait_for_ajax_and_load", safe_click + "\n\ndef wait_for_ajax_and_load")
text = re.sub(r'([a-zA-Z0-9_]+)\.click\(\)', r'safe_click(driver, \1)', text)
text = text.replace("safe_click(driver, submit_btn)", "submit_btn.click()")

with open("src/browser_isveren.py", "w", encoding="utf-8") as f:
    f.write(text)

