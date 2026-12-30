"""Offline actual-window repaint benchmark. Same driver on base and candidate.

One measured update per geometry step, in both width/height directions;
three repeats per language and workload, using real Tk Pencere.
No searches, browser activity, Google API or user data.
"""
import argparse
import json
import importlib
import math
from pathlib import Path
import platform
import statistics
import sys
import time
import tkinter as tk
from tkinter import ttk
from unittest.mock import patch


def percentile(samples, fraction):
    return sorted(samples)[math.ceil(len(samples)*fraction)-1]


def layout_snapshot(root):
    out = {}
    def visit(parent):
        for child in parent.winfo_children():
            if child.winfo_ismapped():
                out[str(child)] = [child.winfo_reqwidth(), child.winfo_reqheight(),
                                   child.winfo_x(), child.winfo_y(),
                                   child.winfo_width(), child.winfo_height()]
                visit(child)
    visit(root)
    return out


def run(checkout, steps, repeats):
    sys.path.insert(0, str(checkout))
    app = importlib.import_module("local_radar_gui")
    # The base compact subtitle clipped when CI substituted a Linux
    # font for Segoe UI. Compare exactly the same shorter headline
    # on both revisions to isolate image tiling. The separate full
    # application tests validate candidate text without this fixture.
    app.METINLER["tr"]["alt_baslik"] = "Google Haritalar: tarama · puanlama · rehber"
    app.METINLER["en"]["alt_baslik"] = "Google Maps: scanning · scoring · guides"
    windows = [(780 + round(576*i/(steps-1)), 740 + round(144*i/(steps-1)))
               for i in range(steps)]
    windows += windows[-2::-1]
    results = {}
    for language in ("tr", "en"):
        app.dil_ayarla(language)
        for workload in ("idle", "1000-log-lines"):
            samples = []
            layouts = {}
            for repeat in range(repeats):
                root = tk.Tk()
                root.maxsize(2400, 1600)
                root.report_callback_exception = lambda *args: (_ for _ in ()).throw(
                    RuntimeError("Tk callback failed", args))
                try:
                    with patch.object(app.Pencere, "ayarlari_yukle"), \
                         patch.object(app.Pencere, "_openpyxl_acilis_uyarisi"), \
                         patch("socket.create_connection", side_effect=AssertionError("Network forbidden")), \
                         patch("webbrowser.open", side_effect=AssertionError("Browser forbidden")):
                        instance = app.Pencere(root)
                        root.update()
                        assert ttk.Style(root).theme_use() == "LocalRadarLight"
                        if workload != "idle":
                            for i in range(1000):
                                instance.yaz(f"[{i+1}/1000] Synthetic district search, long fictional progress line for wrapping.")
                        root.update()
                        # Warmup and verify the requested dimensions really applied.
                        for w, h in [windows[0], windows[len(windows)//2], windows[0]]:
                            root.geometry(f"{w}x{h}")
                            root.update()
                            assert (root.winfo_width(), root.winfo_height()) == (w, h)
                        for w, h in windows:
                            started = time.perf_counter_ns()
                            root.geometry(f"{w}x{h}")
                            root.update()
                            # WM/expose events can land after the first update.
                            root.update_idletasks()
                            elapsed = (time.perf_counter_ns() - started) / 1e6
                            assert (root.winfo_width(), root.winfo_height()) == (w, h)
                            samples.append(elapsed)
                        if repeat == 0:
                            for w,h in [windows[0], windows[len(windows)//2]]:
                                root.geometry(f"{w}x{h}")
                                root.update()
                                layouts[f"{w}x{h}"] = layout_snapshot(root)
                        if workload != "idle":
                            assert "[1000/1000]" in instance.gunluk.get("1.0","end")
                finally:
                    for aid in root.tk.call("after", "info"):
                        root.after_cancel(aid)
                    root.destroy()
            results[f"{language}-{workload}"] = {
                "count":len(samples), "median_ms":statistics.median(samples),
                "p95_ms":percentile(samples,.95),"max_ms":max(samples),
                "layout":layouts,
                "samples_ms":samples,
            }
            print(f"{language}-{workload}: {len(samples)} measured steps, "
                  f"median {statistics.median(samples):.3f} ms, "
                  f"p95 {percentile(samples,.95):.3f} ms", flush=True)
    return {"python":platform.python_version(), "os":platform.platform(),
            "tk":tk.TkVersion, "cases":results}


def compare(base, candidate):
    old = json.loads(base.read_text())
    new = json.loads(candidate.read_text())
    assert old["cases"].keys() == new["cases"].keys()
    for name, a in old["cases"].items():
        b = new["cases"][name]
        assert a["count"] == b["count"]
        assert a["layout"] == b["layout"], f"Native widget geometry changed for {name}"
        print(f"{name}: {a['count']} steps; median {a['median_ms']:.3f} -> {b['median_ms']:.3f} ms; "
              f"p95 {a['p95_ms']:.3f} -> {b['p95_ms']:.3f} ms; "
              f"max {a['max_ms']:.3f} -> {b['max_ms']:.3f} ms")
    # Timing is informational: runners are shared. Do not gate on a noisy
    # absolute threshold; a release decision still needs the observed values.
    print("All native widget sizes/positions match base exactly.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkout", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--compare", type=Path, nargs=2)
    parser.add_argument("--steps", type=int, default=37, help="Distinct widths, expanded and compressed")
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    if args.compare:
        compare(*(p.resolve() for p in args.compare))
    else:
        out = args.output.resolve()
        if args.steps < 2 or args.repeats < 1:
            parser.error("--steps >= 2 and --repeats >= 1 required")
        data = run(args.checkout.resolve(), args.steps, args.repeats)
        out.write_text(json.dumps(data, indent=2))
        print(json.dumps({k:{m:v for m,v in val.items() if m not in {"layout", "samples_ms"}}
                          for k,val in data["cases"].items()}, indent=2))
