from pathlib import Path
import os
import sys
import traceback

root = Path(__file__).resolve().parent
os.chdir(root)
sys.path.insert(0, str(root))
try:
    from src.gui import main
    raise SystemExit(main())
except Exception:
    with (root / "wildfire_launcher_error.log").open("a", encoding="utf-8") as log:
        traceback.print_exc(file=log)
    import ctypes
    ctypes.windll.user32.MessageBoxW(
        0,
        "Wildfire Analysis could not start. Check wildfire_launcher_error.log.",
        "Wildfire Analysis",
        0x10,
    )
