# -*- coding: utf-8 -*-
"""Тренуємо розум — етап 1.1. Підготовка проєкту вікторини."""
import json
import os
import re
import sys
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

# У зібраному .exe налаштування зберігаються поруч із самим exe,
# а не в тимчасовій теці PyInstaller.
APP_DIR = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
CONFIG_PATH = APP_DIR / "settings.json"

FIELDS = [
    ("quiz_file", "Текстовий файл вікторини", "file"),
    ("background", "Фонове зображення", "image"),
    ("banner", "Плашка (логотип і лічильник)", "image"),
    ("timer", "Відео таймера", "video"),
    ("output_dir", "Папка для готових відео", "dir"),
]

class QuizSetupApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Тренуємо розум — створення вікторин")
        self.geometry("940x710")
        self.minsize(800, 620)
        self.configure(bg="#f3f5f7")
        self.vars = {key: tk.StringVar() for key, _, _ in FIELDS}
        self.status = tk.StringVar(value="Оберіть файли проєкту. Налаштування зберігатимуться автоматично.")
        self._style()
        self._build()
        self.load_settings(silent=True)

    def _style(self):
        s = ttk.Style(self)
        try: s.theme_use("vista")
        except tk.TclError: pass
        s.configure("TFrame", background="#f3f5f7")
        s.configure("TLabel", background="#f3f5f7", font=("Segoe UI", 10))
        s.configure("Header.TLabel", font=("Segoe UI", 19, "bold"), foreground="#173b52")
        s.configure("Sub.TLabel", font=("Segoe UI", 10), foreground="#52616b")
        s.configure("TButton", font=("Segoe UI", 10), padding=7)
        s.configure("Accent.TButton", font=("Segoe UI", 10, "bold"), padding=9)

    def _build(self):
        root = ttk.Frame(self, padding=22); root.pack(fill="both", expand=True)
        ttk.Label(root, text="Тренуємо розум", style="Header.TLabel").pack(anchor="w")
        ttk.Label(root, text="Підготовка проєкту вікторини · Етап 1.1", style="Sub.TLabel").pack(anchor="w", pady=(2, 18))
        files = ttk.LabelFrame(root, text="Файли та папки", padding=14); files.pack(fill="x")
        for key, label, kind in FIELDS:
            row = ttk.Frame(files); row.pack(fill="x", pady=6)
            ttk.Label(row, text=label, width=31).pack(side="left", anchor="w")
            ttk.Entry(row, textvariable=self.vars[key]).pack(side="left", fill="x", expand=True, padx=8)
            ttk.Button(row, text="Огляд…", command=lambda k=key, t=kind: self.browse(k,t)).pack(side="left")
        actions = ttk.Frame(root); actions.pack(fill="x", pady=14)
        ttk.Button(actions, text="Перевірити файли", command=self.validate).pack(side="left")
        ttk.Button(actions, text="Зберегти налаштування", style="Accent.TButton", command=self.save_settings).pack(side="left", padx=8)
        ttk.Button(actions, text="Відкрити папку результатів", command=self.open_output).pack(side="right")
        preview_box = ttk.LabelFrame(root, text="Попередній перегляд тексту вікторини", padding=12)
        preview_box.pack(fill="both", expand=True)
        top = ttk.Frame(preview_box); top.pack(fill="x", pady=(0,8))
        ttk.Button(top, text="Переглянути текст", command=self.preview_quiz).pack(side="left")
        self.quiz_info = ttk.Label(top, text="Файл ще не перевірено", style="Sub.TLabel"); self.quiz_info.pack(side="left", padx=12)
        self.preview = tk.Text(preview_box, height=10, wrap="word", font=("Consolas", 10), bg="white", relief="solid", bd=1)
        self.preview.pack(fill="both", expand=True)
        self.preview.insert("1.0", "Тут відобразиться початок текстового файлу вікторини.")
        self.preview.configure(state="disabled")
        ttk.Label(root, textvariable=self.status, style="Sub.TLabel", wraplength=870).pack(anchor="w", pady=(12,0))
        ttk.Label(root, text="Наступний етап: перевірка структури запитань і створення першого тестового відео.", style="Sub.TLabel", wraplength=870).pack(anchor="w", pady=(5,0))

    def browse(self, key, kind):
        if kind == "dir":
            value = filedialog.askdirectory(title="Оберіть папку для готових відео")
        elif kind == "image":
            value = filedialog.askopenfilename(title="Оберіть зображення", filetypes=[("Зображення", "*.png *.jpg *.jpeg *.bmp"), ("Усі файли", "*.*")])
        elif kind == "video":
            value = filedialog.askopenfilename(title="Оберіть відео таймера", filetypes=[("Відео", "*.mov *.mp4 *.avi *.mkv"), ("Усі файли", "*.*")])
        else:
            value = filedialog.askopenfilename(title="Оберіть текстову вікторину", filetypes=[("Текстові файли", "*.txt"), ("Усі файли", "*.*")])
        if value:
            self.vars[key].set(value)
            if key == "quiz_file": self.preview_quiz()

    def save_settings(self, show_message=True):
        data = {k: v.get().strip() for k,v in self.vars.items()}
        try:
            CONFIG_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            self.status.set(f"Налаштування збережено у файлі settings.json поруч із програмою.")
            if show_message:
                messagebox.showinfo("Збережено", "Налаштування успішно збережено. Після наступного запуску вони завантажаться автоматично.")
        except OSError as e:
            messagebox.showerror("Помилка", f"Не вдалося зберегти налаштування:\n{e}")

    def load_settings(self, silent=False):
        if not CONFIG_PATH.exists(): return
        try:
            data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            for key in self.vars:
                if key in data: self.vars[key].set(data[key])
            if not silent: self.status.set("Збережені налаштування завантажено.")
        except Exception as e:
            if not silent: messagebox.showerror("Помилка", f"Не вдалося прочитати settings.json:\n{e}")

    def validate(self):
        missing=[]
        for key,label,kind in FIELDS:
            val=self.vars[key].get().strip()
            if not val:
                missing.append(f"Не вибрано: {label}")
            elif kind == "dir":
                if not Path(val).is_dir(): missing.append(f"Папка не існує: {label}")
            elif not Path(val).is_file():
                missing.append(f"Файл не знайдено: {label}")
        if missing:
            messagebox.showwarning("Потрібна перевірка", "\n".join(missing))
            self.status.set("Є незаповнені або недоступні шляхи.")
            return False
        self.status.set("Усі вибрані файли та папки знайдено.")
        messagebox.showinfo("Перевірка успішна", "Усі вибрані файли та папки доступні.")
        return True

    def preview_quiz(self):
        path=self.vars["quiz_file"].get().strip()
        if not path or not Path(path).is_file():
            messagebox.showwarning("Немає файлу", "Спочатку виберіть текстову вікторину.")
            return
        try:
            raw=Path(path).read_text(encoding="utf-8-sig")
            questions=len(re.findall(r"(?m)^\s*\d+[.)]\s+", raw))
            self.preview.configure(state="normal")
            self.preview.delete("1.0","end")
            self.preview.insert("1.0",raw[:12000])
            self.preview.configure(state="disabled")
            self.quiz_info.configure(text=f"Знайдено можливих номерів запитань: {questions} · {len(raw)} символів")
            self.status.set("Текст завантажено для перегляду.")
        except UnicodeDecodeError:
            messagebox.showerror("Помилка кодування", "Збережіть текстовий файл у форматі UTF-8.")
        except OSError as e:
            messagebox.showerror("Помилка читання", str(e))

    def open_output(self):
        path=self.vars["output_dir"].get().strip()
        if not path or not Path(path).is_dir():
            messagebox.showwarning("Папку не вибрано", "Спочатку виберіть наявну папку для результатів.")
            return
        try: os.startfile(path)
        except Exception as e: messagebox.showerror("Не вдалося відкрити папку", str(e))

if __name__ == "__main__":
    QuizSetupApp().mainloop()
