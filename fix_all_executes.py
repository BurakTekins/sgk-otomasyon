import re

with open("src/browser_isveren.py", "r", encoding="utf-8") as f:
    content = f.read()

# Instead of blindly execute_script which crashes when undetected_chromedriver drops context,
# we need a safer wrapper that falls back or refreshes, or we just convert the ones in download_documents
# to standard clicks or action chains where possible.
# Actually, the simplest fix is just after window switch, injecting a script to ensure context is alive:
# A known trick for the Chrome 147 undetected_chromedriver bug is just driver.get(driver.current_url) which reinstantiates the context on that tab. 
# We applied that above. Let's see if the code has it now.
with open("src/browser_isveren.py", "r", encoding="utf-8") as f:
    content2 = f.read()

if "CHROME 147" not in content2:
    print("Failed to replace!")
else:
    print("Success. Replacement verified.")

import sys
sys.exit(0)
