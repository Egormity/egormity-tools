"""A non-disappearing, draggable caption window independent of microphone dictation."""
import json
import os
import signal
import subprocess
import threading
from collections import deque

os.environ["GDK_BACKEND"] = "x11"
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk, Pango

from config import DATA, LANGUAGES, PACKAGE, preferences, save_preferences, worker_environment


class Captions(Gtk.Window):
    def __init__(self):
        super().__init__(title="Live Captions")
        self.set_wmclass("live-captions", "LiveCaptions")
        self.set_default_size(850, 180)
        self.set_decorated(False)
        self.set_keep_above(True)
        self.set_focus_on_map(False)
        self.set_skip_taskbar_hint(False)
        self.set_type_hint(Gdk.WindowTypeHint.UTILITY)
        self.stick()
        self.worker = None
        self.closed = False
        self.history = deque(maxlen=3)
        self.partial = ""
        self.connect("delete-event", self.close_app)
        self.connect("destroy", lambda *_: Gtk.main_quit())
        self.connect("key-press-event", self.on_key)

        provider = Gtk.CssProvider()
        provider.load_from_data(b"""
            window { background: #171b23; color: #f3f5fa; border: 1px solid #465165; border-radius: 12px; }
            label { color: #f3f5fa; }
            #status { color: #aebbd0; font-size: 12px; }
            button, combobox button { background: #293140; color: #e9eef7; border: 0; box-shadow: none; }
            button:hover { background: #39475b; }
        """)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        root.set_border_width(16)
        self.add(root)
        header = Gtk.Box(spacing=10)
        root.pack_start(header, False, False, 0)
        drag = Gtk.EventBox()
        drag.set_visible_window(False)
        drag.add(Gtk.Label(label="Live Captions", xalign=0))
        drag.connect("button-press-event", self.drag_window)
        header.pack_start(drag, True, True, 0)
        self.language = Gtk.ComboBoxText()
        for code, label in LANGUAGES.items():
            self.language.append(code, label)
        self.language.set_active_id(preferences()["language"])
        self.language.connect("changed", self.change_language)
        header.pack_start(self.language, False, False, 0)
        close = Gtk.Button(label="×")
        close.set_tooltip_text("Turn captions off · Super+Alt+C")
        close.connect("clicked", self.close_app)
        header.pack_start(close, False, False, 0)
        self.text = Gtk.Label(label="Loading speech model…", xalign=0, yalign=0)
        self.text.set_line_wrap(True)
        self.text.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        self.text.set_ellipsize(Pango.EllipsizeMode.START)
        self.text.set_lines(3)
        self.text.set_max_width_chars(60)
        self.text.modify_font(Pango.FontDescription(f"Sans {preferences()['font_size']}"))
        root.pack_start(self.text, True, True, 0)
        self.status = Gtk.Label(label="Super+Alt+C to toggle · Drag the title to move", xalign=0)
        self.status.set_name("status")
        root.pack_start(self.status, False, False, 0)
        self.show_all()
        monitor = self.get_display().get_monitor_at_window(self.get_window())
        area = monitor.get_workarea()
        width, height = self.get_size()
        self.move(area.x + max(0, (area.width - width) // 2), area.y + max(0, area.height - height - 24))
        self.connect("size-allocate", self.keep_on_screen)
        self.start_worker()

    def keep_on_screen(self, _, allocation):
        monitor = self.get_display().get_monitor_at_window(self.get_window())
        area = monitor.get_workarea()
        x, y = self.get_position()
        if y + allocation.height > area.y + area.height - 16:
            self.move(x, max(area.y, area.y + area.height - allocation.height - 16))

    def start_worker(self):
        self.stop_worker()
        self.worker = subprocess.Popen(
            [str(DATA / "venv/bin/python"), str(PACKAGE / "worker.py")],
            env=worker_environment(), stdout=subprocess.PIPE, text=True, bufsize=1)
        threading.Thread(target=self.read_events, args=(self.worker,), daemon=True).start()

    def read_events(self, process):
        for line in process.stdout:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            GLib.idle_add(self.handle_event, process, event)
        process.wait()
        GLib.idle_add(self.worker_finished, process)

    def handle_event(self, process, event):
        if self.closed or process is not self.worker:
            return False
        kind = event["type"]
        if kind == "caption":
            text = event["text"].strip()
            if event["final"]:
                if text and (not self.history or text != self.history[-1]):
                    self.history.append(text)
                self.partial = ""
            else:
                self.partial = text
            visible = " ".join([*self.history, self.partial]).strip()
            if visible:
                self.text.set_text(visible[-330:])
        elif kind == "status":
            self.status.set_text(event["text"] + " · Super+Alt+C to turn off")
        elif kind == "ready":
            self.text.set_text("Play something to see captions here.")
        elif kind == "error":
            self.text.set_text("Captions could not start")
            self.status.set_text(event["text"][:200])
        return False

    def worker_finished(self, process):
        if not self.closed and process is self.worker and process.returncode:
            self.status.set_text("Recognition stopped. Toggle captions off and on to retry.")
        return False

    def stop_worker(self):
        process, self.worker = self.worker, None
        if process is not None and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()

    def change_language(self, combo):
        save_preferences({"language": combo.get_active_id()})
        self.history.clear()
        self.partial = ""
        self.text.set_text("Loading speech model…")
        self.start_worker()

    def drag_window(self, _, event):
        if event.button == 1:
            self.begin_move_drag(event.button, int(event.x_root), int(event.y_root), event.time)
        return True

    def on_key(self, _, event):
        if event.keyval == Gdk.KEY_Escape:
            self.close_app()

    def close_app(self, *_):
        if not self.closed:
            self.closed = True
            self.stop_worker()
            self.destroy()
        return True


if __name__ == "__main__":
    app = Captions()
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, app.close_app)
    Gtk.main()
