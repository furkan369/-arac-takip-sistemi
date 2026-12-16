"""Sunucu paketi"""
import os
import sys
from pathlib import Path

# OpenCV (cv2) ortam keşfi
def _cv2_gecerli_mi() -> bool:
    try:
        import cv2  # noqa: F401
        if hasattr(cv2, "IMREAD_COLOR"):
            return True
        sys.modules.pop("cv2", None)
        return False
    except ImportError:
        sys.modules.pop("cv2", None)
        return False


if not _cv2_gecerli_mi():
    gecici = Path(os.environ.get("LOCALAPPDATA", "")) / "Temp"
    if gecici.is_dir():
        for aday in sorted(gecici.glob("vibeuyg-preview-*/cv"), reverse=True):
            if aday.is_dir():
                aday_str = str(aday)
                sys.path.insert(0, aday_str)
                if _cv2_gecerli_mi():
                    break
                if aday_str in sys.path:
                    sys.path.remove(aday_str)

