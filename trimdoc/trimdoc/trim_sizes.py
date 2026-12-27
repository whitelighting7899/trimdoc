"""Common book trim sizes, in inches (width, height)."""

TRIM_SIZES = {
    "original": {"label": "Keep original size", "size": None},
    "5x8": {"label": '5" x 8" (novel)', "size": (5.0, 8.0)},
    "5.06x7.81": {"label": '5.06" x 7.81" (mass-market style)', "size": (5.06, 7.81)},
    "5.25x8": {"label": '5.25" x 8" (novel)', "size": (5.25, 8.0)},
    "5.5x8.5": {"label": '5.5" x 8.5" (digest)', "size": (5.5, 8.5)},
    "6x9": {"label": '6" x 9" (US trade, most popular)', "size": (6.0, 9.0)},
    "6.14x9.21": {"label": '6.14" x 9.21" (Royal)', "size": (6.14, 9.21)},
    "7x10": {"label": '7" x 10" (textbook / workbook)', "size": (7.0, 10.0)},
    "8x10": {"label": '8" x 10" (children / photo)', "size": (8.0, 10.0)},
    "8.5x11": {"label": '8.5" x 11" (US Letter)', "size": (8.5, 11.0)},
    "a5": {"label": "A5 (148 x 210 mm)", "size": (5.83, 8.27)},
    "a4": {"label": "A4 (210 x 297 mm)", "size": (8.27, 11.69)},
    "custom": {"label": "Custom size...", "size": None},
}

MIN_INCHES = 2.0
MAX_INCHES = 24.0


def resolve(trim: str, custom_w: float | None = None, custom_h: float | None = None):
    """Return (width, height) in inches, or None to keep the document's size."""
    if trim not in TRIM_SIZES:
        raise ValueError(f"Unknown trim size: {trim}")
    if trim == "custom":
        if custom_w is None or custom_h is None:
            raise ValueError("Custom size needs both a width and a height.")
        for v in (custom_w, custom_h):
            if not MIN_INCHES <= v <= MAX_INCHES:
                raise ValueError(f"Custom sizes must be between {MIN_INCHES} and {MAX_INCHES} inches.")
        return (custom_w, custom_h)
    return TRIM_SIZES[trim]["size"]
