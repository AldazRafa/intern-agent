"""Build a one-column text PDF that pypdf can read back.

Two-column layout is intentionally not supported.
"""

from __future__ import annotations

from pathlib import Path


def write_text_pdf(path: str | Path, lines: list[str]) -> None:
    Path(path).write_bytes(text_pdf(lines))


def write_blank_pdf(path: str | Path) -> None:
    """A page with no text layer, the stand-in for a scan."""
    drawing = b"50 50 m 200 50 l 200 200 l 50 200 l h S"
    Path(path).write_bytes(_pdf(drawing, font=False))


def text_pdf(lines: list[str]) -> bytes:
    commands = ["BT", "/F1 11 Tf"]
    y = 740
    for line in lines:
        escaped = (
            line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        )
        commands.append(f"1 0 0 1 72 {y} Tm ({escaped}) Tj")
        y -= 16
    commands.append("ET")
    return _pdf("\n".join(commands).encode("ascii"), font=True)


def _pdf(stream: bytes, *, font: bool) -> bytes:
    if font:
        resources = b"/Resources << /Font << /F1 5 0 R >> >> "
        font_obj = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"
    else:
        resources = b""
        font_obj = b"<< >>"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Count 1 /Kids [3 0 R] >>",
        (
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            + resources
            + b"/Contents 4 0 R >>"
        ),
        f"<< /Length {len(stream)} >>\nstream\n".encode("ascii") + stream + b"\nendstream",
        font_obj,
    ]
    header = b"%PDF-1.4\n"
    body = b""
    offsets = [0]
    cursor = len(header)
    for number, obj in enumerate(objects, start=1):
        offsets.append(cursor)
        piece = f"{number} 0 obj\n".encode("ascii") + obj + b"\nendobj\n"
        body += piece
        cursor += len(piece)
    xref = [f"xref\n0 {len(objects) + 1}\n", "0000000000 65535 f \n"]
    xref.extend(f"{offset:010d} 00000 n \n" for offset in offsets[1:])
    trailer = (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{cursor}\n%%EOF\n"
    )
    return header + body + "".join(xref).encode("ascii") + trailer.encode("ascii")
