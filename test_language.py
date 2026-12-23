"""Run on Windows with an interactive desktop. Uses an isolated profile."""
import json
import tempfile
from pathlib import Path
from unittest.mock import patch

import lyrics_app as app


def close_test_window(window):
    for callback in window.root.tk.call("after", "info"):
        window.root.after_cancel(callback)
    window.root.destroy()


def select(window, index):
    window.language_picker.current(index)
    window.language_picker.event_generate("<<ComboboxSelected>>")
    window.root.update()


def test_language():
    with tempfile.TemporaryDirectory() as tmp, patch.object(app, 'CFG_DIR', tmp), \
            patch.object(app, 'CFG_FILE', str(Path(tmp, 'config.json'))), \
            patch.object(app.pystray.Icon, 'run_detached'), \
            patch.object(app.pystray.Icon, 'update_menu'):
        with patch.object(app, "Worker") as worker, patch.object(app.messagebox, "showerror") as error:
            fresh = app.App(start_minimized=True)
            try:
                assert fresh.cid_var.get() == ""
                assert [(name.get(), url.get()) for name, url in fresh.btn_vars] == [
                    ("GitHub", "https://github.com/ANGCET/LyricsStatus"), ("", "")]
                error.assert_not_called()
                fresh.start()
                worker.assert_not_called()
                error.assert_called_once()
                assert fresh.book.index("current") == 1
            finally:
                close_test_window(fresh)
        Path(app.CFG_FILE).write_text('{"display":"lyric","offset":2}', encoding="utf8")
        w = app.App()
        try:
            w.root.geometry("480x535")
            w.book.select(1)
            w.root.update()
            assert w.language_picker.get() == "Tiếng Việt"
            w.filter_var.set("mochy, test")
            w.state.update(playing=True, title="Cài đặt", line="Đang phát",
                           status="Đang hiển thị lên Discord", position=40, duration=80)
            with patch.object(w, "is_running", return_value=True):
                select(w, 1)
                assert w.btn["text"] == "Stop"
            assert w.status_var.get() == "Sharing on Discord"
            assert w.title_var.get() == "Cài đặt" and w.line_var.get() == "Đang phát"
            assert w.book.tab(1, "text") == "Settings" and w.book.index("current") == 1
            assert w.display_picker.current() == 1 and w.offset_var.get() == "2"
            assert w.filter_var.get() == "mochy, test"
            assert w.tray.menu.items[0].text == "Open window"
            cfg = json.loads(Path(app.CFG_FILE).read_text(encoding="utf8"))
            assert cfg["language"] == "en" and cfg["app_filter"] == "mochy"
            w.display_picker.current(0)
            select(w, 0)
            assert w.disp_var.get() == "Tên bài hát"
            assert w.tray.menu.items[1].text == "Bắt đầu / Dừng"
            select(w, 1)
            assert w.disp_var.get() == "Song title"
            w.apply_settings()
            assert app.load_cfg()["display"] == "title"
        finally:
            close_test_window(w)
        w = app.App()
        try:
            assert w.language_picker.get() == "English"
            assert w.btn["text"] == "Start" and w.disp_var.get() == "Song title"
            assert w.filter_var.get() == "mochy, test"
            w.cid_var.set("invalid")
            with patch.object(app.messagebox, "showerror") as error:
                w.start()
                assert 'numeric' in error.call_args.args[1]
        finally:
            close_test_window(w)
            app.set_language("vi")


if __name__ == "__main__":
    test_language()
    print("Language OK")
