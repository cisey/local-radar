"""Local Radar's compact desktop theme, shared visual geometry with Metrivue.

Only presentation changes: image-backed ttk surfaces retain native widgets and
bindings. The clam fallback stays usable without image elements. No dependencies.
"""
import tkinter as tk
from tkinter import ttk

PALETTE = dict(
    bg="#f4f0e7", surface="#fbf8f2", text="#1b211f", muted="#4f5c56",
    border="#d2ccbf", accent="#0f6b7a", selected="#d9ece9",
    selected_text="#164e50", disabled="#64716a", good="#1f6b44",
    good_hover="#185735", good_pressed="#10452b", bad="#9f2f27",
    bad_hover="#84261f", bad_pressed="#6b1d18", warn="#8a5a1f",
    primary="#0f6b7a", primary_hover="#0d5865", primary_pressed="#084650",
    log="#1b2623", log_text="#f0f3ee",
)

# Match Metrivue's 24-pixel image, nine-pixel radius and ten-pixel stretch border.
def rounded_rows(size=24, radius=9, *, height=None):
    height = size if height is None else height
    spans = []
    for y in range(height):
        distance = max(radius - y - 0.5, y - (height - radius - 0.5), 0)
        inset = max(0, round(radius - max(0, radius * radius - distance * distance) ** 0.5))
        spans.append((inset, size - inset))
    return spans


def _rounded_image(root, fill, border, width=24, height=24):
    image = tk.PhotoImage(master=root, width=width, height=height)
    spans = rounded_rows(width, height=height)
    for y, (left, right) in enumerate(spans):
        image.put(border, to=(left, y, right, y + 1))
        if 0 < y < height - 1:
            il = max(left + 1, spans[y - 1][0], spans[y + 1][0])
            ir = min(right - 1, spans[y - 1][1], spans[y + 1][1])
            if ir > il:
                image.put(fill, to=(il, y, ir, y + 1))
    return image


def _modern_theme(root, style, p):
    name = "LocalRadarLight"
    if "clam" not in style.theme_names():
        return
    owner = root._root()
    if name in style.theme_names():
        if getattr(owner, "_local_radar_theme_ready", False):
            style.theme_use(name)
        else:
            style.theme_use("clam")
        return
    keep = owner._local_radar_theme_images = []
    style.theme_create(name, parent="clam")
    style.theme_use(name)

    def surface(element, default, states=(), padding=2, width=96, height=40):
        # Tk's 9-slice image element repeatedly redraws the interior
        # tile. Give it a wide, flat centre rather than a 4x4 tile.
        # -width/-height preserve the original 24px requested size,
        # independently of the image dimensions.
        def img(colors):
            value = _rounded_image(owner, *colors, width=width, height=height)
            keep.append(value)
            return value
        style.element_create(element, "image", img(default),
                             *((state, img(colors)) for state, colors in states),
                             border=10, padding=padding, sticky="nsew",
                             width=24, height=24)

    def button_layout(element):
        # Native TButton label, padding and class bindings are retained;
        # the rounded surface itself exposes the focus state.
        return [(element, {"sticky": "nsew", "children": [
            ("Button.padding", {"sticky": "nsew", "children": [
                ("Button.label", {"sticky": "nsew"})]})]})]

    surface("LR.Button", (p["surface"], p["border"]), [
        ("disabled", (p["bg"], p["border"])),
        ("pressed", (p["selected"], p["accent"])),
        ("focus", (p["surface"], p["accent"])),
        ("active", (p["selected"], p["border"]))])
    for label, role in (("Primary", "primary"), ("Start", "good"), ("Stop", "bad")):
        chosen = p[role]
        surface("LR." + label, (chosen, chosen), [
            ("disabled", (p["bg"], p["border"])),
            ("pressed", (p[role + "_pressed"], p[role + "_pressed"])),
            ("focus", (chosen, p["text"])),
            ("active", (p[role + "_hover"], p[role + "_hover"]))])
        style.layout(label + ".TButton", button_layout("LR." + label))
    surface("LR.Offline", (p["selected"], p["border"]), [
        ("disabled", (p["bg"], p["border"])),
        ("pressed", (p["selected"], p["accent"])),
        ("focus", (p["selected"], p["accent"])),
        ("active", (p["surface"], p["accent"]))])
    style.layout("Offline.TButton", button_layout("LR.Offline"))
    # Larger flat tile for the much larger card surfaces. Border,
    # corners, colours and requested widget geometry are unchanged.
    surface("LR.Card", (p["surface"], p["border"]), padding=1,
            width=128, height=64)
    surface("LR.Field", (p["surface"], p["border"]), [
        ("disabled", (p["bg"], p["border"])),
        ("focus", (p["surface"], p["accent"]))])
    style.layout("TButton", button_layout("LR.Button"))
    style.layout("TLabelframe", [("LR.Card", {"sticky": "nsew"})])
    style.layout("TEntry", [("LR.Field", {"sticky": "nsew", "children": [
        ("Entry.padding", {"sticky": "nsew", "children": [
            ("Entry.textarea", {"sticky": "nsew"})]})]})])
    style.layout("TCombobox", [("LR.Field", {"sticky": "nsew", "children": [
        ("Combobox.downarrow", {"side": "right", "sticky": "ns"}),
        ("Combobox.padding", {"sticky": "nsew", "children": [
            ("Combobox.textarea", {"sticky": "nsew"})]})]})])
    owner._local_radar_theme_ready = True


