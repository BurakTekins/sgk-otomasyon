import io
import base64
import torch
from transformers import TrOCRProcessor, VisionEncoderDecoderModel
from PIL import Image

from src.config import MODEL_DIR

print("Model yükleniyor... (Lütfen bekleyin)")
processor = TrOCRProcessor.from_pretrained(MODEL_DIR)
model = VisionEncoderDecoderModel.from_pretrained(MODEL_DIR)
model.eval()
print("Model kullanıma hazır!")

def solve(base64_image: str) -> str:
    """
    Takes a base64 encoded image string, solves the captcha using TrOCR,
    and returns the text.
    """
    image_data = base64.b64decode(base64_image)
    image_source = io.BytesIO(image_data)
    
    # Resmi aç ve RGB'ye çevir
    image = Image.open(image_source).convert("RGB")
    
    # Resmi modelin anlayacağı piksellere çevir
    pixel_values = processor(image, return_tensors="pt").pixel_values
    
    # Modeli tahmin etmeye zorla
    with torch.no_grad():
        generated_ids = model.generate(
            pixel_values,
            max_length=10, 
            min_length=3,
            num_beams=4, 
            early_stopping=True
        )
    
    # Çıkan sonucu harflere çevir ve boşlukları temizle
    pred_text = processor.batch_decode(generated_ids, skip_special_tokens=True)[0]
    return pred_text.strip().replace(" ", "").upper()
