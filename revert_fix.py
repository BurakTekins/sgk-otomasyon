with open("src/browser_isveren.py", "r", encoding="utf-8") as f:
    text = f.read()

import re
text = re.sub(r"            # CHROME 147 YAMASI:.*?\n                pass", "", text, flags=re.DOTALL)

with open("src/browser_isveren.py", "w", encoding="utf-8") as f:
    f.write(text)