def apply_palette(root):
    p = PALETTE
    style = ttk.Style(root)
    try:
        _modern_theme(root, style, p)
    except (tk.TclError, AttributeError):
        # Only presentation fallback; never replace control classes or commands.
        if "clam" in style.theme_names():
            style.theme_use("clam")
    root.configure(bg=p["bg"])
    style.configure(".", background=p["bg"], foreground=p["text"],
                    font=("Segoe UI", 9), bordercolor=p["border"],
                    lightcolor=p["border"], darkcolor=p["border"],
                    focuscolor=p["accent"], troughcolor=p["bg"], relief="flat")
    style.configure("TFrame", background=p["bg"])
    style.configure("Card.TFrame", background=p["surface"])
    style.configure("TLabel", background=p["bg"], foreground=p["text"])
    style.configure("Card.TLabel", background=p["surface"], foreground=p["text"], font=("Segoe UI", 9, "bold"))
    style.configure("Hint.TLabel", background=p["surface"], foreground=p["muted"], font=("Segoe UI", 8))
    style.configure("Header.TLabel", background=p["bg"], foreground=p["accent"], font=("Segoe UI", 17, "bold"))
    style.configure("SubHeader.TLabel", background=p["bg"], foreground=p["muted"])
    style.configure("Status.TLabel", background=p["bg"], foreground=p["text"], font=("Segoe UI", 9, "bold"))
    style.configure("TLabelframe", background=p["surface"], bordercolor=p["border"], relief="solid", borderwidth=1)
    style.configure("TLabelframe.Label", background=p["surface"], foreground=p["accent"], font=("Segoe UI", 10, "bold"))
    for name, color in (("Scope", p["warn"]), ("Options", p["good"]), ("Output", p["primary"])):
        style.configure(name + ".TLabelframe.Label", background=p["surface"], foreground=color, font=("Segoe UI", 10, "bold"))
    for name in ("TCheckbutton", "TRadiobutton", "Card.TCheckbutton"):
        bg = p["surface"] if name.startswith("Card.") else p["bg"]
        style.configure(name, background=bg, foreground=p["text"], indicatorbackground=p["surface"], indicatorforeground=p["accent"])
        style.map(name, background=[("active", bg)], foreground=[("disabled", p["disabled"])],
                  indicatorbackground=[("disabled", p["bg"]), ("selected", p["selected"]), ("!selected", p["surface"])],
                  indicatorforeground=[("disabled", p["disabled"]), ("!disabled", p["accent"])])
    for name, color in (("Food", p["warn"]), ("Attraction", p["good"]), ("Lodging", p["primary"])):
        style.configure(name + ".Card.TCheckbutton", foreground=color, font=("Segoe UI", 9, "bold"))
    for name in ("TEntry", "TCombobox", "TSpinbox"):
        style.configure(name, fieldbackground=p["surface"], foreground=p["text"],
                        insertcolor=p["text"], bordercolor=p["border"],
                        padding=(5, 2), insertwidth=2, selectbackground=p["selected"],
                        selectforeground=p["selected_text"], arrowcolor=p["muted"], arrowsize=11)
        style.map(name, fieldbackground=[("readonly", p["surface"]), ("disabled", p["bg"])],
                  foreground=[("disabled", p["disabled"]), ("readonly", p["text"])],
                  bordercolor=[("focus", p["accent"])])
    style.configure("TButton", background=p["surface"], foreground=p["text"],
                    font=("Segoe UI", 9, "bold"), padding=(7, 4))
    style.map("TButton", background=[("active", p["selected"]), ("disabled", p["bg"])],
              foreground=[("disabled", p["disabled"]), ("active", p["selected_text"])])
    modern = style.theme_use() == "LocalRadarLight"
    style.configure("Offline.TButton", background=p["bg"], foreground=p["selected_text"],
                    font=("Segoe UI", 9, "bold"), padding=(8, 4))
    style.map("Offline.TButton", foreground=[("disabled", p["disabled"]), ("!disabled", p["selected_text"])],
              background=[("active", p["bg"] if modern else p["selected"])])
    for name, role in (("Start", "good"), ("Stop", "bad"), ("Primary", "primary")):
        style.configure(name + ".TButton", foreground="#ffffff", background=p["bg"] if modern else p[role],
                        font=("Segoe UI", 9, "bold"), padding=(12, 4))
        style.map(name + ".TButton", background=[("disabled", p["bg"]), ("active", p["bg"] if modern else p[role+"_hover"])],
                  foreground=[("disabled", p["disabled"]), ("!disabled", "#ffffff")])
    style.configure("Horizontal.TProgressbar", troughcolor=p["border"], background=p["accent"],
                    bordercolor=p["border"], lightcolor=p["accent"], darkcolor=p["accent"], thickness=6)
    style.configure("Treeview", background=p["surface"], fieldbackground=p["surface"],
                    foreground=p["text"], borderwidth=0, rowheight=24)
    style.map("Treeview", background=[("selected", p["selected"])], foreground=[("selected", p["selected_text"])])
    style.configure("Treeview.Heading", background=p["bg"], foreground=p["muted"],
                    relief="flat", padding=(6, 4), font=("Segoe UI", 9, "bold"))
    style.map("Treeview.Heading", background=[("active", p["selected"])])
    for orient in ("Vertical", "Horizontal"):
        style.configure(orient + ".TScrollbar", background=p["border"], troughcolor=p["bg"],
                        borderwidth=0, arrowsize=11, relief="flat")
    root.option_add("*TCombobox*Listbox.background", p["surface"])
    root.option_add("*TCombobox*Listbox.foreground", p["text"])
    root.option_add("*TCombobox*Listbox.selectBackground", p["selected"])
    root.option_add("*TCombobox*Listbox.selectForeground", p["selected_text"])
