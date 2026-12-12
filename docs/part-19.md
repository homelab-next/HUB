# Part 19: proof that a person decided

**Approved by the owner, 2026-12-10, with every recommendation of the owner questions as written.** Built in the order of the build steps.

Date: 2026-12-10. **Built in steps 1 to 6 (see the choices at the end).** It answers question 1 of `docs/executor.md`, section 12: what must exist before
a real adapter may be listed in the hub's table of adapters. Every name of a key, a person, an adapter, a scheme and a tool below is invented or
generic.

It changes nothing in part 17, in the spine (`phasedoc.py`, `records.py`, `inputs.py`, `registry.py`; `records.counts` and `records.delegation` are
called as they are) or in any sibling library. It adds four records of the hub's own, one file outside the case (the register of public keys), one
kind of adapter (`verify`), one key of the table (`stand_in`), three `hub exec` commands and one folder of the case (`records/proofs/`).

In one paragraph: **a record marked as a person's counts for an execution on a real adapter only when a signature over that exact record, made by a
key registered to that person, is filed beside it and the hub's verifier says it holds at the moment of the run.** Everywhere else a `person:` stays
what it is today: a stated claim.

## 1. The threat

Today `by = "person:owner"` is eleven typed characters. The gate's E5a passes any well-formed decision that carries them.

**Who can write a `person:` record today**

| # | Who | How | What it gets today |
|---|---|---|---|
| T1 | a model whose account can write the case folder | writes a `phase-decision/1` into `records/decisions/`, or calls `hub case add CASE decisions FILE` | a go for any request, whatever the list, the level, the loop's mode and LOADOUT say (two-person excepted, and that falls to two typed names) |
| T2 | the same model | writes a `hub-actions/1` with `issued_by = "person:owner"` or a `hub-level/1` with `set_by = "person:owner"` into `records/authority/` | every delegate's go it wants, with no decision marked as a person's at all. **This is the quieter road and a design that proves only decisions leaves it open** |
| T3 | the same model | writes a review (`phase-decision/1` about an execution) by `person:owner` | the brake of section 7 of the executor never closes |
| T4 | a doer, through the folder it hands back | puts a decision, a list or a level record marked `person:` into `back/` | whatever `hub doer back` files from a form is then read like T1 to T3 |
| T5 | anyone holding a copy of the case | edits the copy, or runs a go the person really gave a second time in the copy | as T1 to T3 in the copy; and a true go run twice |
| T6 | a model whose account can write the table of adapters or the hub's code | lists another program, or changes what the gate does | everything. No record can stop this |
| T7 | a model whose account can run the real adapter's program, or read its credential | calls it without the hub | everything that adapter can do. The hub is not in the path |

**What each option stops** (yes; no; `part`: see the note)

| Option | T1 | T2 | T3 | T4 | T5 forged | T5 run twice | T6 | T7 |
|---|---|---|---|---|---|---|---|---|
| A. signature over the record, by a key only the person holds, checked against a register outside the case | yes | yes (if lists, levels and reviews are signed too) | yes | yes | yes | no | no | part: only if the adapter checks the signature itself |
| B. the person confirms through a separate channel | yes | part: one confirmation per record, so lists and levels need it too | part | yes | yes | part: the channel can say "already used" | no | no |
| C. only the owner's account can write `records/decisions/` and `records/authority/` | yes | yes | yes | yes | **no**: a copy belongs to whoever copied it | no | no | no |
| D. git-signed commits of the folders | yes | yes | yes | yes | part: the copy carries the history; a forged commit is unsigned | no | no | no |
| A + C on the register only (recommended) | yes | yes | yes | yes | yes | no | **yes** for the table and the register; no for the hub's code | part, as A |

No option stops T7, and none stops T6 for the hub's own code. Section 6 says so again.

## 2. The options compared

### What Python's standard library can verify, exactly

**It has no function that verifies an asymmetric signature. None.** Not RSA, not DSA, not ECDSA, not Ed25519, not any other.

- `hashlib` gives hashes (SHA-2, SHA-3, BLAKE2) and key derivation. `hmac` gives a keyed hash. `secrets` gives random numbers.
- `hmac` is symmetric: whoever can check a tag can make one. The hub would have to hold the secret, so the model that runs the hub would hold it.
  It proves nothing here.
- `ssl` checks signatures inside a TLS handshake and inside a certificate chain. It offers no call that checks a signature over bytes the caller
  chooses. Using a handshake as a signature checker would need a connection, which the hub does not make.
- What CAN be written by hand with the standard library alone, because it needs only whole-number arithmetic and a hash:
  (a) RSA PKCS#1 v1.5 verification (`pow(s, e, n)`, then compare with the encoded hash built afresh): about 30 lines;
  (b) Ed25519 verification as RFC 8032 gives it: about 100 lines;
  (c) a hash-based one-time signature (Lamport or Winternitz) on `hashlib`: about 40 lines, but a key signs ONE record, so the person would keep a
  stock of keys and a count of which are used.
  Each of these is cryptography written in this repository, not provided by Python. Verification handles only public values, so timing leaks do not
  matter; a mistake that accepts a malformed signature does, and has happened to careful people with (a).

