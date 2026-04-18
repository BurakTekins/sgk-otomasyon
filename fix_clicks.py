import re

with open("src/browser_isveren.py", "r", encoding="utf-8") as f:
    text = f.read()

# Replace execute_script clicks with ActionChains or native clicks inside download_documents
# Actually, since the Context is lost, ANY selenium interaction (like find_element or click) might throw "Runtime.evaluate" if it uses javascript under the hood (which UC does).
# Let's verify which exact line fails in the original code without the get() patch.
