"""
Lyrics Status - hiển thị lyrics đồng bộ + ảnh bìa lên Discord khi nghe nhạc bằng Mochy.
Có giao diện, khay hệ thống và tự chạy cùng Windows. Đóng gói thành .exe bằng build.bat.
"""
import asyncio
from release import VERSION
from motion_ui import (BG, WHITE, MUTED, MINT, LILAC, PANEL,
                       SlideTabs, LyricRoll, TrackCard, configure_theme)
from localization import LANGUAGES, set_language, tr
import bisect
import ctypes
import io
import json
import os
import queue
import re
import sys
import threading
import unicodedata
import time
import webbrowser
from datetime import datetime, timezone
from difflib import SequenceMatcher
import tkinter as tk
from tkinter import ttk, messagebox

import requests
from PIL import Image, ImageDraw, ImageTk
import pystray
from pypresence import AioPresence, ActivityType

try:  # có từ các bản pypresence mới
    from pypresence import StatusDisplayType
except ImportError:
    StatusDisplayType = None

from winrt.windows.media.control import (
    GlobalSystemMediaTransportControlsSessionManager as MediaManager,
)

from pypresence import baseclient

# Some Windows clients accept IPC even when the library's probe fails.
_find_ipc = baseclient.get_ipc_path


def windows_ipc(pipe=None):
    path = _find_ipc(pipe)
    if path:
        return path
    names = set(os.listdir(r"\\.\pipe"))
    for number in ([pipe] if pipe is not None else range(10)):
        name = f"discord-ipc-{number}"
        if name in names:
            return rf"\\.\pipe\{name}"


if sys.platform == "win32":
    baseclient.get_ipc_path = windows_ipc


def disconnect(rpc):
    # AioPresence.close also tries to close the worker's running event loop.
    writer = getattr(rpc, "sock_writer", None)
    if writer:
        writer.close()

APP_NAME = "LyricsStatus"
CFG_DIR = os.path.join(os.environ.get("APPDATA", "."), APP_NAME)
CFG_FILE = os.path.join(CFG_DIR, "config.json")
DEFAULT_CFG = {
    "language": "vi",
    "client_id": "",
    "app_filter": "mochy",
    "display": "title",      # "title" = dòng trạng thái hiện tên bài, "lyric" = hiện lyrics
    "autostart": False,
    "buttons": [
        {"label": "GitHub", "url": "https://github.com/ANGCET/LyricsStatus"},
        {"label": "", "url": ""},
    ],
    "strict_apps": "chrome, msedge, firefox, brave, opera",  # chỉ hiện khi nhận ra là bài hát (có lyrics hoặc có trong kho nhạc)
    "offset": 1.0,           # giây: cho lyrics hiện sớm hơn để bù độ trễ
}
MIN_INTERVAL = 4             # giây, tránh bị Discord giới hạn tốc độ cập nhật
LRC_RE = re.compile(r"\[(\d+):(\d+(?:\.\d+)?)\](.*)")
PLAYING = 4                  # PlaybackStatus.PLAYING


LOG_Q = queue.Queue()


class LogWriter:
    """Chuyển print() vào khung nhật ký (exe không có cửa sổ console)."""

    def write(self, text):
        if text and text.strip():
            LOG_Q.put(text.rstrip())

    def flush(self):
        pass


def load_cfg():
    cfg = dict(DEFAULT_CFG)
    try:
        with open(CFG_FILE, encoding="utf-8") as f:
            cfg.update(json.load(f))
    except Exception:
        pass
    return cfg


def save_cfg(cfg):
    try:
        os.makedirs(CFG_DIR, exist_ok=True)
        with open(CFG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(tr("Không lưu được cài đặt:"), e)


def set_autostart(enable):
    import winreg
    key = winreg.OpenKey(
        winreg.HKEY_CURRENT_USER,
        r"Software\Microsoft\Windows\CurrentVersion\Run",
        0,
        winreg.KEY_SET_VALUE,
    )
    try:
        if enable:
            if getattr(sys, "frozen", False):
                cmd = f'"{sys.executable}" --minimized'
            else:
                pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
                cmd = f'"{pyw}" "{os.path.abspath(__file__)}" --minimized'
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, cmd)
        else:
            try:
                winreg.DeleteValue(key, APP_NAME)
            except FileNotFoundError:
                pass
    finally:
        winreg.CloseKey(key)


# ----------------------------------------------------------------------------
# Lấy lyrics / ảnh bìa (giống bản dòng lệnh)
# ----------------------------------------------------------------------------
MUSIC_HINT = re.compile(
    r"(?i)(official\s*(mv|m/v|music\s*video|audio|video|lyrics?)|\bm/?v\b|\blyrics?\b"
    r"|lyric\s*video|visualizer|\bvevo\b|-\s*topic\b|\bost\b)"
)


def looks_like_music(artist, title):
    """Tiêu đề/kênh có dấu hiệu là nhạc (Official MV, Lyrics, VEVO, Topic...)."""
    return bool(MUSIC_HINT.search(f"{artist} {title}"))


