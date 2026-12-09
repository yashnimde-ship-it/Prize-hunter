"""Markdown → PDF for the reports the pipeline writes.

The contract is "what you read on screen is what lands in the PDF": the whole
report, in order, with its markdown structure intact — headings, tables, fenced
code, lists, blockquotes and links. Nothing is summarised, truncated or
re-flowed into a different document shape.

xhtml2pdf renders a small, well-defined slice of CSS, so the stylesheet here is
deliberately plain rather than a port of the app's Tailwind theme; the goal is a
faithful *document*, printed in the same order and hierarchy as the tab shows.
"""
from __future__ import annotations

import html
import io
import os
import re

import markdown
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from xhtml2pdf import pisa

# Reports use →, ·, ⚠ and em dashes. Helvetica (reportlab's default) is
# latin-1 only and renders those as black boxes, so a Unicode TTF is
# registered when the platform has one.
_FONT_CANDIDATES = [
    ("ReportSans", ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf",
                    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]),
    ("ReportMono", ["C:/Windows/Fonts/consola.ttf", "C:/Windows/Fonts/cour.ttf",
                    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"]),
]
_BODY_FONT = "Helvetica"
_MONO_FONT = "Courier"
_FONT_PATHS: dict[str, str] = {}
_fonts_ready = False


def _register_fonts() -> None:
    """Register Unicode faces once; fall back to the built-ins if none exist."""
    global _BODY_FONT, _MONO_FONT, _fonts_ready
    if _fonts_ready:
        return
    _fonts_ready = True
    for name, paths in _FONT_CANDIDATES:
        for p in paths:
            if os.path.exists(p):
                try:
                    pdfmetrics.registerFont(TTFont(name, p))
                except Exception:                  # unreadable/odd TTF — keep default
                    continue
                _FONT_PATHS[name] = p
                if name == "ReportSans":
                    _BODY_FONT = name
                else:
                    _MONO_FONT = name
                break


# Even a Unicode TTF has gaps — Segoe UI has no U+2011 (non-breaking hyphen),
# which the reports do use, and a missing glyph prints as a black box. Anything
# the registered face cannot draw is swapped for a visually equivalent
# character it can, so the page reads exactly as the tab does.
_FALLBACKS = {
    "‑": "-",   "‐": "-",   "‒": "-",   "⁃": "-",
    "–": "-",   "—": "—",
    " ": " ",   " ": " ",   " ": " ",   " ": " ",
    "‘": "'",   "’": "'",   "“": '"',   "”": '"',
    "•": "*",   "·": "*",   "→": "->",  "⇒": "=>",
    "≤": "<=",  "≥": ">=",  "≈": "~",   "…": "...",
    "⚠": "(!)", "✅": "[ok]", "★": "*",  "☆": "*",
    "｜": "|",   "─": "-",   "│": "|",   "├": "+",
    "└": "+",   "┼": "+",
}


def _supported(ch: str) -> bool:
    """True if the body face has a glyph for `ch`.

    Only the body face is consulted, even for text inside `pre`. pisa resolves
    CSS font-family through its own registry rather than reportlab's, and the
    @font-face rule that would bridge the two copies the TTF to a temp path
    that fails to reopen on Windows — so code blocks are drawn in the body face
    in practice. Trusting the mono face here produced 209 black boxes across
    the report corpus; flattening the box-drawing to ASCII keeps the directory
    trees readable and the count at zero.
    """
    try:
        return ord(ch) in pdfmetrics.getFont(_BODY_FONT).face.charToGlyph
    except Exception:
        return ord(ch) < 128                        # built-in Type1: ASCII only


# Characters the cmap claims to cover but that still print as a box (Segoe UI
# maps U+2011 to a glyph that draws as .notdef). The cmap cannot be trusted for
# these, so they are normalised unconditionally to a character that looks the
# same in running text.
_FORCE = {
    "‑": "-",       # non-breaking hyphen
    "‐": "-",       # hyphen
    "‒": "-",       # figure dash
    " ": " ",       # narrow no-break space - draws as a box
    "​": "",        # zero-width space
    "‎": "",        # left-to-right mark
    "‏": "",        # right-to-left mark
    "﻿": "",        # BOM / zero-width no-break space        # zero-width space
}


def _drawable(text: str) -> str:
    """Replace characters the font cannot render, leaving everything else."""
    out = []
    for ch in text:
        if ch in _FORCE:
            out.append(_FORCE[ch])
        elif ord(ch) < 128 or _supported(ch):
            out.append(ch)
        else:
            out.append(_FALLBACKS.get(ch, "?"))
    return "".join(out)


_CSS = """
@page {{ size: A4; margin: 18mm 16mm 20mm 16mm;
         @frame footer {{ -pdf-frame-content: footer; bottom: 10mm;
                          margin-left: 16mm; margin-right: 16mm; height: 8mm; }} }}
body {{ font-family: "{body}"; font-size: 9.6pt; line-height: 1.45; color: #16181d; }}
h1 {{ font-size: 19pt; margin: 0 0 10pt 0; color: #0f1115; }}
h2 {{ font-size: 14pt; margin: 16pt 0 6pt 0; color: #0f1115;
      border-bottom: 0.7pt solid #c9ced6; padding-bottom: 3pt; }}
h3 {{ font-size: 11.5pt; margin: 12pt 0 4pt 0; color: #23262d; }}
h4, h5, h6 {{ font-size: 10pt; margin: 10pt 0 4pt 0; color: #33373f; }}
p {{ margin: 0 0 6pt 0; }}
ul, ol {{ margin: 0 0 6pt 14pt; }}
li {{ margin-bottom: 2.5pt; }}
a {{ color: #1a4fd6; text-decoration: none; }}
code {{ font-family: "{mono}"; font-size: 8.8pt; background: #f0f2f5; color: #b1263f; }}
pre {{ font-family: "{mono}"; font-size: 8.4pt; background: #f6f7f9;
       border: 0.6pt solid #dce0e6; padding: 6pt; margin: 0 0 8pt 0; line-height: 1.35; }}
pre code {{ background: transparent; color: #16181d; }}
blockquote {{ margin: 0 0 8pt 0; padding: 4pt 8pt; border-left: 2.2pt solid #b9c0cb;
              background: #f7f8fa; color: #3d424b; }}
table {{ width: 100%; border-collapse: collapse; margin: 0 0 9pt 0; font-size: 8.8pt; }}
th {{ background: #eef0f4; border: 0.6pt solid #c9ced6; padding: 2.5pt; text-align: left;
      font-weight: bold; }}
td {{ border: 0.6pt solid #d6dae1; padding: 2.5pt; vertical-align: top; }}
hr {{ border: none; border-top: 0.6pt solid #c9ced6; margin: 10pt 0; }}
.ph-head {{ border-bottom: 1.2pt solid #16181d; padding-bottom: 6pt; margin-bottom: 12pt; }}
.ph-title {{ font-size: 15pt; font-weight: bold; }}
.ph-meta {{ font-size: 8pt; color: #666c77; margin-top: 3pt; }}
.ph-foot {{ font-size: 7.5pt; color: #8a909b; text-align: center; }}
"""


def _shell(title: str, meta: str, body_html: str) -> str:
    css = _CSS.format(body=_BODY_FONT, mono=_MONO_FONT)
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{css}</style></head>
<body>
<div id="footer" class="ph-foot">PrizeHunter — page <pdf:pagenumber> of <pdf:pagecount></div>
<div class="ph-head">
  <div class="ph-title">{html.escape(title)}</div>
  <div class="ph-meta">{html.escape(meta)}</div>
</div>
{body_html}
</body></html>"""


_CELL = re.compile(r"(<(?:td|th)[^>]*>)(.*?)(</(?:td|th)>)", re.DOTALL)

# A long unbreakable token (a bare URL) can force its table column wider than
# the page and squeeze the rest to zero. Splitting it on zero-width spaces fixes
# the layout, but Segoe UI draws U+200B as a black box - so this is held back as
# a repair for the rare table that genuinely will not fit, rather than applied
# up front where it speckled every URL in every report.
_ZWSP = "​"
_LONG_TOKEN = re.compile(r"\S{45,}")


def _softbreak(m: "re.Match[str]") -> str:
    tok = m.group(0)
    return _ZWSP.join(tok[i:i + 20] for i in range(0, len(tok), 20))


def _relax_wide_cells(html_src: str, split_long: bool = False) -> str:
    """Keep table cells layout-safe.

    An empty cell - the blank first column of a continuation row - measures
    zero wide, and reportlab raises once padding is subtracted from that. A
    no-break space gives it a positive width and shows nothing.
    """
    def cell(m: "re.Match[str]") -> str:
        open_tag, inner, close = m.group(1), m.group(2), m.group(3)
        if not inner.strip():
            return open_tag + " " + close
        if split_long:
            inner = _LONG_TOKEN.sub(_softbreak, inner)
        return open_tag + inner + close

    return _CELL.sub(cell, html_src)


def _render(body: str, title: str, meta: str) -> bytes:
    buf = io.BytesIO()
    result = pisa.CreatePDF(src=io.StringIO(_shell(title, meta, body)),
                            dest=buf, encoding="utf-8")
    if result.err:
        raise RuntimeError(f"PDF generation failed ({result.err} error(s))")
    return buf.getvalue()


def markdown_to_pdf(md_text: str, title: str, meta: str = "") -> bytes:
    """Render one report's markdown to PDF bytes, content and order preserved."""
    _register_fonts()
    body = markdown.markdown(
        _drawable(md_text),
        extensions=["tables", "fenced_code", "sane_lists", "nl2br", "attr_list"],
        output_format="html5",
    )
    try:
        return _render(_relax_wide_cells(body), title, meta)
    except Exception:
        # Some table would not fit. Retry with long tokens broken up: a few
        # visible artefacts in one cell beat handing the user no PDF at all.
        return _render(_relax_wide_cells(body, split_long=True), title, meta)
