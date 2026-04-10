import os
import threading
import logging
import customtkinter as ctk
import tkinter.filedialog as fd

from src.main import run_automation

# Karanlık tema ve mavi renkler
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

class TextboxHandler(logging.Handler):
    """Log kayıtlarını arayüzdeki TextBox içine yazdıran özel logging handler."""
    def __init__(self, textbox):
        super().__init__()
        self.textbox = textbox

    def emit(self, record):
        msg = self.format(record)
        # GUI thread'ine mesajı ekle
        def append():
            self.textbox.configure(state="normal")
            self.textbox.insert(ctk.END, msg + "\n")
            self.textbox.see(ctk.END)
            self.textbox.configure(state="disabled")
        self.textbox.after(0, append)


class App(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("SGK Otomasyon Botu")
        self.geometry("600x500")

        # 1. DOSYA SEÇİM ALANI
        self.frame_top = ctk.CTkFrame(self)
        self.frame_top.pack(pady=20, padx=20, fill="x")

        self.btn_select_file = ctk.CTkButton(self.frame_top, text="Excel Dosyası Seç", command=self.select_file)
        self.btn_select_file.pack(side="left", padx=10, pady=10)

        self.lbl_file_path = ctk.CTkLabel(self.frame_top, text="Dosya seçilmedi...", text_color="gray")
        self.lbl_file_path.pack(side="left", padx=10, pady=10)
        self.selected_excel = ""

        # 2. DÖNEM GİRİŞ ALANI VE KONTROLLER
        self.frame_mid = ctk.CTkFrame(self)
        self.frame_mid.pack(pady=10, padx=20, fill="x")

        self.lbl_period = ctk.CTkLabel(self.frame_mid, text="Yıl / Ay Seçimi: ")
        self.lbl_period.pack(side="left", padx=10, pady=10)

        # Yıl ComboBox
        years = [str(y) for y in range(2023, 2031)]
        self.combo_year = ctk.CTkComboBox(self.frame_mid, values=years, width=80)
        self.combo_year.set("2026") # default
        self.combo_year.pack(side="left", padx=5, pady=10)

        # Ay ComboBox
        months = [f"{m:02d}" for m in range(1, 13)]
        self.combo_month = ctk.CTkComboBox(self.frame_mid, values=months, width=60)
        self.combo_month.set("02") # default
        self.combo_month.pack(side="left", padx=5, pady=10)

        # Görünmez/Görünür Tarayıcı (Headless Mode) Checkbox
        self.chk_headless = ctk.CTkCheckBox(self.frame_mid, text="Tarayıcıyı Gizle (Arka Plan)")
        self.chk_headless.select() # Varsayılan olarak arka planda çalışsın
        self.chk_headless.pack(side="left", padx=20, pady=10)

        self.btn_stop = ctk.CTkButton(self.frame_mid, text="DURDUR", command=self.stop_automation, fg_color="gray", hover_color="darkred", state="disabled")
        self.btn_stop.pack(side="right", padx=10, pady=10)

        self.btn_start = ctk.CTkButton(self.frame_mid, text="BAŞLAT", command=self.start_automation, fg_color="green", hover_color="darkgreen")
        self.btn_start.pack(side="right", padx=10, pady=10)

        # 3. LOG EKRANI
        self.frame_log = ctk.CTkFrame(self)
        self.frame_log.pack(pady=10, padx=20, fill="both", expand=True)

        self.lbl_log = ctk.CTkLabel(self.frame_log, text="İşlem Kayıtları (Log):", font=("Arial", 12, "bold"))
        self.lbl_log.pack(anchor="w", padx=10, pady=(10,0))

        self.textbox_log = ctk.CTkTextbox(self.frame_log, wrap="word", state="disabled")
        self.textbox_log.pack(pady=10, padx=10, fill="both", expand=True)

        # Logları TextBox'a aktaran handler'ı başlat
        self.gui_handler = TextboxHandler(self.textbox_log)

        # Durdurma Event'i
        self.stop_event = threading.Event()

    def select_file(self):
        filepath = fd.askopenfilename(
            title="Şifre Excel'ini Seçin",
            filetypes=(("Excel Dosyaları", "*.xlsx *.xls"), ("Tüm Dosyalar", "*.*"))
        )
        if filepath:
            self.selected_excel = filepath
            # Uzun yolu kisaltarak goster
            display_name = os.path.basename(filepath)
            self.lbl_file_path.configure(text=display_name, text_color="white")

    def stop_automation(self):
        self.stop_event.set()
        self.btn_stop.configure(state="disabled", text="DURDURULUYOR...")
        self._log_to_textbox("\n-- İptal komutu verildi, mevcut işlem bitince (veya döngü başına dönünce) sistem duracak... --\n")

    def start_automation(self):
        period = f"{self.combo_year.get()}-{self.combo_month.get()}"
        if not self.selected_excel:
            self._log_to_textbox("HATA: Lütfen bir Excel dosyası seçin!")
            return
        
        self.btn_start.configure(state="disabled", text="ÇALIŞIYOR...")
        self.btn_stop.configure(state="normal", text="DURDUR", fg_color="red")
        self.btn_select_file.configure(state="disabled")
        self.combo_year.configure(state="disabled")
        self.combo_month.configure(state="disabled")
        self.chk_headless.configure(state="disabled")

        self.chk_headless.configure(state="disabled")

        self.stop_event.clear() # Başlarken iptal emrini temizle

        is_headless = self.chk_headless.get() == 1
        self._log_to_textbox(f"Baştılıyor... Dosya: {os.path.basename(self.selected_excel)}, Dönem: {period}, Tarayıcı Gizli: {is_headless}")
        
        # UI donmaması için botu arka plan (thread) içinde başlatıyoruz
        thread = threading.Thread(target=self.run_bot_thread, args=(self.selected_excel, period, is_headless))
        thread.daemon = True
        thread.start()

    def run_bot_thread(self, excel_path, period, is_headless):
        try:
            # Otomasyonu çağırırken ekrandaki GUI Handler ve Event'i yolluyoruz
            run_automation(excel_path=excel_path, period=period, gui_handler=self.gui_handler, stop_event=self.stop_event, is_headless=is_headless)
            self._log_to_textbox("\nİŞLEM TAMAMLANDI VEYA DURDURULDU!")
        except Exception as e:
            self._log_to_textbox(f"\nBEKLENMEYEN HATA: {e}")
        finally:
            # Bot bitince butonları geri aç
            def reset_buttons():
                self.btn_start.configure(state="normal", text="BAŞLAT")
                self.btn_stop.configure(state="disabled", text="DURDUR", fg_color="gray")
                self.btn_select_file.configure(state="normal")
                self.combo_year.configure(state="normal")
                self.combo_month.configure(state="normal")
                self.chk_headless.configure(state="normal")
            self.after(0, reset_buttons)

    def _log_to_textbox(self, message):
        """Doğrudan log kutusuna yazı yazdırmak için yardımcı fonksiyon."""
        def append():
            self.textbox_log.configure(state="normal")
            self.textbox_log.insert(ctk.END, message + "\n")
            self.textbox_log.see(ctk.END)
            self.textbox_log.configure(state="disabled")
        self.after(0, append)


if __name__ == "__main__":
    app = App()
    app.mainloop()