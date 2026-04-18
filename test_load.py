from src.config import MODEL_DIR
import os
from transformers import TrOCRProcessor, ViTImageProcessor, AutoTokenizer
print("Loading from", MODEL_DIR)
try:
    processor = TrOCRProcessor.from_pretrained(MODEL_DIR)
    print("Success TrOCRProcessor")
except Exception as e:
    print("Failed TrOCRProcessor:", type(e), e)
