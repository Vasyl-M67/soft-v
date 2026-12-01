# -*- coding: utf-8 -*-
"""Вікторина — етап 2: створення тестового відео одного запитання."""
import json, os, re, sys, subprocess, tempfile, threading
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import Image, ImageDraw, ImageFont
import imageio_ffmpeg

APP_DIR = Path(sys.executable).resolve().parent if getattr(sys, 'frozen', False) else Path(__file__).resolve().parent
CONFIG_PATH = APP_DIR / 'settings.json'
W, H, FPS, DURATION = 1920, 1080, 30, 16


def ffmpeg_path():
    return imageio_ffmpeg.get_ffmpeg_exe()


def parse_questions(path):
    text = Path(path).read_text(encoding='utf-8-sig')
    # Flexible parser: numbered question, four А)/Б)/В)/Г) options, then correct letter.
    starts = list(re.finditer(r'(?m)^\s*(\d+)[.)]\s*(.+?)\s*$', text))
    questions = []
    for i, m in enumerate(starts):
        block = text[m.end(): starts[i+1].start() if i+1 < len(starts) else len(text)]
        q = m.group(2).strip()
        opts = {}
        for om in re.finditer(r'(?m)^\s*([АБВГ])\s*[).]\s*(.+?)\s*$', block):
            opts[om.group(1)] = om.group(2).strip()
        cm = re.search(r'(?im)^\s*(?:правильна\s+відповідь|правильний\s+варіант|відповідь)\s*[:\-]?\s*([АБВГ])\b', block)
        correct = cm.group(1) if cm else None
        if not correct:
            # Some quiz files put the answer key as a final standalone line, e.g. "Г)".
            tail = [ln.strip() for ln in block.splitlines() if ln.strip()]
            if tail:
                am = re.fullmatch(r'([АБВГ])\s*[).]?\s*', tail[-1], re.I)
                if am: correct = am.group(1).upper()
                else:
                    # Or repeat the correct option text after the options; match exact option text.
                    for letter, value in opts.items():
                        if tail[-1].casefold() in (f'{letter}) {value}'.casefold(), f'{letter}. {value}'.casefold()):
                            correct = letter
                            break
        if len(opts) == 4 and correct:
            questions.append({'number': int(m.group(1)), 'question': q, 'options': opts, 'correct': correct})
    if not questions:
        raise ValueError('Не вдалося розпізнати запитання. Потрібен номер, текст, чотири варіанти А)-Г) та рядок із правильною літерою.')
    return questions


def font_path():
    candidates = []
    if os.name == 'nt':
        candidates += [r'C:\Windows\Fonts\impact.ttf', r'C:\Windows\Fonts\Impact.ttf', r'C:\Windows\Fonts\arialbd.ttf']
    candidates += ['/usr/share/fonts/truetype/msttcorefonts/Impact.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf']
    for p in candidates:
        if Path(p).exists(): return p
    return None


def get_font(size):
    p = font_path()
    return ImageFont.truetype(p, size) if p else ImageFont.load_default()


def fit_font(draw, text, max_width, start, min_size=28):
    for size in range(start, min_size-1, -2):
        f = get_font(size)
        if draw.textbbox((0,0), text, font=f)[2] <= max_width:
            return f
    return get_font(min_size)


def wrap_text(draw, text, font, max_width):
    words = text.split()
    lines, line = [], ''
    for word in words:
        test = (line + ' ' + word).strip()
        if draw.textbbox((0,0), test, font=font)[2] <= max_width or not line:
            line = test
        else:
            lines.append(line); line = word
    if line: lines.append(line)
    return lines


def text_overlay(path, text, xy_center, max_width, size, color, max_lines=2):
    im = Image.new('RGBA', (W,H), (0,0,0,0)); d = ImageDraw.Draw(im)
    font = fit_font(d, text, max_width, size)
    lines = wrap_text(d, text, font, max_width)
    if len(lines) > max_lines:
        # shrink until it fits into the allowed number of lines
        for s in range(size-2, 24, -2):
            font = get_font(s); lines = wrap_text(d,text,font,max_width)
            if len(lines) <= max_lines: break
    heights = [d.textbbox((0,0), line, font=font)[3] for line in lines]
    total_h = sum(heights) + (len(lines)-1)*8
    y = int(xy_center[1] - total_h/2)
    for line, hh in zip(lines, heights):
        bb = d.textbbox((0,0), line, font=font); ww = bb[2]-bb[0]
        d.text((int(xy_center[0]-ww/2), y), line, font=font, fill=color, stroke_width=0)
        y += hh + 8
    im.save(path)


