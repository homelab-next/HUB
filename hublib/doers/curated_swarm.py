"""The brief for a curated group: the page, with the member roles the loadout names (docs/doers.md, section 2). The hub does not split the work."""

from . import page


def files(data):
    group = ("The group hands back ONE set of records, each `by` whoever did it. The hub does not split the work between the members: "
             "that is the group's own business.")
    extra = [("The group", [*page.members(data), group])]
    lead = "This page is for a curated group. `brief.json` beside it holds the same content as data."
    return {"brief.md": page.render(data, page.sections(data, extra), lead)}
