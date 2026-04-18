with open("src/browser_isveren.py", "r", encoding="utf-8") as f:
    text = f.read()

text = text.replace("        import time\n        if len(driver.window_handles) > 1:", "        if len(driver.window_handles) > 1:")

with open("src/browser_isveren.py", "w", encoding="utf-8") as f:
    f.write(text)
print("Removed inner import time again to prevent UnboundLocalError")
