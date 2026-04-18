import re

with open("src/browser_isveren.py", "r", encoding="utf-8") as f:
    text = f.read()

# Since we removed target="_blank" from the FORM and now the browser is definitely staying in ONE handle according to logs:
# INFO: [[ANKARA-ERYAMAN] 49534357280/15] Yeni sekmeye geçildi. 
# WAIT. the log says Yeni sekmeye gecildi. That means len(driver.window_handles) > 1 IS STILL TRUE!!
# The login portal probably opened the link using javascript `window.open`, NOT a form with target=_blank.
# Or it did it via something else.
