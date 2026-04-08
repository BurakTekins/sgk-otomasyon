import google.generativeai as genai
from src.config import GEMINI_API_KEY

genai.configure(api_key=GEMINI_API_KEY)

def solve(base64_image: str) -> str:
    # Set up the model
    # The prompt explicitly specifies gemini-1.5-flash
    model = genai.GenerativeModel('gemini-1.5-flash')
    
    # We pass the image as a dictionary with mime_type and base64 data to Gemini
    image_part = {
        "mime_type": "image/png",
        "data": base64_image
    }
    
    prompt = "This is a CAPTCHA image. Return only the characters you see, nothing else."
    
    response = model.generate_content([image_part, prompt])
    
    # Return the raw string response stripped of whitespace
    return response.text.replace(" ", "").strip()
