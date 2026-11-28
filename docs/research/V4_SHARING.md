# V4 sharing: how a finished course travels between machines (S6, 22 Nov 2026)

Owner request: section 8 of `docs/context/requests/2026-11-22-v4-adaptive-learning.md`. Share a complete course
with anyone, with no cloud, no account, no central database, nothing paid; only the course travels, never the
learner's chats, memory, progress, engagement, feedback, notes, settings, background history or videos; the
recipient imports it safely and independently; an import never overwrites silently.

## 1. What a course is in this app (audit)

A course is one `spaces` row plus: `units` (title, summary, `page_json` with sections, steps and blocks, visual
specs), `goals`, `concepts` and `concept_edges` (the concept map), `questions` and `exercises` that the page
blocks point to (with their keys: answers, tests, hints), source references (`documents` filename, title, pages;
`units.source_refs_json`) and tool artifacts (`data/artifacts/<hash>/`, pictures made once by a local tool and
referenced from a visual spec as `artifact: {hash, files}`). Everything else in the database belongs to the learner
or to the machine and must never travel: `messages`, `tutor_memory`, `mastery`, `misconceptions`, `attempts`,
`exercise_attempts`, `step_events`, `events`, `strategy_stats`, `section_revisions`, `videos`, `video_scenes`,
`jobs`, `units.outline_json` and `units.instructions`, `spaces.profile_json` (preferences, build state), the
document chunks and embeddings, goal due dates and status, plus the v4 knowledge, engagement and feedback tables.

## 2. Options compared

| Option | Strengths | Weaknesses for this app | Verdict |
|---|---|---|---|
| Custom zip package with manifest (`.lacourse`) | One file; works over USB, email, AirDrop, chat apps, LocalSend; we control the schema, so visual specs, concept map and exercises round-trip exactly; hashes and versions are ours; no extra dependency (zipfile) | We must write the validator and the safety limits ourselves (zip slip, zip bomb) | Chosen, primary |
| SCORM 1.2 / 2004 | Many LMSs import it | Built for tracking a learner inside an LMS (the opposite of our exclusion rule); content is HTML pages plus a JS API; no place for visual specs, concept map or exercise tests; heavy manifest (`imsmanifest.xml`, sequencing); the recipient would need an LMS | Rejected |
| IMS Common Cartridge 1.3 | Standard for moving content between LMSs, includes quizzes (QTI) | Same mismatch: content is web pages and LMS resources, no machine-readable page model; QTI covers only some of our question kinds; a lossy export would break "the recipient sees the course as intended" | Rejected as the format; an exporter to it is a possible later add-on |
| EPUB 3 | Open, readable on any device, a zip too | Reading only: loses interactive visuals, exercises with tests, concept map, structure the app needs; import back would have to guess | Rejected as the format; a read-only EPUB export could come later |
| Plain JSON file | Simplest | Cannot carry images and artifact files; no per-file integrity; large single blob | Rejected (our zip holds JSON plus assets) |
| Git repository or sync tool (Syncthing) | Versioned, incremental | Needs software and setup on both machines; shares whole folders, so the exclusion rule is hard to enforce | Rejected |
| Direct LAN: LocalSend | Open source, serverless, encrypted (HTTPS with self-signed certificate, fingerprint), multicast discovery, apps for every OS | Needs the other person to install it; re-implementing discovery and TLS here is a lot of surface | Recommended as a transport for the `.lacourse` file; not re-implemented |
| Direct LAN: temporary link served by the app | Nothing to install on the receiver (any browser downloads the file); easy to explain; QR code to open on a phone | Plain HTTP on the local network (no TLS), so the token and the package could be seen by someone on the same network; must be strictly limited | Included as an optional feature, off by default, with the limits in section 4 |
| AirDrop, USB stick, email, Bluetooth, shared folder | Zero work for us | Not under our control, but they carry the file as it is | Supported by being a plain file |

Decision: the portable file package is the primary and complete solution. The LAN link is a convenience on top of
the same package, and LocalSend (or anything else) can move that file with no support code from us.

## 3. Package format `.lacourse` (package version 1, schema version 1)

A zip with exactly these entries and no folders other than `assets/`:

- `manifest.json`: `format: "learn-anything.course"`, `packageVersion`, `schemaVersion`, `courseId` (uuid, stable per
  course), `title`, `createdAt`, `createdWith` (app name and version), `counts`, `warnings`, and `files`: one record
  per other entry `{path, sha256, size, kind}` (`kind` is `course` or `asset`), `fingerprint` (sha256 over the sorted
  file records, shown to the person to compare out of band).
