"""Amazon KDP paperback rules: margins, page limits, spine and cover sizes.

Numbers come from KDP's published paperback guidelines. If KDP changes them,
this is the only file that needs updating.
"""

# Minimum inside (spine-side) margin, by page count: (max pages, inches).
INSIDE_MARGINS = [(150, 0.375), (300, 0.5), (500, 0.625), (700, 0.75), (828, 0.875)]
MIN_OUTSIDE_MARGIN = 0.25  # top, bottom and outside, for books without bleed
MIN_PAGES = 24
MIN_PAGES_SPINE_TEXT = 79  # KDP won't print text on thinner spines
SPINE_TEXT_CLEARANCE = 0.0625  # keep spine text this far from each fold
BLEED = 0.125

# Paper thickness per page, in inches, and the most pages KDP prints on it.
PAPER = {
    "white": {"label": "Black & white, white paper", "per_page": 0.002252, "max_pages": 828},
    "cream": {"label": "Black & white, cream paper", "per_page": 0.0025, "max_pages": 776},
    "color": {"label": "Standard color", "per_page": 0.002252, "max_pages": 600},
    "premium": {"label": "Premium color", "per_page": 0.002347, "max_pages": 828},
}

# Trim sizes KDP prints as paperbacks (width, height in inches).
TRIM_SIZES = {
    (5.0, 8.0), (5.06, 7.81), (5.25, 8.0), (5.5, 8.5), (6.0, 9.0), (6.14, 9.21),
    (6.69, 9.61), (7.0, 10.0), (7.44, 9.69), (7.5, 9.25), (8.0, 10.0), (8.25, 6.0),
    (8.25, 8.25), (8.5, 8.5), (8.5, 11.0), (8.27, 11.69),
}


def _paper(paper: str) -> dict:
    if paper not in PAPER:
        raise ValueError(f"Unknown paper type: {paper}")
    return PAPER[paper]


def inside_margin(pages: int) -> float:
    """The smallest inside margin KDP allows for this many pages."""
    for max_pages, margin in INSIDE_MARGINS:
        if pages <= max_pages:
            return margin
    return INSIDE_MARGINS[-1][1]


def spine_width(pages: int, paper: str = "white") -> float:
    return pages * _paper(paper)["per_page"]


def cover_size(trim: tuple[float, float], pages: int, paper: str = "white") -> dict:
    """Full wraparound cover size (back + spine + front, with bleed), in inches."""
    w, h = trim
    spine = spine_width(pages, paper)
    return {
        "width": round(BLEED + w + spine + w + BLEED, 3),
        "height": round(BLEED + h + BLEED, 3),
        "spine": round(spine, 3),
        "spine_text": pages >= MIN_PAGES_SPINE_TEXT,
        "spine_text_width": round(max(0.0, spine - 2 * SPINE_TEXT_CLEARANCE), 3),
        "bleed": BLEED,
        "trim": [w, h],
        "pages": pages,
        "paper": paper,
    }


def check(trim: tuple[float, float] | None, pages: int, margin: float, paper: str = "white") -> list[str]:
    """Plain-English problems KDP would reject or warn about. Empty list = good to go."""
    problems = []
    if trim is None:
        problems.append("Pick a trim size. KDP needs every page to be the same set size.")
    elif (round(trim[0], 2), round(trim[1], 2)) not in TRIM_SIZES:
        problems.append(f'{trim[0]}" x {trim[1]}" isn\'t a standard KDP paperback size.')
    if pages < MIN_PAGES:
        problems.append(f"KDP paperbacks need at least {MIN_PAGES} pages; this has {pages}.")
    max_pages = _paper(paper)["max_pages"]
    if pages > max_pages:
        problems.append(f"{_paper(paper)['label']} allows at most {max_pages} pages; this has {pages}.")
    if margin < MIN_OUTSIDE_MARGIN:
        problems.append(f'Margins must be at least {MIN_OUTSIDE_MARGIN}" (yours are {margin}").')
    return problems
