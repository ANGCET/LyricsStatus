"""Lightweight animated widgets for the Windows desktop player."""
import math
import time
import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageDraw, ImageFilter, ImageTk

BG = "#101018"
PANEL = "#1b1b29"
FIELD = "#282839"
WHITE = "#faf9ff"
MUTED = "#b1aec7"
LILAC = "#c2acff"
ACCENT = "#9165fa"
MINT = "#80f6db"
GLYPHS = "Segoe MDL2 Assets"


def blend(a, b, fraction):
    return "#" + "".join(
        f"{round(int(a[i:i+2], 16)*(1-fraction) + int(b[i:i+2], 16)*fraction):02x}"
        for i in (1, 3, 5)
    )


def rounded(image, radius):
    mask = Image.new("L", tuple(n*3 for n in image.size))
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, mask.width-1, mask.height-1), radius*3, fill=255)
    im = image.convert("RGBA")
    im.putalpha(mask.resize(im.size, Image.Resampling.LANCZOS))
    return im


def background(width, height, radius, color):
    tile = rounded(Image.new("RGB", (width, height), color), radius)
    return ImageTk.PhotoImage(tile)


class Tween:
    """Keep at most one scheduled frame, even when a transition is interrupted."""
    def __init__(self, owner):
        self.owner = owner
        self.pending = None

    def cancel(self):
        if self.pending is not None:
            self.owner.after_cancel(self.pending)
            self.pending = None

    def start(self, duration, render):
        self.cancel()
        begin = time.perf_counter()

        def tick():
            self.pending = None
            p = min(1, (time.perf_counter() - begin) / duration)
            if not self.owner.winfo_viewable():
                p = 1
            render(1 - (1-p)**3)
            if p < 1:
                self.pending = self.owner.after(15, tick)

        tick()


class SlideTabs(tk.Frame):
    icons = ("\ue8d6", "\ue713", "\ue71b", "\ue9d5")

    def __init__(self, parent, names):
        super().__init__(parent, bg=BG)
        self.names = list(names)
        self.nav = tk.Canvas(self, height=50, bg=BG, highlightthickness=0,
                             takefocus=True, cursor="hand2")
        self.nav.pack(fill="x")
        self.stage = tk.Frame(self, bg=BG)
        self.stage.pack(fill="both", expand=True, pady=(16, 0))
        self.pages = [tk.Frame(self.stage, bg=BG) for _ in names]
        self.active = 0
        self.marker = 0
        self.hover = None
        self.nav_width = 0
        self.motion = Tween(self)
        self.pages[0].place(relwidth=1, relheight=1)
        self.nav.bind("<Configure>", self.paint)
        self.nav.bind("<Button-1>", lambda e: self.select(self.hit(e.x)))
        self.nav.bind("<Motion>", lambda e: self.highlight(self.hit(e.x)))
        self.nav.bind("<Leave>", lambda e: self.highlight(None))
        for key, direction in [("<Right>", 1), ("<Left>", -1)]:
            self.nav.bind(key, lambda e, d=direction: self.step(d))
        for key, direction in [("<Control-Tab>", 1), ("<Control-Shift-Tab>", -1)]:
            self.winfo_toplevel().bind(key, lambda e, d=direction: self.step(d))

    def step(self, d):
        self.select((self.active+d) % len(self.pages))
        return "break"

    def hit(self, x):
        return min(len(self.names)-1, max(0, int(x*len(self.names)/self.nav.winfo_width())))

    def highlight(self, idx):
        if self.hover != idx:
            self.hover = idx
            self.paint()

    def index(self, index):
        return self.active if index == "current" else int(index)

    def tab(self, i, option=None, *, text=None):
        if text is not None:
            self.names[i] = text
            self.paint()
        return self.names[i]

    def paint(self, event=None):
        c = self.nav
        w = c.winfo_width()
        if w < 20:
            return
        c.delete("all")
        slot = (w-10)/len(self.pages)
        if self.nav_width != w:
            self.nav_width = w
            self.bar = background(w, 50, 16, PANEL)
            self.active_tab = background(round(slot), 40, 12, "#493370")
        c.create_image(0,0,anchor="nw",image=self.bar)
        c.create_image(5+self.marker*slot,5,anchor="nw",image=self.active_tab)
        for i, name in enumerate(self.names):
            x = 5+(i+.5)*slot
            ink = WHITE if i == self.active or i == self.hover else MUTED
            glyph = slot >= (146 if max(map(len,self.names)) > 12 else 126)
            if glyph:
                c.create_text(x-0.5*len(name)*7-9, 25, font=(GLYPHS,-15),
                              text=self.icons[i], fill=LILAC if i == self.active else ink)
            c.create_text(x+(11 if glyph else 0), 25, text=name,
                          font=("Segoe UI Semibold", -14 if slot >= 123 else -12), fill=ink)

    def select(self, index):
        target = self.index(index)
        if self.active == target:
            return
        old, start = self.active, self.marker
        self.active = target
        direction = 1 if target > old else -1
        # Reverse smoothly if the outgoing page is requested again.
        reversing = self.motion.pending is not None and self.pages[target].winfo_ismapped()
        distance = abs(self.pages[target].winfo_x()) if reversing else None
        self.motion.cancel()
        if self.winfo_viewable():
            self.nav.focus_set()
        for i, page in enumerate(self.pages):
            if i not in (old, target):
                page.place_forget()
        incoming, outgoing = self.pages[target], self.pages[old]

        def move(p):
            self.marker = start+(target-start)*p
            self.paint()
            if p >= 1:
                outgoing.place_forget()
                incoming.place(x=0, y=0, relheight=1, relwidth=1)
            else:
                width = self.stage.winfo_width()
                x = round((1-p)*direction*(distance if reversing else width))
                outgoing.place(x=x-direction*width, y=0, relheight=1, relwidth=1)
                incoming.place(x=x, y=0, relheight=1, relwidth=1)

        self.motion.start(.22 if reversing else .285, move)