So the honest choice is between hand-written verification inside the core, and a verifier that lives outside the core as an adapter. This design
takes the adapter (question 1 asks the owner).

### The table

| | A. signature, verifier as an adapter | A'. signature, verifier hand-written in the core | B. separate channel | C. owner-only write to the case folders | D. git-signed commits |
|---|---|---|---|---|---|
| What proves the person | a key only the person holds | the same | an answer on a channel only the person reads | the account that wrote the file | a key, through git |
| Needs outside the standard library | a signature tool, behind an adapter | nothing | a message service, behind an adapter | nothing (`os.stat`) | git and its signature tool, behind an adapter |
| Network inside the hub | no | no | no, but the adapter needs it and must WAIT for a person; the hub never waits | no | no |
| Binds the proof to one exact record | yes, by its hash | yes | yes, if the hash is what is confirmed | no: it says who could write, not what was meant | no: a commit covers a tree; which file the signer meant is inferred |
| Survives a copy of the case | yes | yes | no: the confirmation lives in the service | **no**: ownership is not in the bytes | only with the whole history |
| The hub itself must write the folder | no | no | no | **yes, and that breaks it**: the hub files delegates' decisions and its notices into the same folders, so the hub's account must write there | the hub would have to commit, or leave its own files unsigned |
| Replay | the recorded answer, byte for byte; and the signature can be asked again at any time, with the same answer | computed again, no adapter | the recorded answer only; it cannot be asked again | nothing to replay: `stat` is not a record | needs the repository, not the case alone |
| What is trusted | the table, the register, the verifier's program, the hub's code | the register, the hub's code, the hand-written arithmetic | the adapter, the service, the person's device | the operating system's accounts | git, the commit discipline |
| Spine | unchanged | unchanged | unchanged | unchanged | unchanged |
| Cost to the person per go | one signing command (a passphrase; a touch with a hardware key) | the same | one reply | none | a signed commit |

### Recommended: A, with C for the register only

- **Signature over the record (A), verifier as an adapter outside the core, public keys in a register outside the case.** It is the only option that
  binds one person to one exact record, travels with a copy, replays, and needs no wait. It covers T1 to T5 (forged).
- **Owner-only write (C), applied to the three small things that never change during a case and that the hub never writes:** the table of adapters, the
  register of keys and the verifier's program. The hub checks this itself with the standard library and refuses a real adapter where the account it
  runs as could change any of them. This closes T6 for the table and the register. Applied there, C has none of its faults: nothing copies those
  files with a case and the hub never writes them.
- **Not B now.** It needs a network service and a wait. It is a good SECOND proof for a two-person gate later; the proof record below has room for
  it (`scheme`), and nothing here has to change to add it.
- **Not D.** It proves a tree, not a decision, and a case is not required to be a repository.
- **Not A' now.** See question 1.

## 3. The records

### 3.1 The statement: the bytes a person signs

The hub builds it; nobody else does. It is text, ASCII, lines ended by one line feed, exactly these six lines:

    hub-statement/1
    purpose: hub-go
    principal: person:owner
    key: KEY-0001
    record: phase-decision/1 DEC-0042 CASE-ID
    sha256: 5f0c...(64 digits)

- `record` and `sha256` are the schema, the `id`, the case's id (round 3: for every kind of record, a decision too) and the hash of the record signed. A proof made in one case therefore holds in no other, and a proven list or level copied into another case is not proven there. That hash is the one the gate already names for it (`{id, sha256}` in
  `hub-exec/1`). For a decision about a request that hash covers `by`, `decision`, `made_at` and `about.item_sha256`, and the request's hash covers
  the case's `id`, the adapter, the action and its `params`. So a signature cannot be moved to another request, another case id or another answer.
- A record with no `id` cannot be signed. (`phase-decision/1` always has one.)
- `hub exec statement CASE RECORD-ID --key KEY-ID [--keys FILE]` prints it, and prints above it, for the person to read, what the record says in one
  line each (whose, accept or reject, which request, which adapter, which action, the `params`). Those lines are not signed: the hash is.

Four kinds of record can be signed, and no other: a `phase-decision/1` about a request, a `phase-decision/1` about an execution (a review), a
`hub-actions/1`, a `hub-level/1`.

### 3.2 `hub-proof/1`: the proof, in the case

`records/proofs/<id>.json`, written once. A proof is data. It is trusted for nothing: it either verifies or it does not.

