import re

with open("src/browser_isveren.py", "r", encoding="utf-8") as f:
    text = f.read()

# Fix the local import issue
text = text.replace("        import time\n        if len(driver.window_handles) > 1:", "        if len(driver.window_handles) > 1:")

# Also remove element_to_be_clickable for presence_of_element_located inside "secim" logic, since hidden dropdowns throw "Not displayed".
# In HTML, Select dropdowns are often "hidden" by CSS and thus fail `is_displayed()` checks!
text = text.replace('wait.until(EC.element_to_be_clickable((By.ID, "secim")))', 'wait.until(EC.presence_of_element_located((By.ID, "secim")))')
text = text.replace('wait.until(EC.element_to_be_clickable((By.ID, "muf_secim")))', 'wait.until(EC.presence_of_element_located((By.ID, "muf_secim")))')
text = text.replace('wait.until(EC.element_to_be_clickable((By.ID, "secimBelirle_donem_yil_ay_index_bas")))', 'wait.until(EC.presence_of_element_located((By.ID, "secimBelirle_donem_yil_ay_index_bas")))')
text = text.replace('wait.until(EC.element_to_be_clickable((By.ID, "secimBelirle_donem_yil_ay_index_bit")))', 'wait.until(EC.presence_of_element_located((By.ID, "secimBelirle_donem_yil_ay_index_bit")))')

# Make sure we don't accidentally do element_to_be_clickable on any hidden Select field.
with open("src/browser_isveren.py", "w", encoding="utf-8") as f:
    f.write(text)