def title_variants(artist, title):
    """Các cách đoán (nghệ sĩ, tên bài) từ tiêu đề kiểu YouTube."""
    clean = re.sub(r"[\(\[].*?[\)\]]", " ", title)
    clean = re.sub(r"(?i)\b(official|m/?v|lyrics?|audio|video|visualizer)\b", " ", clean)
    clean = re.sub(r"\s+", " ", clean).strip(" -–|/.")
    chan = re.sub(r"(?i)\b(official|vevo|topic|music|channel|records?)\b", " ", artist)
    chan = re.sub(r"\s+", " ", chan).strip(" -–")
    first = re.split(r",|&| feat\.| ft\.", chan)[0].strip()
    out = [(artist, title)]
    parts = re.split(r"\s+[-–/|]\s+", clean, maxsplit=1)
    if len(parts) == 2:
        left, right = parts[0].strip(" ."), parts[1].strip(" .")
        out += [(first, left), (left, right), (right, left), (first, right)]
    out.append((first, clean))
    seen, res = set(), []
    for a, t in out:
        a, t = a.strip(), t.strip()
        if t and (a, t) not in seen:
            seen.add((a, t))
            res.append((a, t))
    return res[:6]


def parse_lrc(lrc):
    pairs = []
    for raw in (lrc or "").splitlines():
        m = LRC_RE.match(raw.strip())
        if m:
            pairs.append((int(m[1]) * 60 + float(m[2]), m[3].strip()))
    pairs.sort(key=lambda x: x[0])
    return [p[0] for p in pairs], [p[1] for p in pairs]


def pick_song(items, artist, title, duration, fields):
    best, score = None, -1
    for item in items:
        art, name, length = fields(item)
        delta = abs(length - duration) if length and duration else 10
        t = _sim(title, name)
        a = _artist_sim(artist, art) if artist else 0.5
        if delta > 20 or t < 0.75 or a < 0.5:
            continue
        rank = 0.6*t + 0.4*a - delta/100
        if rank > score:
            best, score = item, rank
    return best


def src_lrclib_get(artist, title, duration):
    r = requests.get(
        "https://lrclib.net/api/get",
        params={"artist_name": artist, "track_name": title, "duration": int(duration)},
        timeout=(3, 5),
    )
    return r.json().get("syncedLyrics") if r.ok else None


def src_lrclib_search(artist, title, duration):
    r = requests.get(
        "https://lrclib.net/api/search",
        params={"q": f"{artist} {title}".strip()},
        timeout=(3, 5),
    )
    if not r.ok:
        return None
    items = [x for x in r.json() if x.get("syncedLyrics")]
    best = pick_song(items, artist, title, duration, lambda x: (
        x.get("artistName"), x.get("trackName"), x.get("duration") or 0))
    return best["syncedLyrics"] if best else None


def src_netease(artist, title, duration):
    """NetEase Cloud Music (API không chính thức, có thể thay đổi)."""
    h = {"User-Agent": "Mozilla/5.0", "Referer": "https://music.163.com/"}
    r = requests.post(
        "https://music.163.com/api/search/get/web",
        data={"s": f"{artist} {title}".strip(), "type": 1, "limit": 8, "offset": 0},
        headers=h,
        timeout=(3, 5),
    )
    if not r.ok:
        return None
    data = r.json()
    result = data.get("result") if isinstance(data, dict) else None
    if not isinstance(result, dict):
        print(tr("   [lyrics] NetEase không trả kết quả:"), str(data)[:100])
        return None
    songs = [x for x in (result.get("songs") or []) if isinstance(x, dict)]
    best = pick_song(songs, artist, title, duration, lambda x: (
        ", ".join(a.get("name", "") for a in x.get("artists") or []),
        x.get("name"), (x.get("duration") or 0) / 1000))
    if not best:
        return None
    r = requests.get(
        "https://music.163.com/api/song/lyric",
        params={"id": best["id"], "lv": 1, "kv": 1, "tv": -1},
        headers=h,
        timeout=(3, 5),
    )
    if not r.ok:
        return None
    data = r.json()
    lrc = data.get("lrc") if isinstance(data, dict) else None
    return lrc.get("lyric") if isinstance(lrc, dict) else None


SOURCES = [
    ("LRCLIB", src_lrclib_get),
    ("LRCLIB (tìm gần đúng)", src_lrclib_search),
    ("NetEase", src_netease),
]


def fetch_lyrics(artist, title, duration, cancelled):
    """Thử lần lượt nhiều nguồn, trả về (list_thời_gian, list_dòng)."""
    variants = title_variants(artist, title)

    result = ([], [])
    for a_name, t_name in variants:
        for name, fn in SOURCES:
            if cancelled.is_set():
                return [], []
            try:
                times, lines = parse_lrc(fn(a_name, t_name, duration))
            except Exception as e:
                print(tr("   [lyrics] lỗi nguồn {name}: {e}").format(name=tr(name), e=e))
                continue
            if times:
                print(tr("   [lyrics] nguồn: {name}").format(name=tr(name)))
                result = (times, lines)
                break
        if result[0]:
            break
    if not result[0]:
        print(tr("   [lyrics] KHÔNG TÌM THẤY ở nguồn nào"))
    return result





