import os
from google import genai
from dotenv import load_dotenv

load_dotenv()

# Client kurulumu
client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))

print("--- MEVCUT MODELLERİN LİSTESİ ---")
try:
    # Tüm modelleri çekiyoruz
    model_list = client.models.list()
    
    found_any = False
    for model in model_list:
        # İsmin içinde '3.1' veya 'flash' geçenleri yakalayalım
        print(f"Kullanılabilir: {model.name}")
        found_any = True

    if not found_any:
        print("Hiç model listelenemedi. API anahtarını kontrol et kanka.")

except Exception as e:
    print(f"Hata: {e}")

print("\n--- TEST İSTEĞİ (Tahmin: gemini-3.1-flash-lite-preview) ---")
try:
    # Genelde yeni modellerin sonunda -preview olur, bir de böyle deneyelim:
    test_model = 'gemini-3.1-flash-lite-preview' 
    response = client.models.generate_content(
        model=test_model,
        contents="BAGLANTI TESTI"
    )
    print(f"Başarılı! {test_model} çalışıyor.")
except:
    print(f"Tahmin tutmadı: {test_model} de bulunamadı.")