# -*- coding: utf-8 -*-
"""Вікторина — етап 3: налаштування оформлення та координат."""
import json, os, re, sys, subprocess, tempfile, threading
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, colorchooser
from PIL import Image, ImageDraw, ImageFont
import imageio_ffmpeg

APP_DIR = Path(sys.executable).resolve().parent if getattr(sys, 'frozen', False) else Path(__file__).resolve().parent
CONFIG_PATH = APP_DIR / 'налаштування.jsonc'
W, H, FPS, DURATION = 1920, 1080, 30, 16
LETTERS = 'АБВГ'

DEFAULTS = {
    'quiz_file': '', 'background': '', 'banner': '', 'timer': '', 'output_dir': '',
    'colors': {
        'question': '#102957', 'answers': '#080808', 'correct_text': '#FFFFFF',
        'correct_plate': '#8500F5', 'counter_current': '#FFD34E', 'counter_total': '#FFFFFF'
    },
    'fonts': {'question': 'impact.ttf', 'answers': 'impact.ttf', 'correct': 'impact.ttf', 'counter': 'Spaceland-Ten Bold B.ttf'},
    'positions': {
        'question': {'x': 0, 'y': 240},
        'answer_A': {'x': -260, 'y': 105}, 'answer_B': {'x': 260, 'y': 105},
        'answer_V': {'x': -260, 'y': -25}, 'answer_G': {'x': 260, 'y': -25},
        'correct_plate': {'x': 0, 'y': -18}, 'correct_text': {'x': 0, 'y': 0},
        'counter_current': {'x': -120, 'y': 492}, 'counter_total': {'x': 25, 'y': 492},
        'timer': {'x': 0, 'y': 0}
    },
    'sizes': {'question': 88, 'answers': 54, 'correct': 72, 'counter': 64,
              'question_max_width': 1450, 'answer_max_width': 620,
              'correct_plate_width_min': 240, 'correct_plate_height': 136,
              'correct_plate_padding_x': 70, 'correct_plate_padding_y': 34,
              'correct_plate_radius': 34},
    'timing': {'answer_A': 3, 'answer_B': 4, 'answer_V': 5, 'answer_G': 6,
               'answers_disappear': 13, 'timer_start': 8, 'timer_end': 13,
               'correct_start': 13, 'correct_end': 16}
}


def read_jsonc(path):
    """Читає JSONC: прибирає українські коментарі, залишаючи текст у лапках недоторканим."""
    raw = Path(path).read_text(encoding='utf-8-sig')
    out=[]; in_string=False; escaped=False; i=0
    while i < len(raw):
        ch=raw[i]
        if in_string:
            out.append(ch)
            if escaped: escaped=False
            elif ch == '\\': escaped=True
            elif ch == '"': in_string=False
            i += 1; continue
        if ch == '"': in_string=True; out.append(ch); i += 1; continue
        if ch == '/' and i+1 < len(raw) and raw[i+1] == '/':
            while i < len(raw) and raw[i] not in '\r\n': i += 1
            continue
        out.append(ch); i += 1
    return json.loads(''.join(out))


def write_jsonc(path, data):
    """Записує налаштування з короткими поясненнями українською."""
    header = """// ФАЙЛ НАЛАШТУВАНЬ ПРОГРАМИ «ВІКТОРИНА»
// Шляхи до файлів можна вибирати у самій програмі.
// КООРДИНАТИ: відлік ведеться від центра кадру 1920×1080.
// X: мінус — ліворуч, плюс — праворуч. Y: мінус — вниз, плюс — вгору.
// Значення 0 означає точне розташування по центру відповідної осі.
// sizes — розміри шрифтів і підкладки у пікселях; timing — секунди.
// fonts — назви файлів шрифтів. Шрифти мають бути встановлені у Windows.
// colors — кольори у форматі HEX, наприклад #FFFFFF.

"""
    body = json.dumps(data, ensure_ascii=False, indent=2)
    notes = {
        'quiz_file': '// Шлях до текстового файлу вікторини.',
        'background': '// Фонове зображення відео.',
        'banner': '// Верхня плашка з логотипом і графікою.',
        'timer': '// Відеофайл таймера з прозорістю.',
        'output_dir': '// Тека, у яку зберігається тестове відео.',
        'colors': '// Кольори написів і підкладки правильної відповіді.',
        'fonts': '// Назви файлів шрифтів для різних елементів.',
        'positions': '// Розташування елементів відносно центра кадру; X+ праворуч, Y+ вгору.',
        'sizes': '// Розміри шрифтів, ширина тексту та параметри підкладки.',
        'timing': '// Час появи та зникнення елементів у секундах.'
    }
    result = []
    for line in body.splitlines():
        stripped = line.strip()
        if stripped.startswith('"') and '":' in stripped:
            key = stripped.split('"', 2)[1]
            if key in notes:
                result.append('  ' + notes[key])
        result.append(line)
    Path(path).write_text(header + '\n'.join(result) + '\n', encoding='utf-8')


