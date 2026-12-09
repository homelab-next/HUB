"""The brief for a person: one page and the blank forms (docs/doers.md, section 2)."""

from . import page


def files(data):
    """{relative name: text} this shape adds to the folder: the page."""
    lead = "This page is for a person at a desk. Nothing here starts you or asks anything of you but the work below."
    return {"brief.md": page.render(data, page.sections(data), lead)}
