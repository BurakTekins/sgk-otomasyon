import os
import threading
import logging
import customtkinter as ctk
import tkinter.filedialog as fd
from datetime import datetime

import sys
from src.main import run_automation
from src.config import MODEL_DIR, CHROMIUM_EXECUTABLE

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
        
        self._startup_checks()

        self.title("SGK Otomasyon Botu")
        self.geometry("850x750") # İki bar sığması için biraz uzattık

        # 1. DOSYA SEÇİM ALANI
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
        self.selected_output_dir = ""

       # 2. DÖNEM GİRİŞ ALANI VE KONTROLLER
        self.frame_mid = ctk.CTkFrame(self)
        self.frame_mid.pack(pady=10, padx=20, fill="x")

        self.lbl_period = ctk.CTkLabel(self.frame_mid, text="Yıl / Ay Seçimi: ")
        self.lbl_period.pack(side="left", padx=10, pady=10)

        # O anki sistem tarihini al
        su_an = datetime.now()
        guncel_yil = str(su_an.year)
        guncel_ay = f"{su_an.month:02d}"

        # Yıl ComboBox
        years = [str(y) for y in range(2023, 2031)]
        self.combo_year = ctk.CTkComboBox(self.frame_mid, values=years, width=80)
        self.combo_year.set(guncel_yil) # <-- Dinamik sistem yılı
        self.combo_year.pack(side="left", padx=5, pady=10)

        # Ay ComboBox
        months = [f"{m:02d}" for m in range(1, 13)]
        self.combo_month = ctk.CTkComboBox(self.frame_mid, values=months, width=60)
        self.combo_month.set(guncel_ay) # <-- Dinamik sistem ayı
        self.combo_month.pack(side="left", padx=5, pady=10)

        # Görünmez/Görünür Tarayıcı (Headless Mode) Checkbox
        self.chk_headless = ctk.CTkCheckBox(self.frame_mid, text="Tarayıcıyı Gizle (Arka Plan)")
        self.chk_headless.select() # Varsayılan olarak arka planda çalışsın
        self.chk_headless.pack(side="left", padx=20, pady=10)

        self.btn_stop = ctk.CTkButton(self.frame_mid, text="DURDUR", command=self.stop_automation, fg_color="gray", hover_color="darkred", state="disabled")
        self.btn_stop.pack(side="right", padx=10, pady=10)

        self.btn_start = ctk.CTkButton(self.frame_mid, text="BAŞLAT", command=self.start_automation, fg_color="green", hover_color="darkgreen")
        self.btn_start.pack(side="right", padx=10, pady=10)

        # 2.5 ÇİFT PROGRESS BAR EKRANI
        self.frame_progress = ctk.CTkFrame(self)
        self.frame_progress.pack(pady=(0, 10), padx=20, fill="x")

        # --- E-Bildirge Progress ---
        self.lbl_prog_eb = ctk.CTkLabel(self.frame_progress, text="E-BİLDİRGE | İlerleme: 0 / 0 | Başarılı: 0 | Hatalı: 0", font=("Arial", 12, "bold"), text_color="#4da6ff")
        self.lbl_prog_eb.pack(pady=(10, 0))
        
        self.bar_eb = ctk.CTkProgressBar(self.frame_progress, progress_color="#4da6ff")
        self.bar_eb.pack(fill="x", padx=20, pady=(5, 10))
        self.bar_eb.set(0)

        # --- İşveren Progress ---
        self.lbl_prog_isv = ctk.CTkLabel(self.frame_progress, text="İŞVEREN | İlerleme: 0 / 0 | Başarılı: 0 | Hatalı: 0", font=("Arial", 12, "bold"), text_color="#ffb347")
        self.lbl_prog_isv.pack(pady=(5, 0))
        
        self.bar_isv = ctk.CTkProgressBar(self.frame_progress, progress_color="#ffb347")
        self.bar_isv.pack(fill="x", padx=20, pady=(5, 15))
        self.bar_isv.set(0)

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

    def _startup_checks(self):
        errors = []
        if not os.path.exists(MODEL_DIR):
            errors.append(f"❌ CHAMPION_V2 (Captcha Modeli) klasörü bulunamadı!\nBeklenen Konum: {MODEL_DIR}")
        
        # Eğer config'de executable atanmışsa ve yoksa
        if CHROMIUM_EXECUTABLE and not os.path.exists(CHROMIUM_EXECUTABLE):
            errors.append(f"❌ Chromium tarayıcısı bulunamadı!\nBeklenen Konum: {CHROMIUM_EXECUTABLE}")
            
        if errors:
            import tkinter.messagebox as messagebox
            messagebox.showerror("Başlangıç Hatası", "Programın çalışması için gerekli dosyalar eksik:\n\n" + "\n\n".join(errors))
            sys.exit(1)

    def select_directory(self):
        dirpath = fd.askdirectory(title="Çıktı Klasörünü Seçin")
        if dirpath:
            self.selected_output_dir = dirpath
            display_name = os.path.basename(dirpath) or dirpath
            self.lbl_dir_path.configure(text=display_name, text_color="white")

    def select_file(self):
        filepath = fd.askopenfilename(
            title="Şifre Excel'ini Seçin",
            filetypes=(("Excel Dosyaları", "*.xlsx *.xls"), ("Tüm Dosyalar", "*.*"))
        )
        if filepath:
            self.selected_excel = filepath
            display_name = os.path.basename(filepath)
            self.lbl_file_path.configure(text=display_name, text_color="white")

    def stop_automation(self):
        self.stop_event.set()
        self.btn_stop.configure(state="disabled", text="DURDURULUYOR...")
        self._log_to_textbox("\n-- DURDURMA KOMUTU VERİLDİ. Mevcut işlem bitince duracak. --\n")

    def start_automation(self):
        period = f"{self.combo_year.get()}-{self.combo_month.get()}"
        if not self.selected_excel:
            self._log_to_textbox("HATA: Lütfen bir Excel dosyası seçin!")
            return
            
        if not self.selected_output_dir:
            self._log_to_textbox("HATA: Lütfen Çıktı Klasörü (Output Dir) seçin!")
            return
        
        self.btn_start.configure(state="disabled", text="ÇALIŞIYOR...")
        self.btn_stop.configure(state="normal", text="DURDUR", fg_color="red")
        self.btn_select_file.configure(state="disabled")
        self.btn_select_dir.configure(state="disabled")
        self.combo_year.configure(state="disabled")
        self.combo_month.configure(state="disabled")
        self.chk_headless.configure(state="disabled")

        self.stop_event.clear() 
        
        # Barları sıfırla
        self.bar_eb.set(0)
        self.lbl_prog_eb.configure(text="E-BİLDİRGE | İlerleme: 0 / 0 | Başarılı: 0 | Hatalı: 0")
        self.bar_isv.set(0)
        self.lbl_prog_isv.configure(text="İŞVEREN | İlerleme: 0 / 0 | Başarılı: 0 | Hatalı: 0")

        is_headless = self.chk_headless.get() == 1
        self._log_to_textbox(f"Baştılıyor... Dosya: {os.path.basename(self.selected_excel)}, Dönem: {period}, Tarayıcı Gizli: {is_headless}")
        
        thread = threading.Thread(target=self.run_bot_thread, args=(self.selected_excel, period, is_headless, self.selected_output_dir))
        thread.daemon = True
        thread.start()

    def run_bot_thread(self, excel_path, period, is_headless, output_dir):
        try:
            summary = run_automation(excel_path=excel_path, period=period, gui_handler=self.gui_handler, stop_event=self.stop_event, is_headless=is_headless, output_dir=output_dir, progress_callback=self.update_progress, error_callback=self.show_critical_error)
            self._log_to_textbox("\nİŞLEM TAMAMLANDI VEYA DURDURULDU!")
            if summary:
                self.show_summary_popup(summary)
        except Exception as e:
            self._log_to_textbox(f"\nBEKLENMEYEN HATA: {e}")
        finally:
            def reset_buttons():
                self.btn_start.configure(state="normal", text="BAŞLAT")
                self.btn_stop.configure(state="disabled", text="DURDUR", fg_color="gray")
                self.btn_select_file.configure(state="normal")
                self.btn_select_dir.configure(state="normal")
                self.combo_year.configure(state="normal")
                self.combo_month.configure(state="normal")
                self.chk_headless.configure(state="normal")
            self.after(0, reset_buttons)

    def _log_to_textbox(self, message):
        def append():
            self.textbox_log.configure(state="normal")
            self.textbox_log.insert(ctk.END, message + "\n")
            self.textbox_log.see(ctk.END)
            self.textbox_log.configure(state="disabled")
        self.after(0, append)

    def show_critical_error(self, message):
        def popup():
            from tkinter import messagebox
            messagebox.showerror("Kritik Hata", message)
        self.after(0, popup)

    def update_progress(self, eb_curr, eb_tot, eb_succ, eb_fail, isv_curr, isv_tot, isv_succ, isv_fail):
        """İki ayrı ilerleme çubuğunu ve metni günceller."""
        def update():
            # E-Bildirge
            eb_val = eb_curr / eb_tot if eb_tot > 0 else 0
            self.bar_eb.set(eb_val)
            self.lbl_prog_eb.configure(text=f"E-BİLDİRGE | İlerleme: {eb_curr} / {eb_tot} | Başarılı: {eb_succ} | Hatalı: {eb_fail}")

            # İşveren
            isv_val = isv_curr / isv_tot if isv_tot > 0 else 0
            self.bar_isv.set(isv_val)
            self.lbl_prog_isv.configure(text=f"İŞVEREN | İlerleme: {isv_curr} / {isv_tot} | Başarılı: {isv_succ} | Hatalı: {isv_fail}")
            
        self.after(0, update)

    def show_summary_popup(self, summary_data):
        def popup():
            win = ctk.CTkToplevel(self)
            win.title("İşlem Özeti")
            win.geometry("350x250")
            win.attributes("-topmost", True)
            
            lbl_title = ctk.CTkLabel(win, text="🏆 Otomasyon Tamamlandı", font=("Arial", 16, "bold"))
            lbl_title.pack(pady=15)
            
            ctk.CTkLabel(win, text=f"Toplam Firma Sayısı: {summary_data.get('total', 0)}").pack(pady=5)
            ctk.CTkLabel(win, text=f"Başarıyla İndirilenler: {summary_data.get('success', 0)}", text_color="green").pack(pady=5)
            ctk.CTkLabel(win, text=f"Hata Alanlar: {summary_data.get('failed', 0)}", text_color="red").pack(pady=5)
            
            audit_failed = summary_data.get('audit_failed', 0)
            if audit_failed > 0:
                ctk.CTkLabel(win, text=f"Fiziksel Denetimden Geçemeyenler: {audit_failed}", text_color="orange").pack(pady=5)

            btn_ok = ctk.CTkButton(win, text="Tamam", command=win.destroy)
            btn_ok.pack(pady=20)
            
        self.after(0, popup)


if __name__ == "__main__":
    app = App()
    app.mainloop()