def merge_dict(base, incoming):
    for k,v in incoming.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict): merge_dict(base[k],v)
        else: base[k]=v
    return base


def ffmpeg_path(): return imageio_ffmpeg.get_ffmpeg_exe()


def parse_questions(path):
    text = Path(path).read_text(encoding='utf-8-sig')
    starts = list(re.finditer(r'(?m)^\s*(\d+)[.)]\s*(.+?)\s*$', text))
    questions=[]
    for i,m in enumerate(starts):
        block=text[m.end():starts[i+1].start() if i+1<len(starts) else len(text)]
        opts={om.group(1):om.group(2).strip() for om in re.finditer(r'(?m)^\s*([АБВГ])\s*[).]\s*(.+?)\s*$',block)}
        cm=re.search(r'(?im)^\s*(?:правильна\s+відповідь|правильний\s+варіант|відповідь)\s*[:\-]?\s*([АБВГ])\b',block)
        correct=cm.group(1) if cm else None
        if not correct:
            tail=[ln.strip() for ln in block.splitlines() if ln.strip()]
            if tail:
                am=re.fullmatch(r'([АБВГ])\s*[).]?\s*',tail[-1],re.I)
                if am: correct=am.group(1).upper()
                else:
                    for letter,value in opts.items():
                        if tail[-1].casefold() in (f'{letter}) {value}'.casefold(),f'{letter}. {value}'.casefold()): correct=letter; break
        if len(opts)==4 and correct: questions.append({'number':int(m.group(1)),'question':m.group(2).strip(),'options':opts,'correct':correct})
    if not questions: raise ValueError('Не вдалося розпізнати запитання. Перевірте номер, чотири варіанти А)–Г) та правильну відповідь.')
    return questions


def find_font(filename):
    if not filename: return None
    candidates=[]
    if os.name=='nt':
        candidates += [Path(os.environ.get('LOCALAPPDATA',''))/'Microsoft/Windows/Fonts'/filename,
                       Path(os.environ.get('WINDIR',r'C:\Windows'))/'Fonts'/filename]
    candidates += [Path('/usr/share/fonts/truetype/msttcorefonts')/filename,
                   Path('/usr/share/fonts/truetype/dejavu')/filename]
    for p in candidates:
        if p.is_file(): return str(p)
    # Пошук без урахування регістру та за частиною назви у теках Windows.
    target=Path(filename).stem.casefold()
    for folder in candidates[:2]:
        if folder.parent.is_dir():
            for p in folder.parent.iterdir():
                if p.name.casefold()==filename.casefold() or target in p.stem.casefold() or p.stem.casefold() in target: return str(p)
    return None


def get_font(size, filename):
    p=find_font(filename)
    if p:
        try: return ImageFont.truetype(p,int(size))
        except Exception: pass
    fallback=find_font('arial.ttf') or find_font('DejaVuSans.ttf')
    return ImageFont.truetype(fallback,int(size)) if fallback else ImageFont.load_default()


def center_xy(offset):
    """Перетворює зміщення від центра: X праворуч +, Y вгору +."""
    return W//2 + int(offset.get('x',0)), H//2 - int(offset.get('y',0))


def fit_font(draw,text,max_width,start,min_size=28,filename='impact.ttf'):
    for size in range(int(start),int(min_size)-1,-2):
        f=get_font(size,filename)
        if draw.textbbox((0,0),text,font=f)[2] <= max_width: return f
    return get_font(min_size,filename)