def _norm(x):
    x = unicodedata.normalize("NFKD", (x or "").lower())
    x = "".join(c for c in x if not unicodedata.combining(c)).replace("đ", "d")
    return re.sub(r"[\W_]+", " ", x).strip()


def _sim(a, b):
    a, b = _norm(a), _norm(b)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    if len(min(a, b, key=len)) >= 3 and (a in b or b in a):
        return 0.9
    return SequenceMatcher(None, a, b).ratio()


def _artist_sim(want, got):
    want = want or ""
    parts = [x for x in re.split(r",|&| feat\.| ft\.| x ", want) if x.strip()]
    return max(_sim(x, got) for x in parts + [want])


def best_cover(items, want_artist, want_title, duration, get):
    """Chọn ảnh của kết quả khớp cả tên bài lẫn nghệ sĩ. get(x) -> (nghệ sĩ, bài, giây, url)."""
    best, best_score = None, 0.0
    for x in items or []:
        art, ttl, secs, url = get(x)
        t_sim, a_sim = _sim(want_title, ttl), _artist_sim(want_artist, art)
        if not url or t_sim < 0.7 or a_sim < 0.5:
            continue
        score = 0.6 * t_sim + 0.4 * a_sim
        if duration and secs:
            d = abs(secs - duration)
            score += 0.2 if d <= 15 else (-0.2 if d > 60 else 0)
        if score > best_score:
            best, best_score = url, score
    return best


def fetch_cover(artist, title, duration, cancelled):
    """Tìm ảnh bìa (iTunes trước, Deezer dự phòng), chỉ nhận kết quả đúng bài + đúng nghệ sĩ."""
    url = None
    variants = title_variants(artist, title)
    for a, t in variants:
        if url or cancelled.is_set():
            break
        try:
            r = requests.get(
                "https://itunes.apple.com/search",
                params={"term": f"{a} {t}".strip(), "entity": "song", "limit": 10},
                timeout=(3, 5),
            )
            res = r.json().get("results") if r.ok else None
            url = best_cover(
                res, a, t, duration,
                lambda x: (
                    x.get("artistName", ""), x.get("trackName", ""),
                    (x.get("trackTimeMillis") or 0) / 1000,
                    (x.get("artworkUrl100") or "").replace("100x100bb", "600x600bb"),
                ),
            )
        except Exception as e:
            print(tr("Lỗi iTunes:"), e)
    for a, t in variants[:3]:
        if url or cancelled.is_set():
            break
        try:
            r = requests.get(
                "https://api.deezer.com/search",
                params={"q": f'artist:"{a}" track:"{t}"', "limit": 10},
                timeout=(3, 5),
            )
            data = r.json().get("data") if r.ok else None
            url = best_cover(
                data, a, t, duration,
                lambda x: (
                    (x.get("artist") or {}).get("name", ""), x.get("title", ""),
                    x.get("duration") or 0, (x.get("album") or {}).get("cover_big"),
                ),
            )
        except Exception as e:
            print(tr("Lỗi Deezer:"), e)
    return url


class Lookup:
    """One background job per lookup type. Only the polling thread owns cache."""
    def __init__(self, fetch):
        self.fetch = fetch
        self.cache = {}
        self.active = None
        self.done = queue.SimpleQueue()

    def cancel(self):
        if self.active:
            self.active[1].set()

    def run(self, key, token):
        value = None
        try:
            value = self.fetch(*key, token)
        except Exception as exc:
            print(self.fetch.__name__, exc)
        finally:
            self.done.put((key, token, value))

    def poll(self, key):
        now = time.monotonic()
        try:
            old, token, value = self.done.get_nowait()
        except queue.Empty:
            pass
        else:
            self.active = None
            if not token.is_set():
                found = value[0] if isinstance(value, tuple) else value
                self.cache[old] = (now + (3600 if found else 60), value)
                if len(self.cache) > 128:
                    del self.cache[next(iter(self.cache))]
        if self.active and self.active[0] != key:
            self.cancel()
        expires, value = self.cache.get(key, (0, None))
        if expires > now:
            return value, False
        if not self.active:
            self.active = (key, threading.Event())
            threading.Thread(target=self.run, args=self.active, daemon=True).start()
        return None, True


async def get_session(app_filter):
    """Chọn phiên phát nhạc. app_filter có thể là nhiều tên, cách nhau dấu phẩy."""
    manager = await MediaManager.request_async()
    sessions = list(manager.get_sessions())
    get_session.ids = [s.source_app_user_model_id for s in sessions]
    names = [n.strip().lower() for n in re.split(r"[,;]", app_filter or "") if n.strip()]
    if names:
        candidates = [
            s for s in sessions
            if any(n in s.source_app_user_model_id.lower() for n in names)
        ]
    else:
        candidates = sessions
    for s in candidates:  # ưu tiên phiên đang phát
        if int(s.get_playback_info().playback_status) == PLAYING:
            return s
    return candidates[0] if candidates else None