def render_one(question, total, bg, banner, timer, outdir, progress):
    for p in (bg, banner, timer):
        if not Path(p).is_file(): raise FileNotFoundError(f'Не знайдено файл: {p}')
    outdir = Path(outdir); outdir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='quiz_render_') as td:
        td = Path(td)
        # Build text layers as transparent 1920x1080 PNGs.
        qpng = td/'question.png'; text_overlay(qpng, question['question'], (960, 300), 1450, 88, '#102957', 2)
        answer_pngs=[]
        positions=[(700,435),(1220,435),(700,565),(1220,565)]
        for idx, letter in enumerate('АБВГ'):
            p=td/f'answer{idx}.png'
            text_overlay(p, question['options'][letter], positions[idx], 620, 54, '#080808', 1)
            answer_pngs.append(p)
        correct_png=td/'correct.png'
        # Purple rounded answer label, matching the sample reference.
        ci='АБВГ'.index(question['correct'])
        correct_text=question['options'][question['correct']]
        cp=Image.new('RGBA',(W,H),(0,0,0,0)); d=ImageDraw.Draw(cp)
        cf=fit_font(d,correct_text,500,72,34); bb=d.textbbox((0,0),correct_text,font=cf)
        tw,th=bb[2]-bb[0],bb[3]-bb[1]
        rw,rh=max(240,tw+70),136; x,y=(W-rw)//2, 490
        d.rounded_rectangle((x,y,x+rw,y+rh),radius=34,fill='#8500f5')
        d.text((W//2-tw//2,y+(rh-th)//2-5),correct_text,font=cf,fill='white')
        cp.save(correct_png)
        # Pre-compose the static background, banner, counter and question in PIL.
        # This reduces FFmpeg's live overlay workload and speeds up rendering on modest PCs.
        base=Image.open(bg).convert('RGBA').resize((W,H))
        banner_im=Image.open(banner).convert('RGBA').resize((W,H))
        base.alpha_composite(banner_im)
        counter=Image.new('RGBA',(W,H),(0,0,0,0)); cd=ImageDraw.Draw(counter)
        fnum=get_font(64)
        cd.text((840,48),f"{question['number']:02d}",font=fnum,fill='#ffd34e',anchor='mt')
        cd.text((985,48),f"{total:02d}",font=fnum,fill='white',anchor='mt')
        base.alpha_composite(counter)
        base.alpha_composite(Image.open(qpng).convert('RGBA'))
        base.convert('RGB').save(td/'base.jpg',quality=96)
        # Compose: answers enter at 3,4,5,6 sec; timer 8-13; correct answer 13-16.
        args=[ffmpeg_path(),'-y','-loop','1','-framerate',str(FPS),'-t',str(DURATION),'-i',str(td/'base.jpg'),'-i',str(timer)]
        for p in answer_pngs:
            args += ['-loop','1','-framerate',str(FPS),'-t',str(DURATION),'-i',str(p)]
        args += ['-loop','1','-framerate',str(FPS),'-t',str(DURATION),'-i',str(correct_png)]
        # Input indexes: 0 precomposed base, 1 timer, 2-5 answers, 6 correct.
        fc='[0:v]format=rgba[base]'
        prev='base'
        for j, start in enumerate((3,4,5,6)):
            nxt=f'a{j}'
            fc += f';[{prev}][{2+j}:v]overlay=0:0:enable=\'between(t,{start},16)\'[{nxt}]'
            prev=nxt
        fc += f';[{prev}][1:v]overlay=0:0:enable=\'between(t,8,13)\'[withtimer]'
        fc += ';[withtimer][6:v]overlay=0:0:enable=\'between(t,13,16)\',format=yuv420p[v]'
        args += ['-filter_complex',fc,'-map','[v]','-an','-t',str(DURATION),'-r',str(FPS),'-c:v','libx264','-preset','ultrafast','-crf','20','-movflags','+faststart',str(outdir/'Тестове_запитання.mp4')]
        progress('Створюю відео. Це може тривати кілька хвилин…')
        proc=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace')
        if proc.returncode:
            raise RuntimeError('FFmpeg не зміг створити відео. Останні повідомлення:\n'+proc.stdout[-3500:])
    return outdir/'Тестове_запитання.mp4'


class App(tk.Tk):
    def __init__(self):
        super().__init__(); self.title('Вікторина — створення тестового відео'); self.geometry('1000x790'); self.minsize(850,680)
        self.configure(bg='#f3f5f7')
        self.vars={k:tk.StringVar() for k in ['quiz_file','background','banner','timer','output_dir']}
        self.status=tk.StringVar(value='Оберіть файли та створіть відео першого запитання.')
        self._ui(); self.load()
    def _ui(self):
        st=ttk.Style(self)
        try: st.theme_use('vista')
        except: pass
        st.configure('TLabel',font=('Segoe UI',10)); st.configure('Title.TLabel',font=('Segoe UI',20,'bold'),foreground='#173b52')
        root=ttk.Frame(self,padding=18); root.pack(fill='both',expand=True)
        ttk.Label(root,text='Вікторина',style='Title.TLabel').pack(anchor='w')
        ttk.Label(root,text='Етап 2 — створення тестового відео одного запитання',foreground='#52616b').pack(anchor='w',pady=(2,14))
        box=ttk.LabelFrame(root,text='Вхідні файли',padding=12);box.pack(fill='x')
        rows=[('quiz_file','Текстовий файл вікторини','txt'),('background','Фон відео','image'),('banner','Плашка з логотипом','image'),('timer','Відео таймера 5 секунд','video'),('output_dir','Папка для готового відео','dir')]
        for key,label,kind in rows:
            r=ttk.Frame(box);r.pack(fill='x',pady=4);ttk.Label(r,text=label,width=27).pack(side='left')
            ttk.Entry(r,textvariable=self.vars[key]).pack(side='left',fill='x',expand=True,padx=7)
            ttk.Button(r,text='Огляд…',command=lambda k=key,t=kind:self.browse(k,t)).pack(side='left')
        qbox=ttk.LabelFrame(root,text='Перше запитання з текстового файлу',padding=12);qbox.pack(fill='both',expand=True,pady=12)
        self.info=ttk.Label(qbox,text='Виберіть TXT-файл і натисніть «Завантажити запитання».',foreground='#52616b');self.info.pack(anchor='w')
        self.preview=tk.Text(qbox,height=13,wrap='word',font=('Segoe UI',11));self.preview.pack(fill='both',expand=True,pady=8);self.preview.insert('1.0','Тут буде показано перше розпізнане запитання та варіанти відповідей.');self.preview.configure(state='disabled')
        bar=ttk.Frame(root);bar.pack(fill='x')
        ttk.Button(bar,text='Завантажити запитання',command=self.load_question).pack(side='left')
        ttk.Button(bar,text='Зберегти налаштування',command=self.save).pack(side='left',padx=8)
        self.go=ttk.Button(bar,text='Створити тестове відео',command=self.generate);self.go.pack(side='right')
        ttk.Label(root,textvariable=self.status,wraplength=920,foreground='#52616b').pack(anchor='w',pady=(12,0))
        ttk.Label(root,text='Результат: MP4, 1920×1080, 30 кадрів/с, тривалість 16 секунд. На цьому етапі звук і переходи ще не додаються.',wraplength=920,foreground='#52616b').pack(anchor='w',pady=(5,0))
    def browse(self,key,kind):
        if kind=='dir': v=filedialog.askdirectory()
        elif kind=='image': v=filedialog.askopenfilename(filetypes=[('Зображення','*.png *.jpg *.jpeg *.bmp')])
        elif kind=='video': v=filedialog.askopenfilename(filetypes=[('Відео','*.mov *.mp4 *.mkv *.avi')])
        else: v=filedialog.askopenfilename(filetypes=[('Текстові файли','*.txt')])
        if v:self.vars[key].set(v);self.save(False)
    def load(self):
        try:
            if CONFIG_PATH.exists():
                d=json.loads(CONFIG_PATH.read_text(encoding='utf-8'))
                for k,v in self.vars.items():
                    if d.get(k):v.set(d[k])
        except Exception: pass
    def save(self,show=True):
        try:
            CONFIG_PATH.write_text(json.dumps({k:v.get().strip() for k,v in self.vars.items()},ensure_ascii=False,indent=2),encoding='utf-8')
            self.status.set('Налаштування збережено.')
            if show:messagebox.showinfo('Збережено','Налаштування збережено поруч із програмою.')
        except Exception as e:messagebox.showerror('Помилка',str(e))
    def load_question(self):
        try:
            qs=parse_questions(self.vars['quiz_file'].get());self.questions=qs
            q=qs[0]; lines=[f"Запитання №{q['number']}: {q['question']}",'']
            lines += [f'{k}) {q["options"][k]}' for k in 'АБВГ']
            lines += ['',f"Правильна відповідь: {q['correct']}) {q['options'][q['correct']]}"]
            self.preview.configure(state='normal');self.preview.delete('1.0','end');self.preview.insert('1.0','\n'.join(lines));self.preview.configure(state='disabled')
            self.info.configure(text=f'Розпізнано {len(qs)} запитань. Для тесту буде використано перше.')
            self.status.set('Перше запитання успішно розпізнано.')
        except Exception as e:messagebox.showerror('Не вдалося прочитати вікторину',str(e))
    def generate(self):
        try:
            if not hasattr(self,'questions'):self.load_question()
            if not hasattr(self,'questions'):return
            for k in ('background','banner','timer','output_dir'):
                if not self.vars[k].get().strip():raise ValueError('Не вибрано всі необхідні файли та папку.')
            self.go.configure(state='disabled'); self.status.set('Підготовка…')
            def worker():
                try:
                    out=render_one(self.questions[0],len(self.questions),self.vars['background'].get(),self.vars['banner'].get(),self.vars['timer'].get(),self.vars['output_dir'].get(),lambda s:self.after(0,self.status.set,s))
                    self.after(0,lambda: (self.go.configure(state='normal'),self.status.set(f'Готово: {out}'),messagebox.showinfo('Відео створено',f'Тестове відео збережено:\n{out}')))
                except Exception as e:
                    self.after(0,lambda: (self.go.configure(state='normal'),self.status.set('Під час створення відео сталася помилка.'),messagebox.showerror('Помилка створення відео',str(e))))
            threading.Thread(target=worker,daemon=True).start()
        except Exception as e:messagebox.showerror('Не готово до створення',str(e))

if __name__=='__main__': App().mainloop()