class LyricRoll(tk.Canvas):
    def __init__(self, parent):
        super().__init__(parent, bg=BG, highlightthickness=0, height=120)
        self.data = ("", "", "")
        self.track = None
        self.line_id = None
        self.motion = Tween(self)
        self.bind("<Configure>", self.layout)
        self.bind("<Unmap>", self.layout)

    def layout(self, event=None):
        self.motion.cancel()
        self.draw(self.data, 0, 1)

    def update_lines(self, lines, track, line_id=None):
        if (lines, track, line_id) == (self.data, self.track, self.line_id):
            return
        old = self.data
        same_song = track == self.track and track is not None
        earlier = (same_song and line_id is not None and self.line_id is not None
                   and line_id < self.line_id)
        self.data, self.track, self.line_id = lines, track, line_id
        if not self.winfo_viewable() or not any(old):
            self.layout()
            return
        adjacent = same_song and (old[0] if earlier else old[2]) == lines[1] and lines[1]
        if adjacent:
            stack = (lines[0], *old) if earlier else (*old, lines[2])
            def slide(p):
                if p == 1:
                    self.draw(lines, 0, 1)
                else:
                    self.draw(stack, p-1 if earlier else -p, 1)
            self.motion.start(.38, slide)
        else:
            def change(p):
                if p < .32:
                    self.draw(old, -.24*p, 1-p/.32)
                else:
                    self.draw(lines, .23*(1-p), (p-.32)/.68)
            self.motion.start(.32, change)

    def draw(self, lines, shift, opacity):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 15 or h < 15:
            return
        step = min(90, h*.31)
        for i, line in enumerate(lines):
            pos = i-1+shift
            if not line or abs(pos) >= 2:
                continue
            weight = max(0, 1-abs(pos))
            size = round(min(18, h*.091) + weight*min(10, h*.055))
            size = max(size, 14)
            ink = blend("#9391af", "#f6f1ff", weight)
            ink = blend(BG, ink, max(0, min(1, 2-abs(pos))*opacity))
            item = self.create_text(w/2, h/2+step*pos, text=line, justify="center", fill=ink,
                                    font=("Segoe UI Semibold", -size), width=w-28)
            available = step*(.95 if sum(map(bool, lines))>1 else 2)
            while self.bbox(item)[3]-self.bbox(item)[1] > available and size>13:
                size -= 1
                self.itemconfigure(item, font=("Segoe UI Semibold", -size))
            # Keep unusually long tags and unsplit lyrics inside their row.
            if self.bbox(item)[3]-self.bbox(item)[1] > available:
                lo, hi = 0, len(line)
                while hi-lo>1:
                    mid=(hi+lo)//2
                    self.itemconfigure(item,text=line[:mid]+"…")
                    if self.bbox(item)[3]-self.bbox(item)[1] <= available:
                        lo=mid
                    else:
                        hi=mid
                self.itemconfigure(item,text=line[:lo]+"…")


