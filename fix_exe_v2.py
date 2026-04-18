import re

# 1. Update config.py
with open("src/config.py", "w") as f:
    f.write('''import os
import sys
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

HEADLESS_STR = os.environ.get("HEADLESS", "false").lower()
HEADLESS = HEADLESS_STR in ("true", "1", "yes")

# EXE UYUMU: sys.frozen kontrolü ile kök dizini bulma
if getattr(sys, 'frozen', False):
    BASE_DIR = Path(sys.executable).parent
else:
    BASE_DIR = Path(__file__).parent.parent

DOWNLOAD_DIR = str((BASE_DIR / "testpdf").resolve())
MODEL_DIR = str((BASE_DIR / "CHAMPION_V2").resolve())
''')

# 2. Update captcha.py
with open("src/captcha.py", "w") as f:
    f.write('''import io
import base64
import torch
from transformers import TrOCRProcessor, VisionEncoderDecoderModel
from PIL import Image
from src.config import MODEL_DIR

processor = None
model = None

def _load_model():
    global processor, model
    if model is None:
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
''')

'''
3. Update gui.py
We'll read gui.py and insert the directory selection logic using AST/replace logic.
'''
with open("src/gui.py", "r") as f:
    gui_text = f.read()

# Insert the specific UI components
ui_insertion = '''        # 1. DOSYA SEÇİM ALANI
        self.frame_top = ctk.CTkFrame(self)
        self.frame_top.pack(pady=20, padx=20, fill="x")

        self.btn_select_file = ctk.CTkButton(self.frame_top, text="Excel Dosyası Seç", command=self.select_file)
        self.btn_select_file.grid(row=0, column=0, padx=10, pady=10)

        self.lbl_file_path = ctk.CTkLabel(self.frame_top, text="Dosya seçilmedi...", text_color="gray")
        self.lbl_file_path.grid(row=0, column=1, padx=10, pady=10, sticky="w")
        self.selected_excel = ""

        self.btn_select_dir = ctk.CTkButton(self.frame_top, text="Çıktı Klasörü Seç", command=self.select_directory)
        self.btn_select_dir.grid(row=1, column=0, padx=10, pady=10)

        self.lbl_dir_path = ctk.CTkLabel(self.frame_top, text="Klasör seçilmedi...", text_color="gray")
        self.lbl_dir_path.grid(row=1, column=1, padx=10, pady=10, sticky="w")
        self.selected_output_dir = ""'''

gui_text = re.sub(
    r'        # 1\. DOSYA SEÇİM ALANI.*?self\.selected_excel = ""', 
    ui_insertion, 
    gui_text, 
    flags=re.DOTALL
)

# Insert select_directory function
func_insertion = '''    def select_directory(self):
        dirpath = fd.askdirectory(title="Çıktı Klasörünü Seçin")
        if dirpath:
            self.selected_output_dir = dirpath
            display_name = os.path.basename(dirpath) or dirpath
            self.lbl_dir_path.configure(text=display_name, text_color="white")

    def select_file(self):'''

gui_text = gui_text.replace("    def select_file(self):", func_insertion)

# Update start_automation validations
start_auto_old = '''        if not self.selected_excel:
            self._log_to_textbox("HATA: Lütfen bir Excel dosyası seçin!")
            return'''

start_auto_new = '''        if not self.selected_excel:
            self._log_to_textbox("HATA: Lütfen bir Excel dosyası seçin!")
            return
            
        if not self.selected_output_dir:
            self._log_to_textbox("HATA: Lütfen Çıktı Klasörü (Output Dir) seçin!")
            return'''

gui_text = gui_text.replace(start_auto_old, start_auto_new)

# Update button disables
gui_text = gui_text.replace(
    'self.btn_select_file.configure(state="disabled")',
    'self.btn_select_file.configure(state="disabled")\n        self.btn_select_dir.configure(state="disabled")'
)
gui_text = gui_text.replace(
    'self.btn_select_file.configure(state="normal")',
    'self.btn_select_file.configure(state="normal")\n                self.btn_select_dir.configure(state="normal")'
)

# Update thread launch args
gui_text = gui_text.replace(
    "args=(self.selected_excel, period, is_headless)",
    "args=(self.selected_excel, period, is_headless, self.selected_output_dir)"
)
gui_text = gui_text.replace(
    "def run_bot_thread(self, excel_path, period, is_headless):",
    "def run_bot_thread(self, excel_path, period, is_headless, output_dir):"
)

# Update run_automation call
gui_text = gui_text.replace(
    "is_headless=is_headless)",
    "is_headless=is_headless, output_dir=output_dir)"
)

with open("src/gui.py", "w") as f:
    f.write(gui_text)

