import os

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.progressbar import ProgressBar
from kivy.uix.scrollview import ScrollView
from kivy.utils import escape_markup

from engine import Engine

BG = (0.08, 0.07, 0.11, 1)
TEXT = (0.91, 0.89, 0.84, 1)
GOLD = (0.90, 0.75, 0.35, 1)
BTN = (0.27, 0.22, 0.43, 1)
BTN_OFF = (0.20, 0.19, 0.24, 1)
BTN_TEXT_OFF = (0.55, 0.54, 0.60, 1)
EXTS = (".png", ".jpg", ".jpeg", ".webp")


class RPGApp(App):
    title = "Aboba RPG"

    def build(self):
        Window.clearcolor = BG
        self.base = os.path.dirname(os.path.abspath(__file__))
        save = os.path.join(self.user_data_dir, "save.json")
        self.engine = Engine(self.base, save)
        self.root_box = BoxLayout(orientation="vertical",
                                  padding=dp(6), spacing=dp(6))
        self.refresh()
        return self.root_box

    def on_pause(self):
        return True

    # ---------- картинки ----------
    def find_image(self, name):
        stem = os.path.splitext(name)[0]
        for ext in EXTS:
            path = os.path.join(self.base, "images", stem + ext)
            if os.path.exists(path):
                return path
        return None

    def make_image(self, name):
        path = self.find_image(name)
        if path:
            return Image(source=path, fit_mode="cover", size_hint_y=0.26)
        lbl = Label(text=f"[ картинка: images/{name} ]", size_hint_y=0.26,
                    color=(0.67, 0.65, 0.70, 1), font_size=sp(12))
        with lbl.canvas.before:
            Color(0.18, 0.17, 0.26, 1)
            rect = Rectangle(pos=lbl.pos, size=lbl.size)
        lbl.bind(pos=lambda i, p: setattr(rect, "pos", p),
                 size=lambda i, s: setattr(rect, "size", s))
        return lbl

    # ---------- виджеты ----------
    def make_label(self, text, size, color, markup=False):
        lbl = Label(text=text, font_size=size, color=color, markup=markup,
                    halign="left", valign="top", size_hint_y=None)
        lbl.bind(width=lambda i, w: setattr(i, "text_size", (w, None)))
        lbl.bind(texture_size=lambda i, s: setattr(i, "height", s[1] + dp(8)))
        return lbl

    def make_button(self, entry):
        active = entry["enabled"] and not entry["locked"]
        btn = Button(text=entry["label"], font_size=sp(15),
                     size_hint_y=None, height=dp(52),
                     halign="left", valign="middle",
                     background_normal="", background_down="",
                     background_disabled_normal="",
                     background_color=BTN if active else BTN_OFF,
                     color=TEXT if active else BTN_TEXT_OFF,
                     disabled_color=BTN_TEXT_OFF,
                     disabled=not entry["enabled"])
        btn.bind(width=lambda b, w: setattr(b, "text_size", (w - dp(20), None)))
        btn.bind(texture_size=lambda b, s: setattr(b, "height", max(dp(52), s[1] + dp(22))))
        btn.bind(on_release=lambda b, e=entry: self.act(e))
        return btn

    def act(self, entry):
        if entry["action"]:
            entry["action"]()
        self.refresh()

    # ---------- экран ----------
    def refresh(self):
        v = self.engine.view()
        root = self.root_box
        root.clear_widgets()

        root.add_widget(self.make_image(v["image"]))

        if v["enemy"]:
            name, hp, max_hp = v["enemy"]
            root.add_widget(Label(text=f"{name}  {hp}/{max_hp}", font_size=sp(13),
                                  color=TEXT, size_hint_y=None, height=dp(20)))
            root.add_widget(ProgressBar(max=max_hp, value=hp,
                                        size_hint_y=None, height=dp(10)))

        if v["stats"]:
            st = Label(text=v["stats"], font_size=sp(11), color=GOLD,
                       halign="left", valign="middle",
                       size_hint_y=None, height=dp(48))
            st.bind(width=lambda i, w: setattr(i, "text_size", (w, None)))
            root.add_widget(st)

        parts = []
        if v["title"]:
            parts.append(f"[b][color=e6bf59]{escape_markup(v['title'])}[/color][/b]")
            parts.append("")
        parts += [escape_markup(line) for line in v["lines"]]
        text_lbl = self.make_label("\n".join(parts), sp(15), TEXT, markup=True)
        text_sv = ScrollView(size_hint_y=0.30, do_scroll_x=False)
        text_sv.add_widget(text_lbl)
        root.add_widget(text_sv)
        if v["tail"]:
            Clock.schedule_once(lambda dt: setattr(text_sv, "scroll_y", 0), 0.05)

        grid = GridLayout(cols=v["cols"], spacing=dp(6),
                          size_hint_y=None)
        grid.bind(minimum_height=grid.setter("height"))
        for entry in v["entries"]:
            grid.add_widget(self.make_button(entry))
        btn_sv = ScrollView(size_hint_y=0.44, do_scroll_x=False)
        btn_sv.add_widget(grid)
        root.add_widget(btn_sv)


if __name__ == "__main__":
    RPGApp().run()
