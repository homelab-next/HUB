"""The brief for one agent: the page, and `brief.json` beside it is what a harness reads (docs/doers.md, section 2)."""

from . import page


def files(data):
    lead = "This page is for one agent. `brief.json` beside it holds the same content as data; the harness that reads it lives outside this hub."
    return {"brief.md": page.render(data, page.sections(data), lead)}
