"""Windows desktop launcher. Double-click this file after installing dependencies."""
from contextlib import redirect_stderr, redirect_stdout
import os
from pathlib import Path
import runpy
import sys
import traceback


def show_error(message):
    try:
        from tkinter import messagebox
        messagebox.showerror("Local Radar", message)
    except Exception:
        # A missing Tk installation cannot display a Tk error dialog.
        pass


def main():
    root = Path(__file__).resolve().parent
    log_path = root / "output" / "launcher.log"
    try:
        os.chdir(root)
        log_path.parent.mkdir(exist_ok=True)
        with log_path.open("a", encoding="utf-8", buffering=1) as log:
            with redirect_stdout(log), redirect_stderr(log):
                try:
                    gui = root / "local_radar_gui.py"
                    if not gui.is_file():
                        raise FileNotFoundError(gui)
                    if sys.argv[1:] == ["--self-check"]:
                        print("Local Radar window launcher: OK", flush=True)
                        return 0
                    runpy.run_path(str(gui), run_name="__main__")
                    return 0
                except Exception:
                    traceback.print_exc()
                    show_error(
                        "Local Radar could not start. Check output/launcher.log "
                        "or run.bat for details."
                    )
                    return 1
    except OSError:
        show_error("Local Radar cannot open its local log. Check folder permissions or run.bat.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
