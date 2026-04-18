import re

def replacer(match):
    return match.group(0).replace('driver.execute_script("arguments[0].click();", ', '')[:-1] + ".click()"

with open("src/browser_isveren.py", "r", encoding="utf-8") as f:
    text = f.read()

text = re.sub(r'driver\.execute_script\("arguments\[0\]\.click\(\);", [a-zA-Z_]+\)', replacer, text)
text = text.replace('driver.execute_script("arguments[0].click();", isveren_menu)', "isveren_menu.click()")

with open("src/browser_isveren.py", "w", encoding="utf-8") as f:
    f.write(text)