def wrap_text(draw,text,font,max_width):
    words=text.split(); lines=[]; line=''
    for word in words:
        test=(line+' '+word).strip()
        if draw.textbbox((0,0),test,font=font)[2] <= max_width or not line: line=test
        else: lines.append(line); line=word
    if line: lines.append(line)
    return lines


def text_overlay(path,text,center,max_width,size,color,filename,max_lines=2):
    im=Image.new('RGBA',(W,H),(0,0,0,0)); d=ImageDraw.Draw(im)
    font=fit_font(d,text,max_width,size,filename=filename); lines=wrap_text(d,text,font,max_width)
    if len(lines)>max_lines:
        for s in range(int(size)-2,23,-2):
            font=get_font(s,filename); lines=wrap_text(d,text,font,max_width)
            if len(lines)<=max_lines: break
    boxes=[d.textbbox((0,0),line,font=font) for line in lines]
    heights=[b[3]-b[1] for b in boxes]; total=sum(heights)+(len(lines)-1)*8
    y=int(center[1]-total/2)
    for line,bb,hh in zip(lines,boxes,heights):
        ww=bb[2]-bb[0]
        d.text((int(center[0]-ww/2),y-bb[1]),line,font=font,fill=color)
        y += hh+8
    im.save(path)


def render_one(question,total,cfg,progress):
    paths={k:cfg.get(k,'') for k in ('background','banner','timer','output_dir')}
    for key in ('background','banner','timer'):
        if not paths[key] or not Path(paths[key]).is_file(): raise FileNotFoundError(f'Не знайдено файл: {paths[key] or key}')
    outdir=Path(paths['output_dir'] or APP_DIR); outdir.mkdir(parents=True,exist_ok=True)
    colors=cfg['colors']; pos=cfg['positions']; sizes=cfg['sizes']; timing=cfg['timing']; fonts=cfg['fonts']
    with tempfile.TemporaryDirectory(prefix='quiz_render_') as td0:
        td=Path(td0)
        qpng=td/'question.png'; text_overlay(qpng,question['question'],center_xy(pos['question']),sizes['question_max_width'],sizes['question'],colors['question'],fonts['question'],2)
        answer_pngs=[]
        for letter,key in zip(LETTERS,('answer_A','answer_B','answer_V','answer_G')):
            p=td/f'answer_{key}.png'
            text_overlay(p,question['options'][letter],center_xy(pos[key]),sizes['answer_max_width'],sizes['answers'],colors['answers'],fonts['answers'],1)
            answer_pngs.append(p)
        correct_png=td/'correct.png'; cp=Image.new('RGBA',(W,H),(0,0,0,0)); d=ImageDraw.Draw(cp)
        correct_text=question['options'][question['correct']]
        cf=fit_font(d,correct_text,900,sizes['correct'],min_size=34,filename=fonts['correct'])
        bb=d.textbbox((0,0),correct_text,font=cf); tw,th=bb[2]-bb[0],bb[3]-bb[1]
        plate_center=center_xy(pos['correct_plate']); rw=max(sizes['correct_plate_width_min'],tw+sizes['correct_plate_padding_x']); rh=sizes['correct_plate_height']
        x,y=plate_center[0]-rw//2,plate_center[1]-rh//2
        d.rounded_rectangle((x,y,x+rw,y+rh),radius=sizes['correct_plate_radius'],fill=colors['correct_plate'])
        text_center=(plate_center[0]+int(pos['correct_text'].get('x',0)),plate_center[1]-int(pos['correct_text'].get('y',0)))
        d.text((text_center[0]-tw//2,text_center[1]-th//2-bb[1]),correct_text,font=cf,fill=colors['correct_text'])
        cp.save(correct_png)
        base=Image.open(paths['background']).convert('RGBA').resize((W,H))
        banner_im=Image.open(paths['banner']).convert('RGBA').resize((W,H)); base.alpha_composite(banner_im)
        counter=Image.new('RGBA',(W,H),(0,0,0,0)); cd=ImageDraw.Draw(counter)
        for key,value,color in (('counter_current',f"{question['number']:02d}",colors['counter_current']),('counter_total',f'{total:02d}',colors['counter_total'])):
            f=get_font(sizes['counter'],fonts['counter']); cx,cy=center_xy(pos[key]); cd.text((cx,cy),value,font=f,fill=color,anchor='mm')
        base.alpha_composite(counter); base.alpha_composite(Image.open(qpng).convert('RGBA')); base.convert('RGB').save(td/'base.jpg',quality=96)
        args=[ffmpeg_path(),'-y','-loop','1','-framerate',str(FPS),'-t',str(DURATION),'-i',str(td/'base.jpg'),'-stream_loop','-1','-i',paths['timer']]
        for p in answer_pngs: args += ['-loop','1','-framerate',str(FPS),'-t',str(DURATION),'-i',str(p)]
        args += ['-loop','1','-framerate',str(FPS),'-t',str(DURATION),'-i',str(correct_png)]
        # Таймер зсувається на 8-му секунді; варіанти відповідей зникають на 13-й.
        fc='[0:v]format=rgba[base]'; prev='base'
        for j,key in enumerate(('answer_A','answer_B','answer_V','answer_G')):
            nxt=f'a{j}'; start=timing[key]
            fc += f";[{prev}][{2+j}:v]overlay=0:0:enable='between(t,{start},{timing['answers_disappear']})'[{nxt}]"; prev=nxt
        tx,ty=pos['timer']['x'],-pos['timer']['y']
        fc += f";[1:v]setpts=PTS-STARTPTS+{timing['timer_start']}/TB[timer_shifted];[{prev}][timer_shifted]overlay=x={tx}:y={ty}:eof_action=pass:shortest=0:enable='between(t,{timing['timer_start']},{timing['timer_end']})'[withtimer]"
        fc += f";[withtimer][6:v]overlay=0:0:enable='between(t,{timing['correct_start']},{timing['correct_end']})',format=yuv420p[v]"
        out=outdir/'Тестове_запитання.mp4'
        args += ['-filter_complex',fc,'-map','[v]','-an','-t',str(DURATION),'-r',str(FPS),'-c:v','libx264','-preset','ultrafast','-crf','20','-movflags','+faststart',str(out)]
        progress('Створюю відео. Це може тривати кілька хвилин…')
        proc=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace')
        if proc.returncode: raise RuntimeError('FFmpeg не зміг створити відео. Останні повідомлення:\n'+proc.stdout[-3500:])
    return out


class App(tk.Tk):
    def __init__(self):
        super().__init__(); self.title('Вікторина — етап 3'); self.geometry('1000x790'); self.minsize(850,680); self.configure(bg='#f3f5f7')
        self.cfg=merge_dict(json.loads(json.dumps(DEFAULTS)),{})
        self.vars={k:tk.StringVar() for k in ('quiz_file','background','banner','timer','output_dir')}
        self.color_vars={k:tk.StringVar(value=v) for k,v in DEFAULTS['colors'].items()}
        self.status=tk.StringVar(value='Оберіть файли, перевірте запитання та налаштуйте кольори.')
        self.load(); self._ui()
    def _ui(self):
        st=ttk.Style(self)
        try: st.theme_use('vista')
        except Exception: pass
        st.configure('Title.TLabel',font=('Segoe UI',20,'bold'),foreground='#173b52')
        root=ttk.Frame(self,padding=18); root.pack(fill='both',expand=True)
        ttk.Label(root,text='Вікторина',style='Title.TLabel').pack(anchor='w')
        ttk.Label(root,text='Етап 3 — оформлення та налаштування розташування',foreground='#52616b').pack(anchor='w',pady=(2,12))
        tabs=ttk.Notebook(root); tabs.pack(fill='both',expand=True)
        main=ttk.Frame(tabs,padding=12); appearance=ttk.Frame(tabs,padding=18)
        tabs.add(main,text='Основне'); tabs.add(appearance,text='Оформлення')
        box=ttk.LabelFrame(main,text='Вхідні файли',padding=12); box.pack(fill='x')
        rows=[('quiz_file','Текстовий файл вікторини','txt'),('background','Фон відео','image'),('banner','Плашка з логотипом','image'),('timer','Відео таймера 5 секунд','video'),('output_dir','Папка для готового відео','dir')]
        for key,label,kind in rows:
            r=ttk.Frame(box); r.pack(fill='x',pady=4); ttk.Label(r,text=label,width=27).pack(side='left')
            ttk.Entry(r,textvariable=self.vars[key]).pack(side='left',fill='x',expand=True,padx=7)
            ttk.Button(r,text='Огляд…',command=lambda k=key,t=kind:self.browse(k,t)).pack(side='left')
        qbox=ttk.LabelFrame(main,text='Перше запитання з текстового файлу',padding=12); qbox.pack(fill='both',expand=True,pady=12)
        self.info=ttk.Label(qbox,text='Виберіть TXT-файл і натисніть «Завантажити запитання».',foreground='#52616b'); self.info.pack(anchor='w')
        self.preview=tk.Text(qbox,height=12,wrap='word',font=('Segoe UI',11)); self.preview.pack(fill='both',expand=True,pady=8); self.preview.insert('1.0','Тут буде показано перше розпізнане запитання та варіанти відповідей.'); self.preview.configure(state='disabled')
        bar=ttk.Frame(main); bar.pack(fill='x')
        ttk.Button(bar,text='Завантажити запитання',command=self.load_question).pack(side='left')
        ttk.Button(bar,text='Зберегти налаштування',command=self.save).pack(side='left',padx=8)
        self.go=ttk.Button(bar,text='Створити тестове відео',command=self.generate); self.go.pack(side='right')
        ttk.Label(appearance,text='Кольори, які можна часто змінювати для кожної вікторини:',font=('Segoe UI',11,'bold')).pack(anchor='w',pady=(0,12))
        labels={'question':'Текст запитання','answers':'Текст варіантів відповідей','correct_text':'Текст правильної відповіді','correct_plate':'Підкладка правильної відповіді','counter_current':'Номер поточного запитання','counter_total':'Загальна кількість запитань'}
        for key,label in labels.items():
            r=ttk.Frame(appearance); r.pack(fill='x',pady=7)
            ttk.Label(r,text=label,width=34).pack(side='left')
            swatch=tk.Label(r,textvariable=self.color_vars[key],width=12,relief='solid',bd=1,bg=self.color_vars[key].get())
            swatch.pack(side='left',padx=8)
            ttk.Button(r,text='Вибрати колір…',command=lambda k=key,s=swatch:self.pick_color(k,s)).pack(side='left')
        ttk.Label(appearance,text='Інші параметри (шрифти, розміри, координати, таймінги) змінюються у файлі «налаштування.jsonc».',wraplength=850,foreground='#52616b').pack(anchor='w',pady=(18,0))
        ttk.Label(root,textvariable=self.status,wraplength=920,foreground='#52616b').pack(anchor='w',pady=(10,0))
        ttk.Label(root,text='Результат: MP4, 1920×1080, 30 кадрів/с, тривалість 16 секунд. На цьому етапі звук і переходи ще не додаються.',wraplength=920,foreground='#52616b').pack(anchor='w',pady=(4,0))
    def pick_color(self,key,swatch):
        chosen=colorchooser.askcolor(self.color_vars[key].get(),title='Виберіть колір')
        if chosen and chosen[1]: self.color_vars[key].set(chosen[1].upper()); swatch.configure(bg=chosen[1]); self.save(False)
    def read_latest_config(self):
        """Щоразу перечитує файл, щоб використати останні ручні зміни користувача."""
        c = merge_dict(json.loads(json.dumps(DEFAULTS)), {})
        if CONFIG_PATH.exists():
            disk_config = read_jsonc(CONFIG_PATH)
            if not isinstance(disk_config, dict):
                raise ValueError('Кореневий елемент файлу налаштувань має бути об’єктом.')
            c = merge_dict(c, disk_config)
        return c

    def current_config(self):
        # Технічні параметри беремо безпосередньо з актуального JSONC-файлу.
        c = self.read_latest_config()
        # Шляхи та кольори керуються у графічному вікні програми.
        for k, v in self.vars.items():
            c[k] = v.get().strip()
        for k, v in self.color_vars.items():
            c['colors'][k] = v.get().strip()
        return c
    def browse(self,key,kind):
        if kind=='dir': v=filedialog.askdirectory()
        elif kind=='image': v=filedialog.askopenfilename(filetypes=[('Зображення','*.png *.jpg *.jpeg *.bmp')])
        elif kind=='video': v=filedialog.askopenfilename(filetypes=[('Відео','*.mov *.mp4 *.mkv *.avi')])
        else: v=filedialog.askopenfilename(filetypes=[('Текстові файли','*.txt')])
        if v: self.vars[key].set(v); self.save(False)
    def load(self):
        try:
            if CONFIG_PATH.exists():
                loaded=read_jsonc(CONFIG_PATH); self.cfg=merge_dict(self.cfg,loaded)
            else:
                old=APP_DIR/'settings.json'
                if old.exists():
                    loaded=json.loads(old.read_text(encoding='utf-8')); self.cfg=merge_dict(self.cfg,loaded)
            for k,v in self.vars.items(): v.set(self.cfg.get(k,''))
            for k,v in self.color_vars.items(): v.set(self.cfg['colors'].get(k,v.get()))
            # Якщо робочого файлу ще немає, одразу створюємо його зі стандартними параметрами та поясненнями.
            if not CONFIG_PATH.exists(): write_jsonc(CONFIG_PATH,self.current_config())
        except Exception as e:
            messagebox.showwarning('Налаштування',f'Не вдалося прочитати файл налаштувань. Будуть використані стандартні значення.\n{e}')
    def save(self,show=True):
        try:
            # Перед збереженням повторно читаємо JSONC з диска.
            # Це не дає перезаписати ручні зміни координат, шрифтів, розмірів і таймінгів.
            c = self.read_latest_config()

            # Зберігаємо лише ті параметри, якими керує графічне вікно:
            # шляхи до файлів, тека результату та кольори.
            for k, v in self.vars.items():
                c[k] = v.get().strip()
            for k, v in self.color_vars.items():
                c['colors'][k] = v.get().strip()

            write_jsonc(CONFIG_PATH, c)
            self.cfg = c
            self.status.set('Параметри вікна програми збережено. Інші налаштування не змінено.')
            if show:
                messagebox.showinfo(
                    'Збережено',
                    'Параметри вікна програми збережено. '
                    'Ручні зміни координат, шрифтів, розмірів і таймінгів у JSONC збережено.'
                )
        except Exception as e:
            messagebox.showerror('Помилка збереження', str(e))
    def load_question(self):
        try:
            self.questions=parse_questions(self.vars['quiz_file'].get()); q=self.questions[0]
            lines=[f"Запитання №{q['number']}: {q['question']}",'']+[f'{k}) {q["options"][k]}' for k in LETTERS]+['',f"Правильна відповідь: {q['correct']}) {q['options'][q['correct']]}"]
            self.preview.configure(state='normal'); self.preview.delete('1.0','end'); self.preview.insert('1.0','\n'.join(lines)); self.preview.configure(state='disabled')
            self.info.configure(text=f'Розпізнано {len(self.questions)} запитань. Для тесту буде використано перше.')
            self.status.set('Перше запитання успішно розпізнано.')
        except Exception as e: messagebox.showerror('Не вдалося прочитати вікторину',str(e))
    def generate(self):
        try:
            if not hasattr(self,'questions'): self.load_question()
            if not hasattr(self,'questions'): return
            for k in ('background','banner','timer','output_dir'):
                if not self.vars[k].get().strip(): raise ValueError('Не вибрано всі необхідні файли та папку.')
            self.go.configure(state='disabled')
            def worker():
                try:
                    out=render_one(self.questions[0],len(self.questions),self.current_config(),lambda s:self.after(0,self.status.set,s))
                    self.after(0,lambda:(self.go.configure(state='normal'),self.status.set(f'Готово: {out}'),messagebox.showinfo('Відео створено',f'Тестове відео збережено:\n{out}')))
                except Exception as e:
                    self.after(0,lambda:(self.go.configure(state='normal'),self.status.set('Під час створення відео сталася помилка.'),messagebox.showerror('Помилка створення відео',str(e))))
            threading.Thread(target=worker,daemon=True).start()
        except Exception as e: messagebox.showerror('Не готово до створення',str(e))

if __name__=='__main__': App().mainloop()
