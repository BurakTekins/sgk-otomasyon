import re

with open("src/browser_isveren.py", "r", encoding="utf-8") as f:
    text = f.read()

# Replace presence_of_element_located with element_to_be_clickable for clicks
text = re.sub(r'presence_of_element_located\(\(By\.XPATH, "//a\[@href=\'\#\' and normalize-space\(\)=\'İŞVEREN\'\]"\)\)', r'element_to_be_clickable((By.XPATH, "//a[@href=\'#\' and normalize-space()=\'İŞVEREN\']"))', text)
text = re.sub(r'presence_of_element_located\(\(By\.ID, "menuForm:anaMenu1subItem0"\)\)', r'element_to_be_clickable((By.ID, "menuForm:anaMenu1subItem0"))', text)

with open("src/browser_isveren.py", "w", encoding="utf-8") as f:
    f.write(text)