# ----------------------------------------------------------------------------
# Luồng nền: đọc nhạc đang phát và cập nhật Discord
# ----------------------------------------------------------------------------
class Worker(threading.Thread):
    def __init__(self, cfg, state):
        super().__init__(daemon=True)
        self.cfg = dict(cfg)
        self.state = state
        self.stop_evt = threading.Event()
        self.lyrics = Lookup(fetch_lyrics)
        self.covers = Lookup(fetch_cover)

    def stop(self):
        self.stop_evt.set()

    def run(self):
        self.state.update(running=True, status="Đang khởi động...")
        try:
            asyncio.run(self.main())
        except Exception as e:
            print(tr("Lỗi nghiêm trọng:"), repr(e))
        finally:
            self.lyrics.cancel()
            self.covers.cancel()
            self.state.update(
                running=False, status="Đã dừng", playing=False,
                title="", artist="", line="", cover=None,
            )

    async def connect(self):
        rpc = AioPresence(self.cfg["client_id"])
        try:
            await asyncio.wait_for(rpc.connect(), 8)
            return rpc
        except Exception:
            disconnect(rpc)
            self.state["status"] = (
                "Chưa kết nối được Discord. Đang thử lại..."
            )
            return None

    async def main(self):
        st, cfg = self.state, self.cfg
        rpc = None
        last_line = last_track = None
        last_update = last_start = 0.0
        last_ids = None
        buttons = [
            {"label": b["label"][:32], "url": b["url"]}
            for b in (cfg.get("buttons") or [])
            if b.get("label") and b.get("url")
        ][:2]
        strict_names = [
            n.strip().lower() for n in re.split(r"[,;]", cfg.get("strict_apps", "")) if n.strip()
        ]

        while not self.stop_evt.is_set():
            await asyncio.sleep(0.5)

            if rpc is None:
                rpc = await self.connect()
                if rpc is None:
                    await asyncio.sleep(3)
                    continue
                st["status"] = "Đã kết nối Discord - chờ nhạc..."
                last_line = last_track = None

            try:
                session = await get_session(cfg["app_filter"])
                ids = tuple(getattr(get_session, "ids", []))
                if ids != last_ids:
                    last_ids = ids
                    print(tr("App đang có media:"), ", ".join(ids) if ids else tr("(không có)"))
                if not session or int(session.get_playback_info().playback_status) != PLAYING:
                    self.lyrics.cancel()
                    self.covers.cancel()
                    st.update(playing=False, title="", artist="", line="", cover=None)
                    if last_line is not None:
                        await rpc.clear()
                        last_line = last_track = None
                        st["status"] = "Đã kết nối Discord - chờ nhạc..."
                    continue

                props = await session.try_get_media_properties_async()
                title, artist = props.title, props.artist
                tl = session.get_timeline_properties()
                duration = tl.end_time.total_seconds()
                lu = tl.last_updated_time
                if lu.tzinfo is None:
                    lu = lu.replace(tzinfo=timezone.utc)
                elapsed = (datetime.now(timezone.utc) - lu).total_seconds()
                pos = tl.position.total_seconds() + max(elapsed, 0)

                key = (artist or "", title or "", round(duration))
                lyrics, searching = self.lyrics.poll(key)
                times, lines = lyrics or ([], [])
                cover, loading_cover = self.covers.poll(key)
                sid = session.source_app_user_model_id.lower()
                if (not times and not cover and not looks_like_music(artist, title)
                        and any(n in sid for n in strict_names)):
                    st["status"] = ("Đang nhận diện nhạc..." if searching or loading_cover
                                    else "Đang chờ nhạc...")
                    # Không có lyrics và không phải bài hát trong kho nhạc (vlog...) -> không hiện
                    st.update(playing=False, title="", artist="", line="", cover=None)
                    if last_line is not None:
                        await rpc.clear()
                        last_line = last_track = None
                    continue
                if times:
                    i = bisect.bisect_right(times, pos + float(cfg.get("offset", 0))) - 1
                    line = lines[i] if i >= 0 and lines[i] else "♪"
                else:
                    line = "♪" if searching else tr("(không có lyrics)")
                before, after = neighbours(lines, i) if times else ("", "")
                st.update(playing=True, title=title, artist=artist, line=line, cover=cover,
                          before=before, after=after, position=pos, duration=duration,
                          searching=searching, line_id=i if times else None)

                track = (key, cover)
                start = int(time.time() - pos)
                changed = (line != last_line or track != last_track
                           or abs(start - last_start) > 2)
                if not changed or time.time() - last_update < MIN_INTERVAL:
                    continue

                extra = {}
                if StatusDisplayType is not None:
                    extra["status_display_type"] = (
                        StatusDisplayType.DETAILS if cfg["display"] == "title"
                        else StatusDisplayType.STATE
                    )
                if cover:
                    extra["large_image"] = cover
                if buttons:
                    extra["buttons"] = buttons
                await rpc.update(
                    activity_type=ActivityType.LISTENING,
                    details=title[:128],
                    state=line[:128] if len(line) >= 2 else "♪ ♪",
                    start=start,
                    end=int(start + duration) if duration else None,
                    **extra,
                )
                last_start = start
                last_line, last_track, last_update = line, track, time.time()
                st["status"] = "Đang hiển thị lên Discord"
            except Exception as e:
                print(tr("Lỗi:"), repr(e))
                try:
                    disconnect(rpc)
                except Exception:
                    pass
                rpc = None
                st["status"] = "Mất kết nối Discord, đang thử lại..."

        if rpc is not None:
            try:
                await rpc.clear()
                disconnect(rpc)
            except Exception:
                pass


