import io
import base64
import torch
import threading
from transformers import TrOCRProcessor, VisionEncoderDecoderModel
from PIL import Image
from src.config import MODEL_DIR

processor = None
model = None
_model_lock = threading.Lock()

def _load_model():
    global processor, model
    if model is None:
        with _model_lock:
            if model is None: # Double-checked locking
                print("Model yükleniyor... (Lütfen bekleyin)")
                processor = TrOCRProcessor.from_pretrained(MODEL_DIR)
                model = VisionEncoderDecoderModel.from_pretrained(MODEL_DIR)
                model.eval()
                print("Model kullanıma hazır!")

def solve(base64_image: str) -> str:
    _load_model() # Sadece ilk çağrıda yüklenir, sonraki çağrılarda direkt geçer
    
    image_data = base64.b64decode(base64_image)
    image_source = io.BytesIO(image_data)
    image = Image.open(image_source).convert("RGB")
    
    pixel_values = processor(image, return_tensors="pt").pixel_values
    with torch.no_grad():
        generated_ids = model.generate(
            pixel_values, max_length=10, min_length=3, num_beams=4, early_stopping=True
        )
    
    pred_text = processor.batch_decode(generated_ids, skip_special_tokens=True)[0]
    return pred_text.strip().replace(" ", "").upper()
