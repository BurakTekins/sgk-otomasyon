import re

with open("src/browser_isveren.py", "r", encoding="utf-8") as f:
    content = f.read()

# Before submit_btn.click():
injection = """        # Chrome 147 bug fix: Remove target="_blank" from the form so it opens in the same tab
        driver.execute_script("document.querySelectorAll('form').forEach(f => f.removeAttribute('target'));")
        
        # Hızlıca Giriş Yap Butonuna tıkla
        submit_btn = driver.find_element(*SEL_SUBMIT_BTN)"""

content = content.replace("        # Hızlıca Giriş Yap Butonuna tıkla\n        submit_btn = driver.find_element(*SEL_SUBMIT_BTN)", injection)

with open("src/browser_isveren.py", "w", encoding="utf-8") as f:
    f.write(content)
print("Injected target removal.")