# ----------------------------------------------------------------------------
# Giao diện
# ----------------------------------------------------------------------------
def make_icon():
    img = Image.new("RGBA", (256, 256))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((4, 4, 251, 251), 64, fill="#8155ed")
    for i, height in enumerate((54, 110, 166, 88, 48)):
        x = 36 + 40*i
        d.rounded_rectangle((x, 128-height//2, x+23, 128+height//2), 12,
                            fill="#80f6db" if i == 2 else "white")
    return img


def clock_label(seconds):
    minutes, seconds = divmod(max(0, int(seconds)), 60)
    return f"{minutes}:{seconds:02d}"


def neighbours(lines, index):
    previous = next((v for v in reversed(lines[:max(index, 0)]) if v), "")
    following = next((v for v in lines[index+1:] if v), "")
    return previous, following


class App:
    DISPLAY_LABELS = {"title": "Tên bài hát", "lyric": "Lyrics"}

    def __init__(self, start_minimized=False):
        self.cfg = load_cfg()
        self.cfg["language"] = set_language(self.cfg.get("language"))
        self.captions = []
        self.state = dict(
            running=False, status="Chưa chạy", playing=False,
            title="", artist="", line="", cover=None,
        )
        self.worker = None
        self.shown_cover = None
        self.images = queue.SimpleQueue()

        self.root = tk.Tk()
        self.root.title(f"Lyrics Status {VERSION}")
        self.root.geometry(f"624x{min(742, self.root.winfo_screenheight()-95)}")
        self.root.minsize(480, 535)
        self.icon = ImageTk.PhotoImage(make_icon().resize((64, 64)))
        self.root.iconphoto(True, self.icon)
        self.root.protocol("WM_DELETE_WINDOW", self.hide)
        self.build_ui()
        self.update_language()
        self.make_tray()
        # Use the native dark title bar on supported versions of Windows.
        try:
            hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id())
            enabled = ctypes.c_int(1)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(enabled), 4)
        except (AttributeError, OSError):
            pass
        self.root.after(150 if self.root.winfo_viewable() else 500, self.refresh)

        if not self.cid_var.get().strip():
            self.book.select(1)
            self.state["status"] = "Nhập Application ID để bắt đầu."
            self.render_state()
        if start_minimized:
            self.root.withdraw()
            if self.cid_var.get().strip():
                self.start()

    # ---- dựng giao diện ----
    def caption(self, widget, message):
        self.captions.append((widget, message))
        widget.configure(text=tr(message))
        return widget

    def change_language(self, event=None):
        index = self.language_picker.current()
        if index < 0:
            return
        self.cfg["language"] = set_language(tuple(LANGUAGES)[index])
        # Save only the language preference, leaving pending form edits alone.
        save_cfg(self.cfg)
        self.update_language()

    def update_language(self):
        for widget, message in self.captions:
            widget.configure(text=tr(message))
        for i, name in enumerate(self.tab_names):
            self.book.tab(i, text=tr(name))
        selected = self.display_picker.current()
        self.display_picker.configure(values=[tr(x) for x in self.DISPLAY_LABELS.values()])
        self.display_picker.current(max(0, selected))
        self.render_state()
        self.preview_buttons()
        if getattr(self, "tray", None):
            self.tray.update_menu()

    def build_ui(self):
        r = self.root
        configure_theme(r)
        pad = {"padx": 6, "pady": (0, 4)}
        head = ttk.Frame(r)
        head.pack(fill="x", padx=23, pady=(16,14))
        self.logo = ImageTk.PhotoImage(make_icon().resize((38, 38), Image.Resampling.LANCZOS))
        ttk.Label(head, image=self.logo).pack(side="left")
        ttk.Label(head, text="Lyrics Status", font=("Segoe UI Semibold", -22)).pack(side="left", padx=10)
        self.caption(ttk.Button(head, command=self.quit, cursor="hand2", width=10), "Thoát hẳn").pack(side="right")

        row = ttk.Frame(r)
        row.pack(side="bottom", fill="x", padx=24, pady=(12,17))
        tk.Frame(r, bg="#2b293c", height=1).pack(side="bottom", fill="x", padx=24)
        self.btn = ttk.Button(row, text=tr("Bắt đầu"), style="Start.TButton",
                              command=self.toggle, cursor="hand2")
        self.btn.pack(side="right")
        self.dot = tk.Canvas(row, width=18, height=20, highlightthickness=0, bg=BG)
        self.dot.pack(side="left", padx=(0,7))
        self.signal = self.dot.create_oval(4,6,13,15,fill=MUTED,outline="")
        self.status_var = tk.StringVar()
        ttk.Label(row, textvariable=self.status_var, foreground=MUTED, wraplength=285).pack(side="left")

        self.tab_names = ("Đang phát", "Cài đặt", "Nút Discord", "Nhật ký")
        self.book = SlideTabs(r, self.tab_names)
        self.book.pack(fill="both", expand=True, padx=24, pady=(0,9))
        player, settings, buttons, logs = self.book.pages
        self.card = TrackCard(player, make_icon())
        self.card.pack(fill="x")
        self.title_var, self.artist_var = tk.StringVar(), tk.StringVar()
        self.elapsed, self.total = tk.StringVar(), tk.StringVar()
        self.previous, self.line_var, self.following = [tk.StringVar() for _ in range(3)]
        self.lyrics = LyricRoll(player)
        self.lyrics.pack(expand=True,fill="both")
        player.bind("<Configure>", lambda ev: self.card.configure(height=min(202,max(152,int(ev.height*.45)))))
        muted, white, panel = MUTED, WHITE, PANEL
        top = ttk.Frame(settings)
        top.pack(fill="x", padx=7, pady=(0,6))
        self.caption(ttk.Label(top, font=("Segoe UI Semibold",-20)), "Kết nối và hiển thị").pack(side="left")
        portal = ttk.Label(top, text="Discord Developer Portal  ↗", foreground=LILAC, cursor="hand2")
        portal.pack(side="right")
        portal.bind("<Button-1>", lambda _: webbrowser.open("https://discord.com/developers/applications"))
        box = ttk.Frame(settings)
        box.pack(fill="x", **pad)
        box.columnconfigure(1, weight=1)

        def space_fields(event):
            spacing = min(23, max(0, (event.height-308)//6))
            box.rowconfigure(tuple(range(6)), pad=spacing)
        settings.bind("<Configure>", space_fields)
        ttk.Label(box, text="Ngôn ngữ / Language").grid(row=0, column=0, sticky="w", padx=8, pady=3)
        self.language_picker = ttk.Combobox(box, state="readonly", values=list(LANGUAGES.values()))
        self.language_picker.set(LANGUAGES[self.cfg["language"]])
        self.language_picker.grid(row=0, column=1, sticky="ew", padx=8)
        self.language_picker.bind("<<ComboboxSelected>>", self.change_language)
        self.cid_var = tk.StringVar(value=self.cfg["client_id"])
        self.filter_var = tk.StringVar(value=self.cfg["app_filter"])
        self.disp_var = tk.StringVar(value=self.DISPLAY_LABELS.get(self.cfg["display"], "Tên bài hát"))
        self.auto_var = tk.BooleanVar(value=self.cfg.get("autostart", False))
        self.caption(ttk.Label(box), "Discord Application ID:").grid(row=1, column=0, sticky="w", padx=8, pady=3)
        self.cid_entry = ttk.Entry(box, textvariable=self.cid_var)
        self.cid_entry.grid(row=1, column=1, sticky="ew", padx=8)
        self.caption(ttk.Label(box), "App nhạc (cách nhau dấu phẩy):").grid(row=2, column=0, sticky="w", padx=8, pady=3)
        ttk.Entry(box, textvariable=self.filter_var).grid(row=2, column=1, sticky="ew", padx=8)
        self.caption(ttk.Label(box), "Dòng trạng thái:").grid(row=3, column=0, sticky="w", padx=8, pady=3)
        self.display_picker = ttk.Combobox(box, textvariable=self.disp_var, state="readonly",
                                          values=list(self.DISPLAY_LABELS.values()))
        self.display_picker.grid(row=3, column=1, sticky="ew", padx=8)
        self.offset_var = tk.StringVar(value=str(self.cfg.get("offset", 1.0)))
        self.caption(ttk.Label(box), "Bù trễ lyrics (giây):").grid(row=4, column=0, sticky="w", padx=8, pady=3)
        ttk.Spinbox(box, from_=-10, to=10, increment=0.5, width=6,
                    textvariable=self.offset_var).grid(row=4, column=1, sticky="w", padx=8)
        self.strict_var = tk.StringVar(value=self.cfg.get("strict_apps", ""))
        self.caption(ttk.Label(box), "Chỉ hiện nếu là bài hát (app):").grid(row=5, column=0, sticky="w", padx=8, pady=3)
        ttk.Entry(box, textvariable=self.strict_var).grid(row=5, column=1, sticky="ew", padx=8)
        self.caption(ttk.Checkbutton(box, variable=self.auto_var, command=self.toggle_autostart),
                     "Tự chạy khi mở máy (chạy ngầm ở khay hệ thống)").grid(row=6, column=0, columnspan=2, sticky="w", padx=8, pady=3)
        self.caption(ttk.Label(box, foreground=muted), "Bấm Bắt đầu lại để áp dụng các cài đặt khác.").grid(row=7, column=0, columnspan=2, sticky="w", padx=8, pady=(0, 6))

        self.caption(ttk.Label(buttons, font=("Segoe UI Semibold",-20)), "Liên kết trên Discord").pack(anchor="w",padx=7)
        self.caption(ttk.Label(buttons, foreground=MUTED), "Để trống tên và URL để ẩn nút.").pack(anchor="w",padx=7,pady=(5,10))
        bf = ttk.Frame(buttons)
        bf.pack(fill="x", **pad)
        bf.columnconfigure(1, weight=1)
        bf.rowconfigure((0, 1, 2, 3), pad=8)
        self.btn_vars = []
        saved = list(self.cfg.get("buttons") or []) + [{}, {}]
        for i in range(2):
            lab = tk.StringVar(value=saved[i].get("label", ""))
            url = tk.StringVar(value=saved[i].get("url", ""))
            self.btn_vars.append((lab, url))
            self.caption(ttk.Label(bf), f"Nút {i + 1} - tên nút:").grid(row=i * 2, column=0, sticky="w", padx=8, pady=(4, 0))
            ttk.Entry(bf, textvariable=lab).grid(row=i * 2, column=1, sticky="ew", padx=8, pady=(4, 0))
            self.caption(ttk.Label(bf), "Link (URL):").grid(row=i * 2 + 1, column=0, sticky="w", padx=8, pady=(0, 4))
            ttk.Entry(bf, textvariable=url).grid(row=i * 2 + 1, column=1, sticky="ew", padx=8, pady=(0, 4))

        self.preview = tk.Canvas(buttons, height=67, highlightthickness=0, bg=BG)
        self.preview.pack(fill="x", padx=10, expand=True)
        self.preview.bind("<Configure>", self.preview_buttons)
        for label, url in self.btn_vars:
            label.trace_add("write", self.preview_buttons)
            url.trace_add("write", self.preview_buttons)

        lf = self.caption(ttk.LabelFrame(logs), "Nhật ký")
        lf.pack(fill="both", expand=True, **pad)
        self.log = tk.Text(lf, bg=panel, fg=white, bd=0, padx=10, pady=10, height=8, state="disabled", wrap="word", font=("Consolas", 9))
        sb = ttk.Scrollbar(lf, command=self.log.yview)
        self.log.config(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.log.pack(side="left", fill="both", expand=True)

    def preview_buttons(self, *args):
        canvas = self.preview
        canvas.delete("all")
        valid = [name.get().strip() for name, url in self.btn_vars
                 if name.get().strip() and url.get().strip()]
        if valid:
            width = canvas.winfo_width()
            canvas.create_text(0,10,anchor="w",text=tr("Xem trước"),fill=MUTED,font=("Segoe UI",-13))
            step = (width+10)/len(valid)
            for i, label in enumerate(valid):
                left = round(i*step)
                canvas.create_rectangle(left,28,left+step-10,66,fill="#37374b",outline="")
                text = label if len(label)<=18 else label[:17]+"…"
                canvas.create_text(left+step/2-15,46,text=text,fill=WHITE,font=("Segoe UI Semibold",-14))
                canvas.create_text(left+step-31,46,text="↗",fill=WHITE,font=("Segoe UI",-15))

    def set_cover(self, img):
        self.card.set_cover(img)

    # ---- khay hệ thống ----
    def make_tray(self):
        menu = pystray.Menu(
            pystray.MenuItem(lambda item: tr("Mở cửa sổ"), lambda icon, item: self.root.after(0, self.show), default=True),
            pystray.MenuItem(lambda item: tr("Bắt đầu / Dừng"), lambda icon, item: self.root.after(0, self.toggle)),
            pystray.MenuItem(lambda item: tr("Thoát"), lambda icon, item: self.root.after(0, self.quit)),
        )
        self.tray = pystray.Icon(APP_NAME, make_icon(), f"Lyrics Status {VERSION}", menu)
        self.tray.run_detached()

    def show(self):
        self.root.deiconify()
        self.root.lift()

    def hide(self):
        self.root.withdraw()

    # ---- điều khiển ----
    def is_running(self):
        return bool(self.worker and self.worker.is_alive())

    def apply_settings(self):
        self.cfg["client_id"] = self.cid_var.get().strip()
        self.cfg["app_filter"] = self.filter_var.get().strip()
        self.cfg["display"] = tuple(self.DISPLAY_LABELS)[max(0, self.display_picker.current())]
        self.cfg["autostart"] = self.auto_var.get()
        self.cfg["strict_apps"] = self.strict_var.get().strip()
        self.cfg["buttons"] = [
            {"label": lab.get().strip(), "url": url.get().strip()} for lab, url in self.btn_vars
        ]
        try:
            self.cfg["offset"] = max(-10.0, min(10.0, float(self.offset_var.get().replace(",", "."))))
        except ValueError:
            self.cfg["offset"] = 0.0
        save_cfg(self.cfg)

    def start(self):
        if self.is_running():
            return
        self.apply_settings()
        if not re.fullmatch(r"[0-9]+", self.cfg["client_id"]):
            self.show()
            self.book.select(1)
            self.cid_entry.focus_set()
            messagebox.showerror("Lyrics Status", tr("Nhập Application ID dạng số của bạn từ Discord Developer Portal."))
            return
        for i, b in enumerate(self.cfg["buttons"], 1):
            if not b["label"] and not b["url"]:
                continue
            if not b["label"] or not b["url"]:
                messagebox.showerror("Lyrics Status", tr("Nút {i}: cần nhập cả tên nút và link.").format(i=i))
                return
            if not re.match(r"^https?://\S+$", b["url"]) or len(b["url"]) > 512:
                messagebox.showerror("Lyrics Status", tr("Nút {i}: link phải bắt đầu bằng http:// hoặc https://").format(i=i))
                return
        self.worker = Worker(self.cfg, self.state)
        self.worker.start()
        self.render_state()
        self.book.select(0)

    def stop(self):
        if self.is_running():
            self.worker.stop()
            self.state["status"] = "Đang dừng..."

    def toggle(self):
        self.stop() if self.is_running() else self.start()

    def toggle_autostart(self):
        try:
            set_autostart(self.auto_var.get())
            self.apply_settings()
        except Exception as e:
            self.auto_var.set(not self.auto_var.get())
            messagebox.showerror("Lyrics Status", tr("Không đổi được tự chạy: {e}").format(e=e))

    def quit(self):
        self.stop()
        try:
            self.tray.stop()
        except Exception:
            pass
        self.root.after(600, self.root.destroy)

    # ---- cập nhật giao diện ----
    def load_cover(self, url):
        try:
            data = requests.get(url, timeout=(3, 5)).content
            img = Image.open(io.BytesIO(data)).convert("RGB").resize((240, 240), Image.Resampling.LANCZOS)
            self.images.put((url, img))
        except Exception:
            pass

    def render_state(self):
        st = self.state.copy()
        self.status_var.set(tr(st["status"]))
        playing = st["playing"]
        duration = max(0, st.get("duration", 0)) if playing else 0
        pos = max(0, st.get("position", 0)) if playing else 0
        if duration:
            pos = min(pos, duration)
        percent = 100 * pos / duration if duration else 0
        self.elapsed.set(clock_label(pos))
        self.total.set(clock_label(duration) if duration else "–:––")
        self.previous.set(st.get("before", "") if playing else "")
        self.following.set(st.get("after", "") if playing else "")
        if playing:
            self.title_var.set(st["title"] or "—")
            self.artist_var.set(st["artist"])
            self.line_var.set(tr("Đang tìm lời bài hát…") if st.get("searching") else st["line"])
        else:
            self.title_var.set(tr("Chưa có nhạc đang phát"))
            self.artist_var.set("")
            self.line_var.set(tr("Đang chờ nhạc…" if self.is_running() else "Nhấn Bắt đầu để đồng bộ"))

        cover = st.get("cover")
        if cover != self.shown_cover:
            self.shown_cover = cover
            self.set_cover(None)
            if cover:
                threading.Thread(target=self.load_cover, args=(cover,), daemon=True).start()
        while not self.images.empty():
            url, img = self.images.get_nowait()
            if url == cover:
                self.set_cover(img)
        self.card.update_song(self.title_var.get(), self.artist_var.get(), playing,
                              percent, self.elapsed.get(), self.total.get())
        self.lyrics.update_lines((self.previous.get(), self.line_var.get(), self.following.get()),
                                 (st["artist"], st["title"]) if playing else None,
                                 st.get("line_id") if playing else None)
        running = self.is_running()
        action = tr("Dừng" if running else "Bắt đầu")
        if self.btn["text"] != action:
            self.btn.config(text=action, style="Stop.TButton" if running else "Start.TButton")
        self.dot.itemconfigure(self.signal, fill=MINT if playing else LILAC if running else MUTED)

    def refresh(self):
        self.render_state()

        try:
            while True:
                msg = LOG_Q.get_nowait()
                self.log.config(state="normal")
                self.log.insert("end", msg + "\n")
                if int(self.log.index("end-1c").split(".")[0]) > 500:
                    self.log.delete("1.0", "100.0")
                self.log.see("end")
                self.log.config(state="disabled")
        except queue.Empty:
            pass

        self.root.after(150 if self.root.winfo_viewable() and self.is_running() else 450, self.refresh)

    def run(self):
        self.root.mainloop()


INSTANCE_NAME = r"Local\LyricsStatus.8B396DA9.SingleInstance"


def main():
    sys.stdout = sys.stderr = LogWriter()
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    handle = ctypes.c_void_p
    kernel.CreateEventW.argtypes = [handle, ctypes.c_int, ctypes.c_int, ctypes.c_wchar_p]
    kernel.CreateEventW.restype = handle
    kernel.SetEvent.argtypes = kernel.CloseHandle.argtypes = [handle]
    kernel.WaitForSingleObject.argtypes = [handle, ctypes.c_uint32]
    minimized = "--minimized" in sys.argv
    ctypes.set_last_error(0)
    event = kernel.CreateEventW(None, False, False, INSTANCE_NAME)
    error = ctypes.get_last_error()
    if not event:
        raise ctypes.WinError(error)
    try:
        if error == 183:  # ERROR_ALREADY_EXISTS
            if not minimized:
                kernel.SetEvent(event)
            return
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
        app = App(start_minimized=minimized)

        def check_reopen():
            if kernel.WaitForSingleObject(event, 0) == 0:
                app.show()
            app.root.after(250, check_reopen)

        check_reopen()
        app.run()
    finally:
        kernel.CloseHandle(event)


if __name__ == "__main__":
    main()
