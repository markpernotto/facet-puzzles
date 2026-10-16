"""SVG document helpers and PDF/PNG export. All units are millimetres."""

from __future__ import annotations

from pathlib import Path

LETTER_LANDSCAPE = (279.4, 215.9)

CUT_STYLE = 'fill="none" stroke="#ff0000" stroke-width="0.1"'      # cutter-friendly hairline
PRINT_STYLE = 'fill="none" stroke="#1a1a1a" stroke-width="0.35" stroke-linejoin="round"'


def svg_doc(width: float, height: float, body: str) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="{width}mm" height="{height}mm" viewBox="0 0 {width} {height}">\n'
        f"{body}\n</svg>\n"
    )


def footer(text: str, page_w: float, page_h: float) -> str:
    return (
        f'<text x="{page_w / 2:.1f}" y="{page_h - 4:.1f}" text-anchor="middle" '
        f'font-family="Helvetica, Arial, sans-serif" font-size="3" fill="#888">{text}</text>'
    )


def write_outputs(svg: str, stem: Path, pdf: bool = True, png: bool = False,
                  png_width: int = 1600) -> list[Path]:
    """Write <stem>.svg and optionally .pdf / .png. Returns paths written."""
    stem.parent.mkdir(parents=True, exist_ok=True)
    written = []
    svg_path = stem.with_suffix(".svg")
    svg_path.write_text(svg, encoding="utf-8")
    written.append(svg_path)
    if pdf or png:
        import cairosvg  # optional dependency, only needed for PDF/PNG

        if pdf:
            p = stem.with_suffix(".pdf")
            cairosvg.svg2pdf(bytestring=svg.encode(), write_to=str(p))
            written.append(p)
        if png:
            p = stem.with_suffix(".png")
            cairosvg.svg2png(bytestring=svg.encode(), write_to=str(p),
                             output_width=png_width, background_color="white")
            written.append(p)
    return written