class TrackCard(tk.Canvas):
    """Rebuild the artwork only on a track or geometry change."""
    def __init__(self, parent, icon):
        super().__init__(parent, height=190, bg=BG, highlightthickness=0)
        self.cover = None
        self.icon = icon
        self.info = None
        self.ratio = 0
        self.geometry_key = None
        self.times = ("0:00", "–:––")
        self.bind("<Configure>", self.paint)
        self.bind("<Map>", self.animate)
        self.bind("<Unmap>", self.pause)
        self.timer = None

    def pause(self, event=None):
        if self.timer is not None:
            self.after_cancel(self.timer)
            self.timer = None

    def animate(self, event=None):
        self.pause()
        self.delete("bars")
        if not self.winfo_viewable() or not self.info or not self.info[2]:
            return
        x, y = self.winfo_width()-60, 33
        for i in range(5):
            h = 2 + 8*abs(math.sin(4.2*time.monotonic()+i*2.2))
            self.create_line(x+i*6,y-h,x+i*6,y+h, fill=MINT,width=3,capstyle="round",tags="bars")
        self.timer = self.after(60, self.animate)

    def set_cover(self, img):
        self.cover = img
        self.paint()

    def update_song(self, title, artist, playing, percent, elapsed, total):
        if (self.times == (elapsed,total) and self.ratio == percent/100
                and self.info == (title, artist, playing)):
            return
        self.times = elapsed, total
        self.ratio = percent/100
        if self.info != (title, artist, playing):
            self.info = (title, artist, playing)
            self.paint()
        self.seek()

    def seek(self):
        self.delete("timeline")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 80:
            return
        x = 23+(w-46)*self.ratio
        y = h-41
        self.create_line(23,y,w-23,y, fill="#706d8b",width=4,capstyle="round",tags="timeline")
        if self.ratio:
            self.create_line(23,y,x,y, fill=MINT,width=4,capstyle="round",tags="timeline")
            self.create_oval(x-4,y-4,x+4,y+4, fill=WHITE,outline="",tags="timeline")
        for i, stamp in enumerate(self.times):
            self.create_text(w-22 if i else 22,h-20,anchor="e" if i else "w",
                             text=stamp,font=("Consolas",-13),fill="#e8e3f7",tags="timeline")

    def paint(self, event=None):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 100 or h < 90 or not self.info:
            return
        if event is not None and self.geometry_key == (w,h):
            return
        self.geometry_key = w,h
        self.delete("all")
        size = h-82
        # Diffuse cover colors under the title, with a dark scrim for contrast.
        if self.cover:
            layer = self.cover.convert("RGB").resize((26,14)).filter(ImageFilter.GaussianBlur(3))
            # Tint light or monochrome covers without losing text contrast.
            base = Image.new("RGB",(2,2))
            base.putdata([(70,35,116),(18,50,80),(35,24,67),(18,21,44)])
            layer = Image.blend(layer, base.resize(layer.size),.79)
        else:
            layer = Image.new("RGB",(4,2))
            layer.putdata([(104,64,175),(72,47,125),(43,42,91),(33,64,82),
                           (44,39,89),(45,37,80),(30,30,61),(32,48,69)])
        layer = layer.resize((w,h),Image.Resampling.BICUBIC)
        # A fine wave motif and a grooved record behind the square sleeve.
        detail = Image.new("RGBA",(w*2,h*2))
        d = ImageDraw.Draw(detail)
        for k in range(13):
            pts = [(x,round(h*1.2 + k*5 + 32*math.sin(x/w*4+k*.06)
                    - 100*(x/(2*w))**5)) for x in range(0,w*2+6,6)]
            d.line(pts,fill=(213,198,255,23),width=2)
        center = size*2+3
        cy = size+40
        for r in range(size-2,0,-1):
            shade = 55 if r%6==0 else 23
            d.ellipse((center-r,cy-r,center+r,cy+r),fill=(shade,shade,shade+10,255))
        for angle in range(-39,40):
            v = int(85*math.cos(angle*math.pi/80)**3)
            for direction in (42,222):
                theta = math.radians(direction+angle)
                d.line((center,cy,center+size*math.cos(theta),cy+size*math.sin(theta)),
                       fill=(v+22,v+22,v+41,255),width=2)
        d.ellipse((center-size*.33,cy-size*.33,center+size*.33,cy+size*.33),fill=LILAC)
        layer = Image.alpha_composite(layer.convert("RGBA"), detail.resize((w,h),Image.Resampling.LANCZOS))
        art = self.cover if self.cover else self.icon
        art = art.resize((size,size),Image.Resampling.LANCZOS)
        if self.cover:
            art = rounded(art,12)
        layer.paste(art,(20,20),art)
        self.photo = ImageTk.PhotoImage(rounded(layer,20))
        self.create_image(0,0,image=self.photo,anchor="nw")
        title, artist, playing = self.info
        left = int(size*1.5)+28
        for name, y, sz, ink in [(title,cy/2-(12 if artist else 0),25 if w>=510 else 20,WHITE),
                                  (artist,cy/2+20,16,"#dedbea")]:
            if not name:
                continue
            ft = ("Segoe UI Semibold" if name == title else "Segoe UI", -sz)
            label = self.create_text(left,y,anchor="w",text=name,fill=ink,font=ft)
            max_x = w-(77 if playing else 20)
            if self.bbox(label)[2] > max_x:
                low, high = 0,len(name)
                while high-low>1:
                    mid=(high+low)//2
                    self.itemconfigure(label,text=name[:mid]+"…")
                    if self.bbox(label)[2] <= max_x:
                        low=mid
                    else:
                        high=mid
                self.itemconfigure(label,text=name[:low]+"…")
        self.seek()
        self.animate()