- `course.json`: the course content only, built from an allow list (section 5). Ids inside are package-local and
  deterministic (`u1`, `c3`, `q7`), so exporting the same course twice, or exporting an imported copy, gives
  byte-identical `course.json` (this is what the round-trip test asserts).
- `assets/<sha256>.<ext>`: the files of tool artifacts referenced by the course, named by the hash of their content.
  Videos are never included.

Why a zip and not a tarball: the central directory lets us read the list and sizes before extracting anything; every
platform opens it; `zipfile` is in the standard library.

### Versions and upgrades

`packageVersion` is the container layout (manifest and entry naming); `schemaVersion` is the meaning of
`course.json`. Both are integers. Import rules: a package with a higher version than the app supports is refused with
a message that says to update the app; a lower schema version goes through the upgrade chain (`upgrade.py`, one
function per step `n -> n+1`, run in order, each result re-validated); content is never dropped by an upgrade, a new
field gets a default. Unknown extra files are an error, unknown extra fields in `course.json` are ignored on import
(they are not copied into the database).

## 4. Safety of import (untrusted file) and of the LAN link

Archive: names must match one of three exact patterns (`manifest.json`, `course.json`, `assets/<64 hex>.<ext>`), so
traversal (`../`, absolute paths, drive letters, backslashes, NUL) is impossible by construction; every entry must be
listed in the manifest and every listed file must exist; duplicates, symlinks (Unix mode in the entry attributes),
directory entries, encrypted entries and compression methods other than stored or deflate are refused. Limits: package
size 256 MB, 2000 entries, 512 MB uncompressed in total, 100 MB per file, 32 MB for `course.json`, compression ratio
per entry at most 200 and overall at most 100 (a zip bomb check measured on the bytes actually read, not on the sizes
the header claims). Each file is read with a hard byte cap and its sha256 compared with the manifest; the asset name
must equal its own hash. Asset extensions come from the same allow list as tool artifacts and videos are refused.
Content: `course.json` is parsed with a nesting limit, validated against a JSON Schema (page schema reused from
`ai/page_schema.py`), unknown properties are dropped, ids are remapped so a package can never choose a database id,
texts are only ever stored and escaped on display (the web app renders with its sanitizer), nothing in the package is
executed at import; exercise code runs only when the learner presses Run, inside the same sandbox as any exercise.
Import is atomic: validation and extraction happen first in a temporary folder, then one database transaction writes
every row, artifact folders are placed inside the transaction and removed again if it fails; on any error nothing
is left.

LAN link: off by default; switched on per share by the person; binds only then, on a random port, in its own tiny HTTP
server (not the app's port, so the app's host and origin checks stay as they are); a random 192-bit token in the
path; serves one fixed file name from a snapshot of that package, GET only; expires after 15 minutes or when the
person stops it or after 20 wrong requests; one link at a time; closes at once when it expires. Limits that remain: it
is plain HTTP, so anyone on the same network who can see the traffic can read the package for those minutes; the
package contains only course content (no learner data), which limits what is exposed, and the UI says so.

## 5. Exclusion by construction

The exporter never serialises a table or a row. For each kind of content it reads named columns and builds a new
dict from an allow list (`sharing/build.py`); pages are copied through the page schema (`cleanValue`), which drops
every property it does not declare, then section `status`, `error` and `queue_position` are cleared. The exclusion test
seeds chats, memory, progress, feedback, videos, notes and a settings value with a marker string in each and asserts the
marker is absent from every file in the package (and from file names).

## 6. Course identity, conflicts and replace

`course_ids(space_id, course_id)` gives every course a stable uuid, created on first export. Inspecting a package
looks for spaces with the same `courseId` or title, so the preview can say "you already have this course" and offer
three explicit choices: import as a new copy (always allowed, new id, never touches anything), replace a chosen
existing course (needs the person to confirm; the old course content, with the learning records tied to it, is
removed in the same transaction as the new content is written; documents and chats of that space stay), or cancel.
Nothing is chosen for the person. Import records (`course_imports`) keep what was imported, when, from which
package fingerprint, and what it replaced.

## 7. Sources

Own audit of this repository (`db/migrations.py`, `ai/page_schema.py`, `tools/artifacts.py`, `modules/page.py`).
Standards and tools compared from general knowledge, not fetched here: SCORM 2004 4th edition (ADL), IMS Common
Cartridge 1.3 (1EdTech), EPUB 3.3 (W3C), LocalSend protocol v2 (HTTPS REST with self-signed certificates, UDP
multicast discovery), zip-slip and decompression-bomb guidance (OWASP, CWE-22 and CWE-409).
