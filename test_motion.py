"""Exercise actual Tk transition frames without a media session or Discord."""
import time
from unittest.mock import patch

import lyrics_app as app


def test_motion():
    with patch.object(app.App, "make_tray"), patch.object(
        app, "load_cfg", return_value=dict(app.DEFAULT_CFG, language="en")
    ):
        w = app.App()
    root = w.root
    errors = []
    root.report_callback_exception = lambda *args: errors.append(args)

    def wait(condition):
        deadline = time.monotonic() + 2
        while not condition():
            root.update()
            assert time.monotonic() < deadline, "Stalled animation"
            time.sleep(.005)
        root.update()

    tabs, roll = w.book, w.lyrics

    def set_line(i, song="A"):
        w.state.update(playing=True, title=song, artist="Artist", duration=120,
                       before=str(i-1), line=str(i), after=str(i+1), line_id=i)
        w.render_state()

    try:
        root.update()
        tabs.select(0)
        wait(lambda: 0 < tabs.marker < 1)
        # Reverse a running transition, then interrupt with a third page.
        for i in (1, 2, 3, 2, 0):
            tabs.select(i)
            root.update()
        wait(lambda: tabs.motion.pending is None)
        assert tabs.marker == 0 and tabs.pages[0].winfo_x() == 0
        assert sum(p.winfo_ismapped() for p in tabs.pages) == 1
        set_line(1)
        wait(lambda: roll.motion.pending is None)
        set_line(2)
        assert roll.motion.pending is not None
        frames = []
        while roll.motion.pending is not None:
            root.update()
            frames.append([roll.coords(i)[1] for i in roll.find_all()
                           if roll.itemcget(i,"text") == "2"])
            time.sleep(.01)
        assert len(frames) > 2 and frames[0][0] > frames[-1][0]
        assert abs(frames[-1][0] - roll.winfo_height()/2) < 1
        set_line(2)
        assert roll.motion.pending is None
        set_line(1)
        wait(lambda: roll.motion.pending is None)
        set_line(8)
        set_line(3, "B")
        wait(lambda: roll.motion.pending is None)
        assert [roll.itemcget(i,"text") for i in roll.find_all()] == ["2", "3", "4"]
        set_line(4, "B")
        w.hide()
        wait(lambda: w.card.timer is None and roll.motion.pending is None)
        w.show()
        wait(lambda: w.card.timer is not None)
        assert not errors, errors
    finally:
        root.destroy()


if __name__ == "__main__":
    test_motion()
    print("Motion OK")
