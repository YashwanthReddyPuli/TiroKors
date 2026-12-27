"""Single-column selectable PDF text. No HTML, images or external resources."""

import io

from app.documents.schemas import StructuredResume, TailoredClaim


def render_pdf_bytes(
    resume: StructuredResume, tailored_claims: list[TailoredClaim] | None = None
) -> bytes:
    import cairocffi as cairo

    data = io.BytesIO()
    page = cairo.PDFSurface(data, 595, 842)
    ctx = cairo.Context(page)
    y = 44

    def write(value, size=10, bold=False, keep=False):
        nonlocal y
        ctx.select_font_face(
            "DejaVu Sans",
            cairo.FONT_SLANT_NORMAL,
            cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL,
        )
        ctx.set_font_size(size)
        for raw in value.replace("\x00", "").splitlines():
            part = raw.strip()
            while part:
                end = min(256, len(part))
                if ctx.text_extents(part[:end])[4] > 505:
                    lo, hi = 1, end
                    while lo < hi:
                        mid = (lo + hi + 1) // 2
                        if ctx.text_extents(part[:mid])[4] <= 505:
                            lo = mid
                        else:
                            hi = mid - 1
                    end = max(0, part.rfind(" ", 0, lo + 1)) or lo
                if y + size + (22 if keep else 0) > 800:
                    ctx.show_page()
                    y = 44
                y += size
                ctx.move_to(45, y)
                ctx.show_text(part[:end])
                y += 5
                part = part[end:].lstrip()
    write(resume.candidate_name or "", 16, True)
    write(" | ".join(x for x in (resume.email, resume.phone, resume.location) if x), 9)
    for heading, entries, bullet in (
        ("Summary", [resume.summary] if resume.summary else [], False),
        ("Tailored Highlights", [c.text for c in tailored_claims or []], True),
        ("Skills", [", ".join(resume.skills)] if resume.skills else [], False),
        ("Experience", resume.experience, True),
        ("Projects", resume.projects, True),
        ("Education", resume.education, True),
    ):
        if entries:
            y += 7
            write(heading, 11, True, keep=True)
            for entry in entries:
                write(("• " if bullet else "") + entry)
    page.finish()
    return data.getvalue()
