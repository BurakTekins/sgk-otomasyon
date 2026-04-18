with open("src/browser_isveren.py", "r", encoding="utf-8") as f:
    c = f.read()

import re
c = c.replace("""        # Chrome 147 bug fix: Remove target="_blank" from the form so it opens in the same tab
        driver.execute_script("document.querySelectorAll('form').forEach(f => f.removeAttribute('target'));")
        
        # Chrome 147 bug fix: Remove target="_blank" from the form so it opens in the same tab
        driver.execute_script("document.querySelectorAll('form').forEach(f => f.removeAttribute('target'));")""", 
        """        # Chrome 147 bug fix: Remove target="_blank" from the form so it opens in the same tab
        driver.execute_script("document.querySelectorAll('form').forEach(f => f.removeAttribute('target'));")""")

with open("src/browser_isveren.py", "w", encoding="utf-8") as f:
    f.write(c)

