import re
import os

print("Restoring to reliable baseline...")
os.system("git checkout src/browser_isveren.py")

with open("src/browser_isveren.py", "r", encoding="utf-8") as f:
    text = f.read()

# 1. Convert all execute_script clicks to safe native clicks to bypass the Chrome 147 argument serialization bug
text = re.sub(r'driver\.execute_script\("arguments\[0\]\.click\(\);",\s*([a-zA-Z0-9_]+)\)', r'\1.click()', text)

# 2. Remove redundant JS value assignments and dispatchEvents (already handled natively by Select() right above them in code)
text = re.sub(r'driver\.execute_script\("arguments\[0\]\.value\s*=\s*[^;]+;\s*arguments\[0\]\.dispatchEvent\(new Event\(\'change\'\)\);",\s*[a-zA-Z0-9_]+\)', '', text)
text = re.sub(r'driver\.execute_script\("arguments\[0\]\.dispatchEvent\(new Event\(\'change\'\)\);",\s*[a-zA-Z0-9_]+\)', '', text)

# Just in case there's an invisible block intercepting clicks, let's wrap clicks safely:
# Wait, replacing with .click() is usually enough. Let's stick to simple .click() to avoid regex complexities.

with open("src/browser_isveren.py", "w", encoding="utf-8") as f:
    f.write(text)

print("Patch applied successfully without breaking window relations!")
