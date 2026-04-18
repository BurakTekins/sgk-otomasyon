import re

with open("src/browser_isveren.py", "r", encoding="utf-8") as f:
    text = f.read()

text = re.sub(r'driver\.execute_script\("arguments\[0\]\.click\(\);", *([a-zA-Z0-9_]+)\)', r'\1.click()', text)
text = re.sub(r'driver\.execute_script\("arguments\[0\]\.value = \'([^\']+)\'; arguments\[0\]\.dispatchEvent\(new Event\(\'change\'\)\);", *([a-zA-Z0-9_]+)\)', r'\2.send_keys("\1")', text)
text = re.sub(r'driver\.execute_script\("arguments\[0\]\.dispatchEvent\(new Event\(\'change\'\)\);", *([a-zA-Z0-9_]+)\)', r'', text) # Removing empty dispatch event since send_keys handles it mostly, or wait, sometimes it's needed... let's replace with native if possible. But wait, send_keys is fine.

with open("src/browser_isveren.py", "w", encoding="utf-8") as f:
    f.write(text)

