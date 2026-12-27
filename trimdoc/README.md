# TrimDoc

Convert your manuscripts between formats and set your book's trim size. Your files
stay on your computer the whole time: nothing gets uploaded.

Made for authors, editors and anyone else who works with documents all day,
especially if you self-publish on Amazon KDP.

## What it does

- **Convert files:** PDF, Word (.docx/.doc), OpenDocument (.odt), RTF, plain text, Markdown and HTML
  → Word, PDF, ODT, EPUB or plain text
- **Set the trim size:** 5×8, 5.25×8, 5.5×8.5, 6×9, 7×10, 8×10, 8.5×11, A5, A4, or a custom size
- **Set margins and a gutter** for print books (turning on a gutter also turns on mirrored margins)
- Images that end up too big for the new page get shrunk to fit
- **KDP print-ready mode:** counts your pages, sets the inside margin KDP requires for that
  page count, and warns you about anything KDP would reject (wrong size, too few pages, tiny margins)
- **Cover size calculator:** exact full-cover size, spine width and pixel size for your cover
  designer, based on trim size, page count and paper type

## Install

You need [Python 3.10+](https://www.python.org/downloads/). For PDF, ODT and EPUB output,
also install the free [LibreOffice](https://www.libreoffice.org/download/).
PDF → Word works without it.

```bash
pip install trimdoc     # once it's published on PyPI
trimdoc
```

TrimDoc opens in your browser at `http://127.0.0.1:5170`. Press Ctrl+C in the terminal to quit.

## Development

```bash
git clone https://github.com/whitelighting7899/trimdoc.git
cd trimdoc
uv sync
uv run trimdoc
uv run pytest
```

## Known limits

- Converting a PDF to Word is a best guess at the layout. Simple manuscripts come out
  well; complex layouts with columns or lots of graphics may need cleanup.
- Scanned PDFs (pictures of pages) have no text to pull out, so they need OCR first.
- If you change the trim size of a PDF, it goes through Word, so the text reflows.
- Page counts come from LibreOffice and may differ from Word by a page or two. Always check
  KDP's own previewer before you publish.

## Feedback

Found a bug or want a feature? [Open an issue](https://github.com/whitelighting7899/trimdoc/issues).

## License

AGPL-3.0-or-later. TrimDoc uses PyMuPDF (through pdf2docx), which is AGPL-licensed, so
TrimDoc is too. Selling it is fine, but you have to share the source code with the people you sell it to.
