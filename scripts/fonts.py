"""Select a complete local font family; fonts are never downloaded."""

import os

from matplotlib import font_manager as fm


def family():
    available = {font.name for font in fm.fontManager.ttflist}
    selected = os.environ.get("ONEBYTE_FONT")
    for f in (
        [selected]
        if selected
        else ["Times New Roman", "Liberation Serif", "DejaVu Serif"]
    ):
        if f in available:
            print("Figure font:", f)
            return f
    raise ValueError("Install the requested font or unset ONEBYTE_FONT.")


FAMILY = family()
