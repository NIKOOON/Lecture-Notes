import os
import sys
import warnings

# 1. Підключаємося до заставки одразу при старті
try:
    import pyi_splash
    pyi_splash.update_text("Запуск середовища Python...")
except ImportError:
    pass

# Легкі базові імпорти (завантажуються миттєво)
import queue
import threading
from datetime import datetime
import tkinter as tk

# 2. Попереджаємо юзера перед найдовшою паузою
try:
    if 'pyi_splash' in sys.modules:
        pyi_splash.update_text("Завантаження PyTorch та CUDA")
except Exception:
    pass

# Важка артилерія: математика та робота з відеокартою
import torch
import numpy as np
from scipy.signal import resample

# 3. Завантаження моделі розпізнавання
try:
    if 'pyi_splash' in sys.modules:
        pyi_splash.update_text("Завантаження нейромереж (Whisper)...")
except Exception:
    pass

from faster_whisper import WhisperModel

# 4. Фінальний етап перед відкриттям вікна
try:
    if 'pyi_splash' in sys.modules:
        pyi_splash.update_text("Ініціалізація інтерфейсу та мультимедіа...")
except Exception:
    pass

# Графіка, аудіо та API
import customtkinter as ctk
from PIL import ImageGrab, ImageTk
import soundcard as sc
import google.generativeai as genai

#   py -3.12 -m PyInstaller --name "LectureNotes" --onedir --noconsole --splash "splash.png" --hidden-import="torch" --hidden-import="faster_whisper" --hidden-import="soundcard" --hidden-import="google.generativeai" --hidden-import="customtkinter" --hidden-import="PIL" --collect-all="faster_whisper" --collect-all="nvidia" --collect-all="customtkinter" --collect-all="PIL" --add-data "orange_theme.json;." main.py

# --- ФІКС МИЛЬНОГО ТЕКСТУ ДЛЯ WINDOWS ---
try:
    from ctypes import windll
    windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass
# ----------------------------------------


warnings.filterwarnings("ignore", module="soundcard")

try:
    torch.zeros(1).cuda()
except Exception:
    pass

np.fromstring = np.frombuffer

# Визначаємо шляхи
if getattr(sys, 'frozen', False):
    # Коли запущено як .exe
    script_dir = os.path.dirname(sys.executable)  # Папка поруч з .exe (для конспектів і ключа)
    bundle_dir = sys._MEIPASS                     # Папка _internal (для завантаження теми)
else:
    # Коли запущено як .py скрипт
    script_dir = os.path.dirname(os.path.abspath(__file__))
    bundle_dir = script_dir

# Налаштування теми
ctk.set_appearance_mode("dark")
theme_path = os.path.join(bundle_dir, "orange_theme.json")  # Шукаємо тему у bundle_dir!
ctk.set_default_color_theme(theme_path)

class LectureNotesApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Lecture Notes")
        self.geometry("900x600")
        self.minsize(800, 500)

        # Системні змінні
        self.is_recording = False
        self.audio_queue = queue.Queue()
        self.log_queue = queue.Queue()
        self.model = None
        self.script_dir = script_dir  # Просто беремо змінну, яку вже визначили зверху

        self._build_ui()
        self._load_api_key()
        
        # Запуск слухача логів (щоб UI не виснув)
        self.after(100, self._process_logs)

    def log(self, message):
        """Безпечно відправляє текст у графічне вікно з інших потоків"""
        self.log_queue.put(message)

    def _process_logs(self):
        """Оновлює текстове вікно в головному потоці"""
        while not self.log_queue.empty():
            msg = self.log_queue.get()
            self.textbox.insert("end", msg + "\n")
            self.textbox.see("end")
        self.after(100, self._process_logs)

    def _build_ui(self):
        # Головна сітка
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # === ЛІВА ПАНЕЛЬ (Сайдбар) ===
        self.sidebar = ctk.CTkFrame(self, width=250)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_rowconfigure(11, weight=1)
    

        self.logo_label = ctk.CTkLabel(self.sidebar, text="Налаштування", font=ctk.CTkFont(size=20, weight="bold"))
        self.logo_label.grid(row=0, column=0, padx=20, pady=(20, 10))

        # API Ключ
        self.api_label = ctk.CTkLabel(self.sidebar, text="Gemini API Key:")
        self.api_label.grid(row=1, column=0, padx=20, pady=(10, 0), sticky="w")
        self.api_entry = ctk.CTkEntry(self.sidebar, placeholder_text="Знайти можна на aistudio.google.com")
        self.api_entry.grid(row=2, column=0, padx=20, pady=(0, 10), sticky="ew")
        self.api_entry.bind("<FocusOut>", self.validate_key_on_focus_out)

        # Предмет
        self.subj_label = ctk.CTkLabel(self.sidebar, text="Назва предмета:")
        self.subj_label.grid(row=3, column=0, padx=20, pady=(10, 0), sticky="w")
        self.subj_entry = ctk.CTkEntry(self.sidebar, placeholder_text="Наприклад: Фінанси")
        self.subj_entry.grid(row=4, column=0, padx=20, pady=(0, 10), sticky="ew")

        # Мова лекції
        self.lang_label = ctk.CTkLabel(self.sidebar, text="Мова лекції:")
        self.lang_label.grid(row=5, column=0, padx=20, pady=(10, 0), sticky="w")
        self.lang_option = ctk.CTkOptionMenu(self.sidebar, values=["Українська", "Англійська"])
        self.lang_option.grid(row=6, column=0, padx=20, pady=(0, 10), sticky="ew")

        # Модель
        self.model_label = ctk.CTkLabel(self.sidebar, text="Модель Whisper:")
        self.model_label.grid(row=7, column=0, padx=20, pady=(10, 0), sticky="w")
        self.model_option = ctk.CTkOptionMenu(self.sidebar, values=["small", "medium", "large-v3"])
        self.model_option.set("medium")
        self.model_option.grid(row=8, column=0, padx=20, pady=(0, 10), sticky="ew")

        # Мікрофон
        self.mic_label = ctk.CTkLabel(self.sidebar, text="Джерело звуку:")
        self.mic_label.grid(row=9, column=0, padx=20, pady=(10, 0), sticky="w")
        
        self.mics = [m for m in sc.all_microphones(include_loopback=True) if m.isloopback]
        mic_names = [m.name for m in self.mics] if self.mics else ["Не знайдено"]
        self.mic_option = ctk.CTkOptionMenu(self.sidebar, values=mic_names)
        self.mic_option.grid(row=10, column=0, padx=20, pady=(0, 20), sticky="ew")

        # Blank space for switch placement
        self.sidebar.grid_rowconfigure(11, weight=1)

        # Світч теми
        self.switch_var = ctk.StringVar(value="on")
        self.theme_switch_widget = ctk.CTkSwitch(master=self.sidebar,  text="Dark Mode",  command=self.theme_switch, variable=self.switch_var, onvalue="on", offvalue="off")
        self.theme_switch_widget.grid(row=12, column=0, padx=20, pady=(0, 20), sticky="ew")

        # === ПРАВА ПАНЕЛЬ (Робоча зона) ===
        self.main_frame = ctk.CTkFrame(self)
        self.main_frame.grid(row=0, column=1, padx=20, pady=(0, 20), sticky="nsew")
        self.main_frame.grid_columnconfigure(0, weight=1)
        self.main_frame.grid_rowconfigure(1, weight=1)


        # Статус
        self.status_label = ctk.CTkLabel(self.main_frame, text="Готовий до роботи", font=ctk.CTkFont(size=18))
        self.status_label.grid(row=0, column=0, pady=(10, 10))

        # Текстове вікно
        self.textbox = ctk.CTkTextbox(self.main_frame, font=ctk.CTkFont(size=14))
        self.textbox.grid(row=1, column=0, padx=10, pady=10, sticky="nsew")

        # Кнопка Запису
        self.btn_record = ctk.CTkButton(self.main_frame, text="▶ Почати лекцію", height=50, 
                                        font=ctk.CTkFont(size=16, weight="bold"),
                                        command=self.toggle_recording)
        self.btn_record.grid(row=2, column=0, padx=10, pady=10, sticky="ew")
        # ЗАПАМ'ЯТОВУЄМО ОРИГІНАЛЬНИЙ КОЛІР ІЗ JSON-ТЕМИ
        self.default_btn_color = ctk.ThemeManager.theme["CTkButton"]["fg_color"]

    def _load_api_key(self):
        key_file = os.path.join(self.script_dir, "gemini_key.txt")
        if os.path.exists(key_file):
            with open(key_file, "r") as f:
                self.api_entry.insert(0, f.read().strip())
        self.log("[+] Інтерфейс завантажено. Введіть налаштування та натисніть 'Почати лекцію'.")

    # Варнінг агромний костиль

    def theme_switch(self):
        if getattr(self, "_is_animating", False):
            return
        self._is_animating = True
        self.theme_switch_widget.configure(state="disabled")
        # Даємо повзунку світча 150 мс, щоб він плавно переїхав
        self.after(150, self._start_circle_transition)

    def _start_circle_transition(self):
        self.update_idletasks()
        x = self.winfo_rootx()
        y = self.winfo_rooty()
        w = self.winfo_width()
        h = self.winfo_height()

        # 1. Фотографуємо поточний стан
        screenshot = ImageGrab.grab(bbox=(x, y, x + w, y + h))
        self._bg_photo = ImageTk.PhotoImage(screenshot)

        # 2. Розгортаємо вікно-привид
        self.overlay = tk.Toplevel(self)
        self.overlay.overrideredirect(True)
        self.overlay.geometry(f"{w}x{h}+{x}+{y}")
        self.overlay.attributes("-topmost", True)

        self.transition_canvas = tk.Canvas(self.overlay, width=w, height=h, highlightthickness=0, bd=0)
        self.transition_canvas.pack(fill="both", expand=True)
        self.transition_canvas.create_image(0, 0, image=self._bg_photo, anchor="nw")

        # 3. Готуємо кружечок (АЛЕ ТЕМУ ЩЕ НЕ МІНЯЄМО!)
        target_color = "#242424" if self.switch_var.get() == "on" else "#EBEBEB"

        self._circle_x = 60
        self._circle_y = h - 35
        self._max_radius = int((w**2 + h**2) ** 0.5)
        self._current_radius = 0
        self._step_radius = int(self._max_radius / 15)

        self._circle_id = self.transition_canvas.create_oval(
            self._circle_x, self._circle_y, self._circle_x, self._circle_y,
            fill=target_color, outline=""
        )

        # 4. Даємо Windows 50 мс, щоб вікно-привид 100% зафіксувалося на екрані, і запускаємо ріст
        self.after(50, self._animate_circle)

    def _animate_circle(self):
        if not hasattr(self, 'transition_canvas') or not self.transition_canvas.winfo_exists():
            self._is_animating = False
            return

        self._current_radius += self._step_radius
        r = self._current_radius
        
        self.transition_canvas.coords(
            self._circle_id,
            self._circle_x - r, self._circle_y - r,
            self._circle_x + r, self._circle_y + r
        )

        if self._current_radius < self._max_radius:
            self.after(15, self._animate_circle)
        else:
            # 5. КРУЖЕЧОК ЗАПОВНИВ ЕКРАН!
            # Тепер екран має суцільний колір. САМЕ ЗАРАЗ міняємо тему справжньої програми!
            if self.switch_var.get() == "on":
                ctk.set_appearance_mode("dark")
            else:
                ctk.set_appearance_mode("light")
            
            # Примушуємо програму перемалювати свої кнопки під шторкою
            self.update()
            
            # Чекаємо 150 мс, щоб Windows оновив верхню шапку вікна, і знімаємо шторку
            self.after(150, self._finish_transition)

    def _finish_transition(self):
        if hasattr(self, 'overlay') and self.overlay.winfo_exists():
            self.overlay.destroy()
        self.theme_switch_widget.configure(state="normal")
        self._is_animating = False

    def validate_key_on_focus_out(self, event=None):
        api_key = self.api_entry.get().strip()
        if not api_key:
            return
        # Запускаємо в окремому потоці, щоб інтерфейс не зависав на секунду
        threading.Thread(target=self._check_key_bg, args=(api_key,), daemon=True).start()

    def _check_key_bg(self, api_key):
        try:
            self.log("[*] Перевіряю введений API ключ...")
            genai.configure(api_key=api_key)
            # Робимо найшвидший запит до Google — просимо список моделей
            list(genai.list_models())
            self.log("[+] Gemini API ключ дійсний та збережений!")
            # Зберігаємо його тільки якщо він робочий
            with open(os.path.join(self.script_dir, "gemini_key.txt"), "w") as f:
                f.write(api_key)
        except Exception:
            self.log("[!] УВАГА: Введений API ключ недійсний. Перевірте його!")

    def toggle_recording(self):
        if not self.is_recording:
            # Зберігаємо ключ
            api_key = self.api_entry.get().strip()
            if not api_key:
                self.log("[!] Помилка: Введіть Gemini API Key!")
                return
            genai.configure(api_key=api_key)

            self.btn_record.configure(text="⏳ Завантаження...", state="disabled")
            self.status_label.configure(text="Ініціалізація нейромереж...", text_color="yellow")
            
            # Запускаємо процес у фоні, щоб інтерфейс не завис
            threading.Thread(target=self.start_process_thread).start()
        else:
            self.btn_record.configure(text="⏳ Завершення...", state="disabled")
            self.is_recording = False # Це зупинить цикл запису звуку

    def start_process_thread(self):
        try:
            subject = self.subj_entry.get().strip() or "Загальне"
            lang = "en" if self.lang_option.get() == "Англійська" else "uk"
            model_size = self.model_option.get()
            mic_name = self.mic_option.get()

            # Визначаємо залізо
            device_type = "cuda" if torch.cuda.is_available() else "cpu"
            comp_type = "float16" if device_type == "cuda" else "int8"
            
            self.log(f"[*] Завантаження Whisper ({model_size}) на {device_type.upper()}...")
            if not self.model:
                self.model = WhisperModel(model_size, device=device_type, compute_type=comp_type)

            # Папки
            base_dir = os.path.join(self.script_dir, "Конспекти", subject)
            os.makedirs(base_dir, exist_ok=True)
            now = datetime.now()
            self.output_file = os.path.join(base_dir, f"{now.strftime('%Y-%m-%d_%H-%M')}_raw.txt")
            self.summary_file = os.path.join(base_dir, f"{now.strftime('%Y-%m-%d_%H-%M')}_summary.md")
            open(self.output_file, 'w', encoding="utf-8").close()

            selected_mic = next((m for m in self.mics if m.name == mic_name), self.mics[0])
            self.log(f"[+] Слухаю: {selected_mic.name}")

            self.is_recording = True
            
            # Оновлюємо UI безпечно
            self.after(0, lambda: self.btn_record.configure(text="⏹ Зупинити та Зробити Конспект", state="normal", fg_color="darkred"))
            self.after(0, lambda: self.status_label.configure(text="🔴 Запис іде...", text_color="red"))

            # Запускаємо фоновий розпізнавач
            worker = threading.Thread(target=self.transcriber_worker, args=(lang, self.output_file))
            worker.start()

            # ГОЛОВНИЙ ЦИКЛ ЗАПИСУ ЗВУКУ
            native_sr = 48000
            chunk_duration = 15
            with selected_mic.recorder(samplerate=native_sr) as recorder:
                while self.is_recording:
                    chunk_data = []
                    # Перевіряємо кожну секунду, чи не натиснули кнопку СТОП
                    for _ in range(chunk_duration):
                        if not self.is_recording:
                            break
                        chunk_data.append(recorder.record(numframes=native_sr))
                    
                    if chunk_data:
                        self.audio_queue.put(np.concatenate(chunk_data))

            self.log("\n[!] Звук зупинено. Обробляю останні слова...")
            self.audio_queue.put(None)
            worker.join()

            self.log("\n[*] Відправляю текст до Gemini...")
            self.generate_summary(lang)

        except Exception as e:
            self.log(f"[!] Помилка системи: {e}")
            self.is_recording = False
            self.after(0, lambda: self.btn_record.configure(text="▶ Почати лекцію", state="normal", fg_color=self.default_btn_color))

    def transcriber_worker(self, lang, output_file):
        native_sr = 48000
        if lang == "uk":
            # Ми даємо йому приклад з великими літерами, комами, двокрапками, знаком питання і оклику.
            prompt_text = "Конспект лекції. Добрий день, шановні студенти! Сьогодні ми детально розглядаємо нову тему: терміни, правила та концепції. Чи є у вас запитання?"
        else:
            prompt_text = "Lecture transcript. Good morning, students! Today we are exploring a new topic: terminology, rules, and concepts. Are there any questions?"
        
        while True:
            audio_data = self.audio_queue.get()
            if audio_data is None: 
                break
                
            audio_mono = audio_data.mean(axis=1)
            num_samples = int(len(audio_mono) * (16000 / native_sr))
            audio_16k = resample(audio_mono, num_samples).astype(np.float32)
            
            if np.abs(audio_16k).mean() < 0.001:
                self.audio_queue.task_done()
                continue

            segments, _ = self.model.transcribe(
                audio_16k, language=lang, vad_filter=True, 
                vad_parameters=dict(min_silence_duration_ms=500), initial_prompt=prompt_text
            )
            
            text = " ".join([s.text for s in segments]).strip()
            if text:
                current_time = datetime.now().strftime("%H:%M")
                self.log(f"[{current_time}] {text}")
                with open(output_file, "a", encoding="utf-8") as f:
                    f.write(f"[{current_time}] {text}\n")
                    
            self.audio_queue.task_done()

    def generate_summary(self, lang):
        try:
            with open(self.output_file, "r", encoding="utf-8") as f:
                full_text = f.read()
            
            if len(full_text.strip()) > 50:
                ai_model = genai.GenerativeModel("gemini-3.8-flash")
                
                if lang == "uk":
                    prompt = f"""Ти — професійний університетський асистент. Твоє завдання — перетворити сирий транскрипт лекції (зроблений програмою розпізнавання голосу) на ідеальний, структурований конспект.

ОСНОВНІ ПРАВИЛА:
1. Виправлення помилок: У тексті є "глюки" розпізнавання (Whisper), обірвані слова або фонетично неправильно почуті терміни. Виправ їх, логічно спираючись на контекст лекції.
2. Збереження лексики: Максимально зберігай оригінальні терміни, професійну лексику та важливі цитати. Не переписуй усе "сухими" словами, якщо оригінал викладача звучить влучно.
3. Ідентифікація спікерів: Аналізуй сенс. Якщо звучить питання чи репліка, позначай це як "**Студент:**" або "**Аудиторія:**". Пояснення матеріалу позначай як "**Викладач:**".
4. Структура та форматування: Використовуй Markdown. Роби заголовки (##), марковані списки (-) та виділяй головне жирним шрифтом.
5. Мітки часу: Зберігай мітки часу ([HH:MM]) біля нових підтем, щоб було зрозуміло, коли це обговорювалося.

Текст лекції:
{full_text}"""
                else:
                    prompt = f"""You are a professional university assistant. Your task is to transform a raw speech-to-text lecture transcript into a perfect, structured study guide.

CORE RULES:
1. Fix AI Glitches: The transcript contains Whisper AI speech-to-text errors, misheard words, and phonetic mistakes. Fix them based on the academic context.
2. Preserve Originality: Keep the lecturer's original terminology, academic vocabulary, and key quotes intact. Do not over-summarize important explanations.
3. Speaker Identification: Deduce who is speaking based on context. Format as "**Lecturer:**" for material explanations and "**Student:**" / "**Question:**" for audience interactions.
4. Structure: Use elegant Markdown formatting (## headings, bullet points, bold text for key terms).
5. Timestamps: Include timestamps ([HH:MM]) next to main topics.
6. Bilingual Dictionary: At the very end of the summary, create a section exactly named "💡 Словник" and translate complex, specific, or academic English words from this lecture into Ukrainian.

Lecture Transcript:
{full_text}"""
                
                response = ai_model.generate_content(prompt)
                with open(self.summary_file, "w", encoding="utf-8") as f:
                    f.write(response.text)
                self.log(f"\n[+] ГОТОВО! Конспект збережено у:\n{self.summary_file}")
            else:
                self.log("[!] Тексту занадто мало.")
        except Exception as e:
            self.log(f"[!] Помилка ШІ: {e}")
        finally:
            self.after(0, lambda: self.btn_record.configure(text="▶ Почати нову лекцію", state="normal", fg_color=self.default_btn_color))
            self.after(0, lambda: self.status_label.configure(text="Готовий до роботи", text_color="white"))

if __name__ == "__main__":
    app = LectureNotesApp()
    app.update()

    # === ЗАКРИВАЄМО ЕКРАН ЗАВАНТАЖЕННЯ ===
    try:
        import pyi_splash
        pyi_splash.close()
    except ImportError:
        pass  # Якщо запускаємо просто як .py скрипт, ігноруємо
    
    app.mainloop()