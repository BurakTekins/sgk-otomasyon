import re

with open("src/main.py", "r") as f:
    text = f.read()

# We need to change run_automation logic to use thread_pool
# First find the def run_automation body