| Key | Meaning |
|---|---|
| `schema` | `hub-proof/1` |
| `id` | `prf-` and the first twelve digits of `sha256` |
| `about` | `{schema, id, sha256}` of the record signed |
| `principal` | the `person:` the signer claims to be; must equal the record's `by`, `issued_by` or `set_by` |
| `key` | the id of a key in the register, one plain token |
| `scheme` | one plain token of at most 40 characters: the kind of signature, handed to the verifier as `--scheme`. The one scheme the hub knows is **`ssh-sig`** (an SSH-format signature, as `ssh-keygen -Y sign` makes); a key of another scheme is set aside as `the verifier does not declare the scheme` |
| `signature` | either one printable line of at most 8192 characters (a proof filed so stays readable), or the armoured file `ssh-keygen -Y sign` writes, kept byte for byte: printable ASCII, at most 8192 characters, a first line `-----BEGIN SSH SIGNATURE-----`, a last line `-----END SSH SIGNATURE-----` and a line feed after it. `hub exec proof --signature FILE` takes either; it checks the form and nothing of the signature |
| `form` | `armoured` where `signature` is the armoured file, and absent for one line; stated so, and read as a fault where it disagrees with the signature. It is inside `sha256` |
| `made_at` | the time given when it was filed. Stated; read by nothing |
| `sha256` | the SHA-256 of the canonical JSON of every key above except `id` |

Any other key, or one missing: not whole, listed, not used. Several proofs may name one record; one that holds is enough.

### 3.3 `hub-keys/1`: the register of public keys, outside the case

One TOML file: `--keys FILE`, else `hub/keys.toml` in the private overlay beside the table of adapters, else there is none and no proof can hold.
It is never in a case, never in a brief, never in this repository, and the hub never writes it. It holds public keys only.

    schema = "hub-keys/1"

    [[key]]
    id = "KEY-0001"                  # one plain token, at most 60 characters, none twice
    principal = "person:owner"       # must be a person
    scheme = "ssh-sig"               # the one scheme this key signs with
    public = "one printable line"    # at most 4096 characters; handed to the verifier as it stands
    revoked = false                  # optional; true: this key proves nothing from now on
    note = "added 2026-12-10"        # optional, one line; read by nothing

At most 50 keys. Any other key, table or shape: exit 2 and no proof holds. Its hash (the bytes of the file) is `keys_sha256`.

- **Register.** The person makes a key pair with a tool of their own, away from the hub, and adds a `[[key]]` with the public half, using the account
  that owns the file. `hub exec keys [--keys FILE]` reads the register and prints each key (id, principal, scheme, the first twelve digits of the
  hash of `public`, in use or revoked) and whether the account running the hub could write the file. No hub command adds a key.
- **Rotate.** Add the new key. Sign again, with the new key, whatever must stay in force (the list in force, the newest level record): a new proof
  about the same record. Then mark the old key `revoked = true`.
- **Revoke.** Set `revoked = true`. From the next call, no proof by that key holds, for any record of any date. A key is not half trusted by date:
  whoever holds a stolen key can write any `made_at` they like, so a date in the register would promise something nothing can check. The entry stays
  in the file so that a page can say `revoked` and not `unknown`.