def configure_theme(root):
    root.configure(bg=BG)
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", background=BG, foreground=WHITE, font=("Segoe UI", -14),
                    bordercolor=BG, lightcolor=BG, darkcolor=BG, arrowcolor=MUTED,
                    fieldbackground=FIELD, troughcolor=FIELD, insertcolor=WHITE)
    for widget in ("TEntry", "TSpinbox", "TCombobox"):
        style.configure(widget, padding=(10,5), background=FIELD, bordercolor=FIELD,
                        lightcolor=FIELD, darkcolor=FIELD)
        style.map(widget, fieldbackground=[("readonly", FIELD)], foreground=[("readonly", WHITE)],
                  background=[("active", FIELD)], bordercolor=[("focus", ACCENT),("active","#645687")],
                  selectbackground=[("readonly", FIELD)], selectforeground=[("readonly",WHITE)])
    root.option_add("*TCombobox*Listbox.background", FIELD)
    root.option_add("*TCombobox*Listbox.foreground", WHITE)
    root.option_add("*TCombobox*Listbox.selectBackground", "#6644a6")
    style.configure("TButton", padding=(10, 7), background=BG, foreground=MUTED, borderwidth=0)
    style.map("TButton", background=[("active", FIELD)], foreground=[("active", WHITE)])
    root.button_art = []
    for name, fill, hover in (("Start","#7951e6","#9068fa"), ("Stop","#453452","#624561")):
        normal = background(48,44,15,fill)
        active = background(48,44,15,hover)
        root.button_art.extend((normal,active))
        style.element_create(name+".surface", "image", normal, ("active",active),
                             border=14, sticky="nsew")
        style.layout(name+".TButton", [(name+".surface",{"sticky":"nsew","children":[
            ("Button.padding",{"sticky":"nsew","children":[
                ("Button.label",{"sticky":"nsew"})]})]})])
    style.configure("Start.TButton", background=BG, foreground=WHITE, padding=(5,0),
                    font=("Segoe UI Semibold",-16))

    style.configure("Stop.TButton", background=BG,foreground="#ffc1de",padding=(5,0),
                    font=("Segoe UI Semibold",-16))

    style.configure("TCheckbutton", indicatorbackground=FIELD, foreground=WHITE)
    style.map("TCheckbutton", background=[("active", BG)], indicatorbackground=[("selected",ACCENT)])
    style.configure("TLabelframe", borderwidth=0, relief="flat")
    style.configure("TLabelframe.Label", foreground=WHITE, font=("Segoe UI Semibold", -20))
