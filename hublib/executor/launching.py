"""`hub loop run --launch` (docs/executor.md, section 9): at the stop, where work is owed by a doer that is not a person and the step has no launch that has
not ended, it writes the brief (if none), makes the launch request, asks the gate and, on `go`, starts the doer; then it STOPS. It never waits for a doer
and never takes back by itself: one start, and the lines of what was done. It uses the next time given for the brief and the launch together; with none
left it stops and says so.
"""

from .. import case as case_module, owed as owed_module, runner
from ..doers import brief as brief_module, cli as doers_cli
from ..text import safe_id, shown
from . import cli as executor_cli, request as request_module, run as run_module, store, table as table_module, view


def _line(text):
    return shown(text, 300)[0]


def _owed_by_executions(case, loop, commands):
    answer = runner.next_of(case, loop, commands)
    return [f"{owed_module.say(r)}: {r['count']} item(s)" for r in answer["owed"] if r["what"] == "executions"]


def after_stop(case, loop, commands, times, used, args, dry=False):
    """The lines of what `--launch` did at the stop (or would do, in a dry run)."""
    answer = runner.next_of(case, loop, commands)
    if answer["answer"] != "owed" or not answer.get("last") or not any(r["what"] in doers_cli.ASKED for r in answer["owed"]):
        return ["launch: the loop is not at a stop where a doer owes work: nothing is launched"]
    step = loop.by_id[answer["last"]]
    if request_module.person_step(step):
        return [f"launch: nothing to launch: the doer of {safe_id(step.id)} is a person; whoever holds the brief hands it over"]
    runs = [r for _, r in store.runs(case) if r["kind"] == "launch" and r["step"] == step.id]
    live = [r for r in runs if not store.ended(case, r)]
    if live:
        return [f"launch: {live[-1]['id']} by {_line(live[-1]['adapter']['name'])} is not known to have ended: nothing is started again, and nothing is asked of it"]
    if used >= len(times):
        return [f"launch: stopped: no time was given for the launch of {safe_id(step.id)}"]
    at = times[used]
    try:
        table = table_module.read(getattr(args, "adapters", None), getattr(args, "context", None))
        adapter = request_module.launcher(table, None, dry)
    except table_module.TableError as error:
        return [f"launch: the table of adapters cannot be used: {_line(error.problems[0])}"]
    except request_module.RequestError as error:
        return [f"launch: {_line(error.lines[0])}"]
    lines = []
    held = brief_module.briefs(case, step.id)
    if not held:
        if dry:
            return [f"launch: dry run: would write the brief for {step.id} at {at}, make the launch request through {adapter.name}, ask the gate and, on a go, call `start` once; nothing is started"]
        data, folder, notes = brief_module.make(case, loop, step.id, at, table=table)
        if data is None:
            return [f"launch: no brief was written: {_line(notes[0])}"]
        lines.append(f"brief written: {folder}")
        held = brief_module.briefs(case, step.id)
    brief_id = held[-1][1]["id"]
    try:
        request = _waiting_request(case, step.id, brief_id)
        if request is None:
            described = None if dry else executor_cli._described(table, adapter, case)[0]
            request, _ = request_module.launch_request(case, loop, step.id, adapter, getattr(args, "by", None), getattr(args, "as_role", None), at, described)
    except request_module.RequestError as error:
        return lines + [f"launch: {_line(error.lines[0])}"]
    if dry:
        answer_ = executor_cli.judge(case, request, type("A", (), {"made_at": at, "by": getattr(args, "by", None), "as_role": getattr(args, "as_role", None),
                                                                  "entry": getattr(args, "entry", None)})(), table)[0]
        return lines + [f"launch: dry run: request {request['id']}", *executor_cli.gate_lines(answer_), "nothing is started and nothing is written"]
    try:
        outcome = run_module.run(case, request, table, args, at)
    except run_module.RunError as error:
        return lines + [f"launch: {_line(error.lines[0])}"]
    lines += ["launch: " + _line(line) for line in outcome.lines]
    lines += _owed_by_executions(case, loop, commands)
    return lines


def _waiting_request(case, step_id, brief_id):
    """The newest launch request of the step made from this brief that no claim and no execution answers, or None: a request that waits is judged again, not
    made again."""
    done = {r["request"]["id"] for _, r in store.runs(case)} | set(store.claims(case))
    found = [r for _, r in store.requests(case) if r["kind"] == "launch" and r["step"] == step_id and r["brief"] and r["brief"]["id"] == brief_id
             and r["id"] not in done and r["adapter"]["describe_sha256"] is not None]
    return sorted(found, key=lambda r: (r["made_at"], r["id"]))[-1] if found else None
