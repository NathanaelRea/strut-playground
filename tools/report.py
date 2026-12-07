"""PDF reports: one per example (compare.py) and one combined (run_all.py)."""

from __future__ import annotations

import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

PAGE = (8.5, 11)  # US letter, portrait
LINES_PER_PAGE = 56


def text_pages(pdf: PdfPages, title: str, lines: list[str], subtitle: str = "") -> None:
    """Write monospace text, as printed in the terminal, over as many pages as needed."""
    wrapped = []
    for line in "\n".join(lines).splitlines():
        wrapped += textwrap.wrap(line, 95, subsequent_indent="      ") or [""]
    chunks = [
        wrapped[i : i + LINES_PER_PAGE] for i in range(0, len(wrapped), LINES_PER_PAGE)
    ]
    for i, chunk in enumerate(chunks or [[]]):
        fig = plt.figure(figsize=PAGE)
        heading = title if i == 0 else f"{title} (continued)"
        fig.text(0.06, 0.95, heading, fontsize=15, weight="bold", va="top")
        if subtitle and i == 0:
            fig.text(0.06, 0.92, subtitle, fontsize=9, color="#555", va="top")
        fig.text(0.06, 0.89, "\n".join(chunk), family="monospace", fontsize=8, va="top")
        pdf.savefig(fig)
        plt.close(fig)


def run_info() -> str:
    """Date, engine versions and CPU, for the cover page."""
    import datetime
    import platform
    from importlib.metadata import version

    cpu = platform.processor() or platform.machine()
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                cpu = line.split(":", 1)[1].strip()
                break
    except OSError:
        pass
    return (
        f"{datetime.date.today():%Y-%m-%d}   ·   OpenSees 3.8.0 / OpenSeesPy "
        f"{version('openseespy')}   vs   Strut {version('strut-fea')}   ·   {cpu}"
    )


def table_page(
    pdf: PdfPages, title: str, head: list[str], rows: list[list[str]], notes: list[str]
):
    fig = plt.figure(figsize=PAGE)
    fig.text(0.06, 0.95, title, fontsize=18, weight="bold", va="top")
    fig.text(0.06, 0.915, run_info(), fontsize=8, color="#555", va="top")
    ax = fig.add_axes([0.04, 0.3, 0.92, 0.6])
    ax.axis("off")
    table = ax.table(cellText=rows, colLabels=head, loc="upper center", cellLoc="left")
    table.auto_set_font_size(False)
    table.set_fontsize(8)
    table.auto_set_column_width(list(range(len(head))))
    table.scale(1, 1.5)
    for (r, _), cell in table.get_celld().items():
        cell.set_edgecolor("#ccc")
        if r == 0:
            cell.set_text_props(weight="bold")
            cell.set_facecolor("#eef2f8")
    fig.text(0.06, 0.26, "\n".join(notes), fontsize=8, va="top", color="#333")
    pdf.savefig(fig)
    plt.close(fig)


def combine(
    dest: Path, cover: Path, sections: list[tuple[str, list[tuple[str, Path]]]]
):
    """Join the cover and each example's report.pdf, with a bookmark per section and example."""
    from pypdf import PdfReader, PdfWriter

    writer = PdfWriter()
    writer.append(PdfReader(cover))
    writer.add_outline_item("Summary", 0)
    for section, items in sections:
        parent = None
        for name, path in items:
            start = len(writer.pages)
            writer.append(PdfReader(path))
            if parent is None:
                parent = writer.add_outline_item(section, start)
            writer.add_outline_item(name, start, parent=parent)
    writer.page_mode = "/UseOutlines"  # open with the bookmarks panel showing
    with dest.open("wb") as f:
        writer.write(f)


def page_count(path: Path) -> int:
    from pypdf import PdfReader

    return len(PdfReader(path).pages)