- **No date is read.** There is no expiry. A key proves until a person revokes it (the owner's rule: no enforced deadlines).
- **What a revocation does not undo.** An execution that already ran stays run, and its replay stays identical (section 5). `hub exec proofs CASE
  --ask` names every past execution that rested on a key since revoked, for a person to look at.

### 3.4 The verifier: an adapter of a new kind

    [verify.sig-check]                       # at most one
    command = ["python3", "-m", "sigcheck_adapter"]
    seconds = 30

It is run as every adapter is (argument list, no shell, `stdin` closed, time limit, 64 KiB) but with a FIXED environment: `PATH=/usr/bin:/bin`, `PYTHONDONTWRITEBYTECODE=1`, `LC_ALL=C`, `TZ=UTC`, `HOME` the folder it runs in, no `PYTHONPATH` and no other variable of the hub's environment. The command names its program and its script by absolute paths (`["/usr/bin/python3", "/opt/vouch/bin/vouch"]`): `python3` alone, `-m module` or a relative script is refused. Two verbs:

| Verb, as called | Must do | Answer |
|---|---|---|
| `describe --json` | change nothing | **`hub-verifier/1`**: `schema`; `name` (the table's name); `version` (one line, at most 60); `kind` (`verify`); `contract` (the whole number 1); `schemes` (exactly `["ssh-sig"]`: a verifier whose `describe` names another scheme is refused, as not usable, with the reason `is [ssh-sig]: the one scheme the hub hands a verifier is ssh-sig, and a verifier that names another is refused`); `verbs` (`["describe", "verify"]`). Any other key, or one missing: not usable. Its hash is `describe_sha256` |
| `verify --statement FILE --signature FILE --public FILE --scheme WORD --json` | change nothing; open no connection; answer from the three files alone | **`hub-verify-answer/1`**: `schema`; `verb` (`verify`); `ok` (true or false); `state` (`holds`, `does not hold`, `failed`); `note` (one line of at most 200 characters, or `""`). Any other key, one missing, another word, too much printed, or no answer in time: **not usable, and read as `does not hold`** |

- Each call has its own folder (round 3): the hub makes a fresh `tempfile.mkdtemp` folder (mode 0700) under `<store>/work/<case id>/verify/` and writes into it
  `statement` (built by the hub from the record, never taken from the proof), `signature` (from the proof) and `public` (from the register, never from the case).
  After the call the hub reads the three files again and hashes what is there: if any byte changed, or a file was added, removed or replaced by a link, the answer is
  `does not hold` (`the files handed to the verifier were changed while it ran`). `hub-verify/1` keeps the hashes as read AFTER the call. The hub removes exactly the folder it made.
- `hub-adapter/1` and `hub-adapter-answer/1` are not changed. A verifier is not a launcher, an action adapter or a notifier and gets no request.
- Only `holds` with `ok: true` and exit 0 counts. Everything else is `does not hold`, with the reason in one line.

### 3.5 `hub-verify/1`: what the verifier was asked at a run

`exec/verified/<exe id>.json`, written once, in the same step that writes the execution record, for every run on a real adapter. It is the kept
answer that replay rests on (as `exec/answers/` is for an adapter).

| Key | Meaning |
|---|---|
| `schema` | `hub-verify/1` |
| `id` | `vfy-` and the twelve digits of the execution's id |
| `case`, `made_at` | the case's `id`; the time given to the run |
| `exec`, `request` | the execution's id; `{id, sha256}` of the request |
| `adapter_is` | `real` |
| `verifier` | `{name, version, describe_sha256}` |
| `keys_sha256` | the hash of the register read |
| `register` | `owner-only`, or the one-line reason it was not (then the run was refused and no such record exists; the key is here for `--dry-run` output and for `hub exec proofs`) |
| `asked` | each `{record: {schema, id, sha256}, role, proof, key, principal, scheme, statement_sha256, signature_sha256, public_sha256, exit, state, note}`: one row per verifier call, in the order of `record.id` then `proof`. `role` is `decision`, `list` or `level`. `state` is `holds` or `does not hold` |
| `not_asked` | each `{record, proof, why}` for a proof the hub set aside without a call: `the key is not in the register`, `the key is revoked`, `the key is registered to another person`, `the scheme is not the key's`, `the verifier does not declare the scheme`, `the proof names another hash of the record` |

The index gains the kinds `proof` and `exec-verify`. The four schemas (`hub-proof/1`, `hub-verify/1`, `hub-verifier/1`, `hub-verify-answer/1`) go
into the registry under `hub`: an addition, no patch. `hub-keys/1` is read by `hublib/executor/` alone and is not a family record.

### 3.6 Filing

    hub exec statement CASE RECORD-ID --key KEY-ID [--keys FILE]
    hub exec proof CASE RECORD-ID --key KEY-ID --signature FILE --made-at TIME [--keys FILE]      # builds hub-proof/1 and files it
    hub exec keys [--keys FILE] [--adapters FILE]
    hub exec proofs CASE [--ask --adapters FILE --keys FILE] [--json]                             # section 5
    hub case add CASE proofs FILE...                                                              # files a proof made elsewhere; checked for form only

A person's go on a real adapter is then: `hub exec form`, fill it, `hub case add CASE decisions FILE`, `hub exec statement`, sign the statement with
the person's own tool, `hub exec proof`, `hub exec run`. Filing a proof verifies nothing and says so. `hub doer back` files no proof: one found in a
back folder is kept for a person, like everything that is not on a form.

## 4. How the gate uses it

### 4.1 Real and stand-in in the table

    [act.containment]
    command = ["python3", "-m", "containment_adapter"]        # no mark: REAL

    [act.rehearsal]
    command = ["python3", "./standin.py"]
    stand_in = true                                           # the one new key of an adapter's entry

- **An adapter is real unless its entry says `stand_in = true`.** The cautious reading is the default: a stand-in wrongly left unmarked only asks for
  a proof; a real adapter wrongly marked would be dangerous, and that mark is `checked by: nothing` (it is the word of whoever wrote the table, which
  is why the table must be owner-only where a real adapter is listed).
- This changes every table that exists: the example table and the tables of the tests gain `stand_in = true`. With the mark, every byte the hub
  writes for them is what it writes today.
- A verifier and a notifier take no mark. A notifier needs no go.
- `hub exec adapters` prints `real` or `stand-in` beside each adapter, and for a table with a real adapter: whether a verifier is listed, whether a
  register is found, and whether the table, the register and the first word of the verifier's command are owner-only.
- `stand_in` is not written into the request or the execution record (their keys do not change). An execution on a real adapter is known by its
  `hub-verify/1`.

### 4.2 The rules

`gate.verdict` stays one pure function. It gains two arguments: `real` (true or false) and `proven`, a table the caller made by asking the verifier
BEFORE the gate, as `adapter` is made by asking `describe`: for each record, whether a proof of it holds, by which key. With `real` false the gate
is byte for byte what it is today. With `real` true, added to E1 to E7:

- **E2r** (with E2, a refusal). `refuse` when: no verifier is listed or its `describe` is not usable; no register is found or it is not whole; or
  the account running the hub can write the table, the register, the folder of either, or any path the verifier's command names (round 3: the program and the script must be absolute paths; every absolute path the command
  names that exists, the folder and the package files of a script, and every folder above them; `os.access`, standard library): `the table, the register or the verifier can be changed by the account running the hub: a real adapter is not
  run`. Checked by the caller (`hub exec run`) and handed to the gate as a fact, as `describe` is.
- **A record is proven** when at least one proof about it (same schema, id and hash) names a key of the register that is not revoked, whose
  `principal` equals the proof's `principal` and the record's own `by` (or `issued_by`, or `set_by`), whose `scheme` equals the proof's and is one
  the verifier declares, and the verifier answered `holds` for the statement the hub built.
- **E5a**, changed. A person's decision passes only when it is proven: `a person decided, proven by <key id>`. One that is not is read, listed with
  its reason (`no proof is filed`, `the proof does not hold`, `the key is revoked`, ...), and is `not proven`.
- **E5i**, new, for every decision whose maker is not a person. After `records.delegation` (unchanged, handed what it is handed today): the list in
  force must be proven, else `the list in force carries no proof that holds`; and the level in force worked out from the PROVEN person-set level
  records alone must not be below the entry's `from_level`, else `the level in force is not proven high enough`. So a forged list allows nothing, a
  forged raise of the level allows nothing, and a forged or unsigned LOWERING still lowers (it only makes the hub more cautious).
- **E6**, changed. The newest PROVEN person decision decides. Two-person: the two newest proven accepts, by two different principals AND two
  different keys. With no proven person decision: if the newest person decision of all is a `reject`, the answer is `rejected` (a reject needs no
  proof to stop: stopping is the cautious act); if it is an `accept`, it is set aside as `not proven` and the delegates are read as when no person
  had decided. Otherwise `ask`, and the reason says a proof is what is missing.
- **E5h and the review.** For an execution on a real adapter, only a PROVEN review by a person lifts the brake.
- **E7.** `hub exec who` says, for a real adapter: `the owner, with a proof by a key of the register`, and names the registered keys of that person
  by id.

**What a decision without proof now counts as**

| Where | A `person:` record with no proof that holds |
|---|---|
| the libraries' documents (`records.counts`, every phase module, both checkers, `hub decide check`) | counts, exactly as today: a stated claim. Nothing in the spine changes |
| `hub exec` on a stand-in adapter (a rehearsal, the shipped walk, every test that exists) | counts, exactly as today |
| `hub exec` on a real adapter: an `accept` | does **not** count as a go; the request stays owed, and the page says why |
| `hub exec` on a real adapter: a `reject` | still stops the request |
| a list or a level record under which a delegate asks for a real adapter | allows nothing; a lowering still lowers |
| a review of an execution on a real adapter | does not lift the brake |
| `hub exec stop` | unchanged: no gate, any principal, a stated claim |
| the status page, `hub exec status`, `hub-exec/1` `gate.decisions[].by_is` | `a stated claim, not authenticated` (today's words), or `proven by KEY-0001 (ssh-sig), checked by sig-check 1.0` |

`by_is` is an existing one-line text of `hub-exec/1`; its second wording needs no new key and no new schema number.

### 4.3 The run, in order

For a real adapter `hub exec run` does, before step 1 of section 6 of the executor: reads the register; E2r; calls the verifier's `describe` once;
for every proof about a record the gate may rest on (the person decisions about this request, the list in force, the person-set level records)
either sets it aside (`not_asked`) or calls `verify` once. Then the gate, the claim, the notice, the adapter, as today. Added to the work folder
handed to the adapter: **`go/`**, holding byte for byte each record the go rested on, each proof that held, and each statement.

- A real adapter that holds a credential should hold its own copy of the public keys, check `go/` itself, refuse a request with no `go/`, and
  refuse a request id it has already done. That is the only thing in this design that reaches T7 and "run twice in a copy". It is the adapter's
  word: `checked by: nothing`.
- `--dry-run` calls no verifier, as it calls no `describe`: it prints which proofs are filed for which records, and `proofs are not checked in a
  dry run`.

### 4.4 Rules and what checks each

| Rule | Checked by |
|---|---|
| On a real adapter a person's accept, a list, a raise of the level and a review count only with a proof that holds | `hub exec gate` |
| The statement is built by the hub from the record; the public key comes from the register; neither is taken from the proof or the case | `hub exec run`, and a test that reads the code |
| The gate never reads a kept verification as proof: the verifier is asked at every run | `hub exec run`; a test with a forged `hub-verify/1` in the case |
| No real adapter is run where the hub's account can write the table, the register or the verifier | `hub exec run` (E2r) |
| A revoked key proves nothing from the next call | `hub exec gate` |
| A private key is never in the case, the register, a work folder or this repository | nothing in the hub can know a private key from other text; the forms and caps keep `public` to one line and `signature` to one line or the armoured file. Advisory |
| That an unmarked adapter is real and a marked one is a stand-in | the mark: nothing. The default: `hub exec gate` |
| That the key is held by the person alone | nothing |
| That a real adapter checks `go/` itself | nothing: the adapter's word |

`rules.CHECKS` gains nothing new: these are conditions of `hub exec gate`, `hub exec run` and `hub exec replay`. The row of section 1 of the
executor, `WHO typed a principal ... nothing: a stated claim until part 19`, becomes: `on a real adapter, hub exec gate (by a proof); elsewhere
nothing`.

## 5. Replay

- `hub exec replay CASE --out DIR` still calls NO adapter and takes no `--adapters` and no `--keys`. An execution that has a `hub-verify/1` is judged
  as real, one that has none as a stand-in (so every execution recorded before part 19 replays as it does now).
- For a real execution it builds each statement again from the record in the case and compares its hash, and the hashes of the proof's signature,
  with the rows of `asked`; it takes `state`, `exit` and `note` of each row as recorded (as it takes an adapter's kept answer); it judges the gate
  again with those; it makes the execution record and the `hub-verify/1` again and compares bytes.
- Named as differences, exit 1: a proof removed or changed; a record that no longer has the hash that was signed; a `hub-verify/1` removed (the
  execution then replays as a stand-in and its `by_is` lines differ); a `hub-verify/1` with no execution; a row of `asked` whose state would no
  longer give `go`.
- Same inputs, same bytes: a verification is a function of three files, and its answer is kept. No clock is read; the register is named by hash.
- **Asking again is a separate call.** `hub exec proofs CASE --ask --adapters FILE --keys FILE` calls the verifier for every proof of the case
  against the register as it is NOW and prints, for each: holds, does not hold, key revoked since, key no longer in the register, register changed
  since the run (another `keys_sha256`). It writes nothing and changes no state. Exit 0 when every proof an execution rested on still holds, 3
  otherwise. Without `--ask` it lists the proofs and what each is about, and calls nothing.

## 6. What is NOT checked

Said plainly, and to be shown wherever a page says `proven`:

1. **That the person held the key.** A proof says a registered key signed these bytes. If the private key is a file the model's account can read,
   or sits in an agent that signs for any caller, a proof says nothing about a person. The design means: a key file only the owning account can read (the owner
   has no hardware key; one works too), or a key on a machine no model works on. Nothing checks which.
2. **That the person read and meant what was signed.** The signed bytes are a hash. The lines `hub exec statement` prints above it are the hub's own
   reading of the record. A person who signs what a model shows them has proven only that they pressed.
3. **The hub's own code, and the account that runs it.** A changed `hublib` decides whatever it likes. E2r checks three files and every path the verifier's command names (and the folders above them), not the program's own code.
4. **Anything done without the hub** (T7). Whoever can start the real adapter's program, or read its credential, needs no go. Only an adapter that
   checks `go/` itself, under a credential no model can read, closes this.
5. **A true go run again in a copy of the case** (T5). The claim file is in the case; a copy made before the run has none. Only the adapter's own
   memory of request ids stops it.
6. **The verifier.** Its answer is taken on its word, like every adapter's. A verifier that says `holds` to everything defeats the design; it is
   why it must be owner-only, and why `hub exec proofs --ask` can be run with a second verifier.
7. **The mark `stand_in`.** The hub cannot tell what a program does.
8. **`os.access` is this account, now.** It does not see an administrator's account, another machine that mounts the folder, or a change of
   ownership a minute later.
9. **Times.** Every `made_at` stays a stated claim, inside a signed record or not. A signature proves who, never when. `--made-at` is given by the caller and not checked. No proof, list or level expires: an old proven list stays in force until a person files a newer one, and nothing changes state on a date.
10. **Roles.** `as_role` stays a stated claim. A proof names a person, not a role.
11. **Delegates.** A `model:` or `persona:` principal is not authenticated and this design gives it no key. What bounds a delegate is the proven
    list, the proven level, E5c to E5h, and the adapter's own allow-list.
12. **The libraries' documents.** A model can still write a `person:` decision about a row and every phase module will count it, as today.
13. **Removal.** The case folder is not append-only: whoever can write it can delete a file. Deleting a newer unproven lowering or restraint (a reject, a list with a
    restraint, a lower level record) brings back an OLDER, MORE PERMISSIVE proven list or level, which is then the one in force, and nothing says a file was there. A newer
    proven list is the person's answer; replay names what is gone from a case that ran, and only for a case that ran.

## 7. Build steps

Each is its own build with its own tests and leaves the suite green. The stand-in verifier lives under `tests/exec/`, leaves a mark file when
called, and "verifies" by a rule written in its first line (the signature is the SHA-256 of the statement and the public line): it is a stand-in
and proves nothing, and says so in its `describe` name.

| # | Build | Its tests must prove |
|---|---|---|
| 1 | The records, pure: `hub-proof/1`, `hub-verify/1`, `hub-verifier/1`, `hub-verify-answer/1`, the reader of `hub-keys/1`, the statement builder; the registry, `hub record check`, `hub describe` | every key required and no other; a hostile value of each key is a problem, never a traceback (fuzz); the statement is the same bytes for the same record and changes with every key of the record; a record with no `id` cannot be stated; no clock is read; the spine files are byte for byte unchanged |
| 2 | The commands that file and show: `hub exec statement`, `hub exec proof`, `hub exec keys`, `hub case add CASE proofs`, `hub exec proofs` without `--ask`; the index kinds | a proof filed for a record that is not in the case, or of a kind that cannot be signed, is exit 2; filing verifies nothing and says so; `hub exec keys` refuses a register with an odd key, a key twice, or a principal that is not a person; no command writes the register; `hub doer back` sets a proof aside |
| 3 | The table and the verifier call: `stand_in`, `[verify.NAME]`, `adapters.verify` (in the one module that starts an adapter), the verify folder, the owner-only check, `hub exec adapters` | with `stand_in = true` on every adapter of the existing tables, every existing test passes and every shipped example is byte for byte as before; an unmarked adapter prints `real`; a verifier that hangs, prints nonsense or adds a key is `does not hold`; the public file handed is the register's even when the case holds another; a writable table, register or verifier is reported |
| 4 | The gate: `real` and `proven`; E2r, E5a, E5i, E6, the brake; the oracle of `tests/exec/oracle.py` written again from section 4.2 alone | one test per line of 4.2 with the exact reason; with `real` false the gate's answers are byte for byte today's over the seeded cases; with `real` true, over the seeded cases, gate and oracle agree, and no single change of a leaf (a proof removed, another key, a revoked key, another principal, a changed record, a forged list, a forged raise) leaves a `go` |
| 5 | The run and the replay: verify before the gate, `hub-verify/1`, `go/`, the two wordings of `by_is`, `hub exec replay`, `hub exec proofs --ask` | a forged `hub-verify/1` in the case gets nothing (the verifier's mark file shows it was asked); an unproven accept on a real adapter starts nothing and exits 3; an unproven reject stops; a proven accept runs once; `go/` holds exactly what the go rested on; replay is identical on the walk and names each difference of section 5; a key revoked after the run leaves replay identical and is named by `--ask` |
| 6 | The pages and the documents: the status section, `hub exec who` and `form`, `may_act` of a brief, the rules pages, `docs/executor.md` (section 1 row, question 1 closed), `docs/running-a-loop.md`, the example table with its marks, a walk with the stand-in verifier | the walk: a typed `person:` go on an unmarked adapter asks; the same go with a proof runs; a model's forged list allows nothing; every page that says `proven` also carries the first two lines of section 6; no document calls a rule enforced that 4.4 says is checked by nothing; no private data |

After step 6, and outside this repository: a real verifier adapter, a rehearsal with it against a stand-in action adapter, and only then the first
real action adapter in a table. Each is the owner's own go.

## 8. Choices this design makes (the owner may overrule any)

- An adapter with no mark is real. Existing tables gain `stand_in = true`.
- A reject needs no proof to stop a request. A forged reject can therefore delay a real action until a person files a newer proven accept.
- A lowering of the level needs no proof; a raise does.
- Revocation is whole and has no date.
- No hub command writes the register, and no hub command signs.
- `hub doer back` files no proof.
- A delegate gets no key.
- Two-person on a real adapter needs two people with two keys; with one person registered it can never pass, and the page says so.

## 9. Questions only the owner can answer

1. **The verifier: an adapter outside the core (this design), or Ed25519 verification written by hand inside `hublib` (about 100 lines of
   whole-number arithmetic on `hashlib`, pinned by the published test vectors)?** Recommended: the adapter now. It keeps hand-written cryptography
   out of a public core, and the hub records its answer as it records every adapter's. The hand-written verifier is worth a second look once the
   records are settled: it would let replay check signatures again with no adapter, and it would change only step 3.
2. **Which signature tool and where the private key lives, for the first real verifier.** Recommended: the SSH signature format made by the common
   `ssh-keygen` tool, with a key the hub's account cannot read, the verifier adapter kept in its own small repository
   outside HUB. A key file on a machine where a model works makes the whole part worth nothing (section 6, line 1).
3. **May the hub refuse a real adapter whenever its own account can write the table, the register or the verifier (E2r)?** That means those three
   belong to another account than the one that runs the hub, and the owner edits them with that account. Recommended: yes, refuse. A warning alone
   leaves T6 open, and the owner's own condition for a real adapter named owner-only write access.
4. **Must the list of authorized actions, a raise of the level and a review be proven too, not only a person's go?** It means signing a level record
   at the moment of an emergency, in a hurry, with the key at hand. Recommended: yes to all three; without the list and the level, a model writes
   itself a delegation and needs no forged go at all (T2). For speed, keep break-glass entries in the *standing* form for single reversible actions,
   as the executor already recommends.
5. **Leave the libraries' documents as they are (a `person:` decision about a row stays a stated claim), so that no spine round through the five
   libraries is needed?** Recommended: yes for part 19. What a forged decision can do there is change a document a person reads; what it can do at
   the gate is change a real system. If proof is wanted for rows later, it is one new argument to `records.counts` and a revision 7.

## 10. Choices made while building

- A newer person's `reject` that is not proven still stops a request and so ends a go: the voices read are the proven decisions and every reject, the newest decides. So a forged reject delays a real action until a person files a newer proven accept (section 8, line 2), including over an older proven accept.
- The level in force for a delegate on a real adapter is the lower of the level the proven records give and the level every record gives: a forged raise allows nothing and a forged or unsigned lowering still lowers.
- The verifier's name in `describe` must be the table's name (as every adapter's is), so the stand-in verifier is listed as `[verify.sig-check-stand-in]`. A `[verify.NAME]` entry takes `command` and `seconds` only (no `pass_env`, no `stand_in`).
- The one seam for the owner-only check is `proving.can_write` (`os.access` of the file or its folder, this account, now); a test patches it so that a table it wrote itself passes. The first word of a bare command is looked up on `PATH` for the check.
- `exec/verified/<exe>.json` existing before a run refuses it before anything is started: a kept verification is written by the run alone.
- `go/` holds, for a person's go, the record, the proof and the statement of the newest proven accept (the two newest for two-person); for an entry's go, the list and the proven level records with their proofs and statements. Reviews are not copied.
- Reviews of any execution by a person are among the records the verifier is asked about (at most 50), so that a proven review lifts the brake of section 4.2.
- `hub exec proofs --ask` puts its three files in the verify folder outside the case (the same place a run uses, a fresh folder per call), so it writes nothing into the case.
- A dry run (`--dry-run`, `hub exec who`, the status page's `waiting`) of a request on a real adapter judges it with nothing proven, says `proofs are not checked in a dry run` (`proofs are checked when it is run` on the status page), and calls no verifier.
- `hub exec who` and `hub exec form` gain `--adapters` and `--keys` (they read a table only where one is given). `may_act` of a brief (`hub doer brief --adapters`) and the owed rows of `hub loop next` (`--adapters`) judge a request on a real adapter with the gate's own functions, from the kept answers of the verifier only (`proven.from_kept`: none is asked, nothing is started), so with no kept proof they say `a person must sign the go`; with no table, or for a stand-in, they read as before. Where a table lists several action adapters, a brief reads the cautious way if any is real, since only `describe` says which one declares the action.
- Round 2 (a real verifier, VOUCH, read the contract): `ssh-keygen -Y sign` writes a multi-line armoured file, so `signature` may be that file, kept byte for byte, with `form = "armoured"` stated in the record (a one-line proof has no `form` key and its hash is unchanged); and `--scheme` is fixed as `ssh-sig`, so `hub-verifier/1` `schemes` is exactly `["ssh-sig"]`.
- Round 3, item 1: E2r looks at every path the verifier's command names, not the first word only (`["python3", "/abs/bin/vouch"]` had passed with a writable script): the program and the script must be absolute paths, the script's folder, its packages and every folder above a named path must not be writable by the hub's account, and the verifier runs with the fixed environment of section 3.4 (`PATH=/usr/bin:/bin`, no `PYTHONPATH`).
- Round 3, item 2: the `record:` line of the statement names the case id (the statement stays six lines, so VOUCH reads it unchanged), so a proven `hub-actions/1` or `hub-level/1` copied into another case is not proven there. No expiry and no `until` is added (the owner's rule: no enforced deadlines): an old proven list stays in force until a person files a newer one, and `--made-at` is given by the caller and not checked (section 6, line 9).
- Round 3, item 3: each verify call is laid out in a fresh `tempfile.mkdtemp` folder (0700) that the hub removes after it; the three files are hashed again after the call and a changed byte is `does not hold`; `hub-verify/1` keeps the hashes read after the call. Replay is unchanged: it works from the kept answers and calls no verifier.
- Round 3, item 4: a register that lists the same public key twice (under two ids or two persons; the comment after the key's first two fields is not part of the key) is refused whole, so two-person approval cannot come from one key.
- Round 3, item 5: `proven.from_kept` stays advisory and now marks its table `kept`; the gate then words every `proven` it prints from it (`by_is`, the reason of a go, `owner_is`) and a brief's `may run under` with `(from kept answers, not checked now)`. A run still asks the verifier itself and says nothing of the kind.
- Round 3, item 6: section 6, line 13 now says plainly that removing a newer unproven lowering or restraint brings back an older, more permissive proven list or level, and that the case folder is not append-only. Words only; no code changed.

- Round 4 (a review, 2026-12-12), a ruling on "can write" in E2r and in sections 2 and 7: the hub's account CAN CHANGE a file when it can write it, when it OWNS it or any folder above it (an owner can chmod it back, so a read-only mode proves nothing), or when it is uid 0. E2r checks ownership up the whole path of the table, the register and every path the verifier's command names, as well as write access; the one seam is still `proving.can_write`, which now says all three. The words of this part are not changed: "owner-only" always meant an owner other than the hub's account. A machine with one account therefore always refuses a real adapter (and, as uid 0, so does every file); that is the intended outcome. The refusal says `the table, the register or the verifier can be changed by the account running the hub`.
- Round 4: a run of any process the hub starts (runner, adapters, the verifier) is in its own session and process group, and the group is killed at the time limit (`docs/executor.md`). Nothing in this part depends on it; a verifier that leaves its group is not stopped.

- Owner, 2026-12-11: there is no hardware key. The signing key is an ordinary ed25519 key with a passphrase, held by the owning account (or another machine) where the hub's account cannot read it. A hardware key stays optional.
