"""Small invented phase-document data for the tests."""
import copy

from hublib import phasedoc

H1, H2, H3 = "1" * 64, "2" * 64, "3" * 64


def data(**over):
    base = {
        "library": "notes", "version": "0.1.0", "case": "C-1", "made_at": "2026-12-08T10:00:00Z",
        "headline": "Four notes, one waiting for a person.",
        "built_from": [{"name": "owner.txt", "kind": "text", "sha256": H1},
                       {"name": "proposals", "kind": "folder", "sha256": H2, "members": 3}],
        "revised_from": None,
        "items": [
            phasedoc.new_item("NOTE-001", "note", "Check the weekly figures.", rests_on=[{"input": H1, "id": "ln-aaaaaaaaaaaa"}]),
            phasedoc.new_item("NOTE-002", "note", "Ask the owner of the figures.", recommended=True, because="the figures differ"),
            phasedoc.new_item("NOTE-003", "note", "Retire the old report.", state="proposed"),
            phasedoc.new_item("TASK-001", "task", "Do the first thing.", detail="routine"),
        ],
        "assumptions": [{"id": "A-1", "text": "The figures are weekly.", "stands_in_for": "the period"}],
        "gaps": [{"id": "G-1", "text": "No owner is named.", "closes": "name an owner", "for": "person"},
                 {"id": "G-2", "text": "No source list.", "closes": "hand in the list", "for": "hub"}],
        "changes": [], "proposed": [], "asked": [], "answers": [],
        "read": [{"kind": "lesson", "input": H3, "id": "LRN-0001", "done": "nothing", "changed": False}],
        "unused": [{"name": "junk.bin", "why": "not text", "fault": True}],
        "suggested_timing": [{"text": "weekly, on a Monday", "label": "suggestion"}],
    }
    base.update(over)
    return copy.deepcopy(base)


def made(**over):
    return phasedoc.make(data(**over))
