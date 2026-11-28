# CONVERSION_GUIDE.md: how every package is converted in v3 P3

Read with docs/PLAN_V3.md (D1–D3, D5) and docs/CODE_STYLE.md. The foundation phase converted the shared core
(see docs/STYLE_PROGRESS.md); this guide is the contract the five package agents (waves A–E) follow so they can work
in parallel without touching each other's files.

Hard rules for every wave:

- **Behaviour identical.** Every API path, method, status code and JSON field name stays exactly as it is (the
  frontend and stored data depend on them). Database column names and stored JSON keys never change.
- **Only your files.** Edit only files your wave owns in docs/STYLE_PROGRESS.md. Need a change in someone else's
  file? Don't make it: use the compat names it already offers, or note it in your report.
- **Keep old names working.** Everything another package imports from your files keeps working under its old name
  until the cleanup pass (see section 6).
- **Done means:** `tools/stylecheck.py` passes on every file you mark `converted`, `tools/check_all.sh --backend` is
  green, no file over 500 lines, STYLE_PROGRESS.md updated (status per file).

## 1. Naming

- Functions, variables, parameters, attributes, module constants: **camelCase** (`newId`, `maxUploadMb`,
  `taskRoutes`). Classes: PascalCase. No UPPER_CASE constants. A leading underscore is not needed: write `routeFor`,
  not `_route`.
- **Python module file names stay lower_snake** (`module_verify.py`, `video_facts.py`): they are import paths, not
  names the checker sees, and renaming every file would break every import at once. New files: one short lower-case
  word where possible (`queue.py`, `page.py`).
- **JSON field names stay exactly as they are**, over the API and in the database (`space_id`, `created_at`,
  `wants_plan`, `page_json`). Only Python names change. Dict keys are data, so `row["space_id"]` is correct.
- Config file keys and `LA_*` environment variables stay snake_case (`data_dir`, `LA_FAKE_LLM`); `config.py` maps
  them to attributes (`settings.dataDir`).

## 2. pydantic model → JSON Schema dict + `schema.validate`

A model becomes a module-level dict named after it in camelCase with a `Schema` suffix. The top-level `title` stays
the old class name (the fake provider and the logs use it).

Before (`ai/roles.py`):
```python
class Question(BaseModel):
    type: Literal["mcq", "numeric", "short"]
    prompt: str
    options: list[Option] = Field(default_factory=list, description="mcq only: 4 options, exactly one correct")
    tolerance: float = Field(0.0, description="numeric only: accepted absolute error")
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    explanation: str = Field(description="worked explanation shown after answering")

class QuestionSet(BaseModel):
    questions: list[Question] = Field(min_length=1, max_length=6)
```
After (`ai/roles.py`, converted):
```python
questionSchema = {
    "type": "object",
    "properties": {
        "type": {"type": "string", "enum": ["mcq", "numeric", "short"]},
        "prompt": {"type": "string"},
        "options": {"type": "array", "items": optionSchema, "default": [],
                    "description": "mcq only: 4 options, exactly one correct"},
        "tolerance": {"type": "number", "default": 0.0, "description": "numeric only: accepted absolute error"},
        "difficulty": {"type": "string", "enum": ["easy", "medium", "hard"], "default": "medium"},
        "explanation": {"type": "string", "description": "worked explanation shown after answering"},
    },
    "required": ["type", "prompt", "explanation"],
}

questionSetSchema = {
    "title": "QuestionSet",
    "type": "object",
    "properties": {"questions": {"type": "array", "items": questionSchema, "minItems": 1, "maxItems": 6}},
    "required": ["questions"],
}
```

| pydantic | JSON Schema |
|---|---|
| `Literal["a", "b"]` | `{"type": "string", "enum": ["a", "b"]}` |
| field without a default | listed in `"required"` |
| `x: str = "y"` / `Field("y")` / `default_factory=list` | `"default": "y"` / `"default": []` (validate deep-copies it) |
| `Field(min_length=1, max_length=120)` on `str` | `"minLength": 1, "maxLength": 120` |
| `Field(min_length=1, max_length=6)` on `list` | `"minItems": 1, "maxItems": 6` |
| `Field(ge=0, le=1)` | `"minimum": 0, "maximum": 1` |
| `Field(pattern=r"^[A-Za-z0-9_-]+$")` | `"pattern": "^[A-Za-z0-9_-]+$"` |
| `list[Option]` | `{"type": "array", "items": optionSchema}` (nest the dict, no `$ref`) |
| `str \| None = None` | `{"anyOf": [{"type": "string", "maxLength": 80}, {"type": "null"}], "default": None}` |
| `int`, `float`, `bool` | `"integer"`, `"number"`, `"boolean"` (strict: `"5"` is not an integer, `True` is not an integer) |
| `model_config = {"extra": "forbid"}` | `"additionalProperties": False` |
| default pydantic (extra keys ignored) | nothing: `validate` drops undeclared keys from the clean data |
| `@field_validator` / a `validate_*` function that raises | a `check*` function, see below |

`learnanything/core/schema.py`:

- `clean, errors = schema.validate(someSchema, data)`: on success `errors == []` and `clean` is a **new** dict with
  defaults filled at every level and undeclared keys dropped (kept when `additionalProperties` is `True` or a
  schema). On failure `clean is None` and `errors` is a sorted list of `{"loc": [...], "msg": "..."}`.
- `schema.errorText(errors)`: `"concepts.0.key: 'key' is a required property; ..."` (at most six), the text used for
  model repair messages and logs.
- `schema.compact(someSchema)`: drops `default` and inner `title` keys; the router sends this compact form as
  Ollama's `format` (and the OpenAI `response_format`) automatically. You never build it yourself.
- `schema.isValid(someSchema, data)`.

**Semantic checks** replace validators that raised `ValueError`. A check takes the clean dict, may tidy it in place,
and returns a list of problem texts (empty when fine):
```python
#keys must be unique, unknown prerequisites are dropped and at most four misconceptions kept
def checkPlan(plan, existingKeys=None):
    keys = []
    for concept in plan["concepts"]:
        keys.append(concept["key"])
    if len(set(keys)) != len(keys):
        return ["concept keys must be unique"]
    ...
    return []
```
For a check that needs extra arguments, write a tiny class or a named inner function (no lambda).

**Model calls** (`ai/router.py`):
```python
plan = await ctx.router.askJson("plan", conceptPlanSchema, messages, check=checkPlan, maxTokens=3000)
```
`askJson(task, schema, messages, check=None, temperature=0.2, maxTokens=2048, think=None, models=None)` validates
the reply with `schema.validate`, runs `check`, and on any problem sends **one repair round** built from the
errors (`"That output was invalid: <errorText>\nReturn the corrected JSON object only."`), then tries the next model
of the route, then raises `StructuredOutputError` (or `RuntimeUnavailable` when no model answered). It returns the
clean dict. Other calls: `askText(task, messages, temperature, maxTokens, think)`, `streamText(...)` (async
generator), `embed(texts)`, `vision(prompt, image, maxTokens)`, `modelFor(role)`, `has(role)`, `routeFor(task)`.

| old call | new call |
|---|---|
| `router.structured(task, Model, msgs, validate=fn, max_tokens=n)` → model object | `router.askJson(task, modelSchema, msgs, check=checkFn, maxTokens=n)` → dict |
| `router.structured_json(task, schemaDict, msgs, validate=fn)` (only checked it was an object) | `router.askJson(...)` (now validated against the schema: make sure your runtime-built schema is right) |
| `router.text(...)`, `router.stream(...)`, `router.model_for(r)` | `askText`, `streamText`, `modelFor` |
| `GenOptions(max_tokens=, num_ctx=)` | `GenOptions(maxTokens=, numCtx=)` |
| `ModelInfo(..., parameter_size=)` | `ModelInfo(..., parameterSize=)` |

The old names keep working until the cleanup pass (the old pydantic path lives in `ai/legacy.py`), so an
unconverted package calling `structured(...)` with a pydantic class still works while yours is converted.

### Attribute access → dict access

Validated data is a dict: `plan.concepts[0].key` becomes `plan["concepts"][0]["key"]`; a default is already filled,
so `q["tolerance"]` never needs `.get`. Optional keys whose schema has no default may be absent: use `.get`. Don't
wrap dicts in classes to keep attribute access. Old `model.model_dump()` calls simply disappear (it is already a
dict); `Model.model_validate(d)` becomes `schema.validate(modelSchema, d)` plus an error check.

## 3. FastAPI route → Starlette handler

Each API module ends with a route table named `routes`. `app.py` imports every module listed in its `apiAreas`
tuple and collects its `routes` list (and, during the transition, its FastAPI `router`). **You never edit app.py**;
the module names already listed are: `api/system, spaces, documents, tutor, concepts, practice, routes, modules,
units, exercises, videos, refine, tools, voices`, `voice`, `voices/api`. A missing module is skipped. Need another
name? Report it; the cleanup pass adds it.

Before (`api/routes.py`):
```python
class SpaceIn(BaseModel):
    title: str = Field("New space", max_length=120)
    goal: str = Field("", max_length=2000)

@router.post("/spaces")
async def create_space(request: Request, body: SpaceIn):
    ctx = ctx_of(request)
    sid = new_id()
    ctx.db.execute("INSERT INTO spaces(...) VALUES (?,?,?,?,?)", (sid, body.title.strip() or "New space", ...))
    return _space_public(ctx, _space(ctx, sid))

@router.get("/spaces/{space_id}")
async def get_space(request: Request, space_id: str):
    ctx = ctx_of(request)
    return _space_public(ctx, _space(ctx, space_id))
```
After:
```python
from starlette.responses import JSONResponse
from starlette.routing import Route

from .http import httpError
from .http import readJson

spaceInSchema = {
    "type": "object",
    "properties": {
        "title": {"type": "string", "maxLength": 120, "default": "New space"},
        "goal": {"type": "string", "maxLength": 2000, "default": ""},
    },
}


#make a new learning space
async def createSpace(request):
    ctx = request.app.state.ctx
    body, problem = await readJson(request, spaceInSchema)
    if problem is not None:
        return problem
    spaceId = newId()
    ...
    return JSONResponse(spacePublic(ctx, findSpace(ctx, spaceId)))


#one learning space
async def getSpace(request):
    ctx = request.app.state.ctx
    row = findSpace(ctx, request.path_params["spaceId"])
    if row is None:
        return httpError(404, "Space not found")
    return JSONResponse(spacePublic(ctx, row))


routes = [
    Route("/api/spaces", createSpace, methods=["POST"]),
    Route("/api/spaces/{spaceId}", getSpace, methods=["GET"]),
]
```

- **Context:** `request.app.state.ctx` (the same object FastAPI routes used).
- **JSON body:** `body, problem = await readJson(request, someSchema)`; `problem` is a ready 422 response with the
  FastAPI shape `{"detail": [{"type", "loc": ["body", ...], "msg"}]}`. Invalid JSON gives `json_invalid` like
  FastAPI. An optional body: give the schema a top-level `"default": {}`.
- **Path params:** `request.path_params["unitId"]` (strings). Use `{n:int}` in the path for integers; a path that
  must reject bad ids with 422 (as FastAPI did for `int` params) validates them itself and returns
  `httpError(422, ...)` or `validationError(errors, "path")`.
- **Query params:** `query, problem = readQuery(request, querySchema)`: strings are converted to the declared
  `integer`/`number`/`boolean` first, defaults filled, errors at `["query", name]`.
- **Errors:** `return httpError(status, detail)` gives `{"detail": detail}` (string or list, as before). In deep code
  that cannot return a response, `raise HTTPException(status, detail)` from `starlette.exceptions` is allowed (the
  app's handler answers `{"detail": ...}`; mark it `#rule 0:` with the reason). Exceptions your orchestrator already
  raises (`NotFound`, `Conflict`, `AIUnavailable`) are caught in the handler and turned into `httpError` exactly as
  the FastAPI route did. Never change a status code or detail text.
- **Responses:** `JSONResponse(data)` for dicts and lists (`status_code=` when not 200). FastAPI also accepted
  returning a bare dict; Starlette does not. Keep custom headers exactly (`Response(body, media_type=...,
  headers=...)`, `FileResponse(path, headers=...)`).
- **File uploads:** `form = await request.form()`; `files = form.getlist("files")` (each a Starlette `UploadFile`
  with `.filename` and `await f.read(limit + 1)`); plain fields: `form.get("request", "")`, then check length and
  return 422 as before. Close nothing: Starlette closes the form after the response.
- **Server-sent events:** `eventStream(lines)` from `api/http.py` takes an async generator of text and sets
  `text/event-stream`, `Cache-Control: no-store`, `X-Accel-Buffering: no`; `eventLine(event)` gives one
  `data: {...}\n\n` line. Area-specific error events stay in the area (see `sse()` in `api/routes.py`).
- **Token, Host and Origin checks** are middleware (`api/security.py`) for every path: nothing to do per route.
  The security headers (`harden`) are added to every response; a route may still set its own
  `Content-Security-Policy` or `Cross-Origin-Embedder-Policy` header first.
- **Route order:** within your table, list routes in the order FastAPI had them (`/api/concepts/merge` before
  `/api/concepts/{conceptId}` when both share a method). Converted tables come before all unconverted FastAPI routes.

### The transition adapter (`api/legacy.py`)

`app.py` puts every FastAPI `APIRouter` it finds (module attribute `router`) into one `LegacyRoutes` entry of the
Starlette route table. It matches a request only when one of those FastAPI routes would, then runs a small FastAPI
app that holds them; that app shares `app.state` (so `request.app.state.ctx` and `.tts` work), runs behind the same
`SecurityMiddleware` and answers crashes with the same JSON 500. Order: converted Starlette routes, then the legacy
entry, then static files, then `/favicon.svg`, `/`, and the SPA fallback.

**Removing your FastAPI router:** convert every route of the module into the `routes` list, delete `router =
APIRouter(...)` and every `@router.*` handler, and drop the FastAPI and pydantic imports. A module may hold both a
`routes` list and a shrinking `router` while you work. When the last router is gone the legacy entry disappears by
itself (`LegacyRoutes.isEmpty`). If another module imports a helper from yours (for example `api/modules.py` imports
`ctx_of` from `api/routes.py`), keep the old name as a compat alias.

## 4. Style specifics

- No comprehensions, lambdas, type hints, dataclasses, docstrings, `@property`, `@staticmethod`, `@contextmanager`.
  Write loops, named functions, plain classes with `__init__`, methods (`settings.dbPath()`), and small classes with
  `__enter__`/`__exit__` or `__aenter__`/`__aexit__` (see `db/store.py` `Transaction`, `core/coord.py`
  `ForegroundWork`, `app.py` `AppStarter`).
- A sort key is a named function (`items.sort(key=embeddingIndex)`).
- `#comment` above code, no space after `#`, no apostrophes, arrows, colons as headers or banners. One statement per
  line, lines up to 120 characters, files up to 500 lines.
- Errors: `if` + clear message + `return None` (or a problem list / an error response). Exceptions stay only where a
  contract across packages already uses them (see section 7) or a library needs them.

## 5. Tests

Pytest functions become `unittest.TestCase` methods in the same file style; `python -m unittest discover -s tests
-t tests` (from `backend/`) and pytest must both run them. Shared builders live in `backend/tests/testing.py`:
`token`, `makeSettings(folder)`, `makeClient(settings, provider=None, headers=None)`, `tempFolder(test)`,
`AppTestCase` (mixin: `self.startApp(provider=None)` sets `self.client`, `self.settings`, `self.provider`,
`self.folder`), `waitJobs(client, spaceId)`, `sseEvents(response)`, `makePdf(pages)`.

| pytest | unittest |
|---|---|
| `def test_x(client):` | `class TestX(AppTestCase, unittest.TestCase):` + `def setUp(self): self.startApp()` + `def testX(self):` |
| `settings`, `provider` fixtures | `self.settings`, `self.provider` (or `makeSettings(tempFolder(self))`, `FakeProvider()`) |
| `tmp_path` | `tempFolder(self)` (a `Path`, removed after the test) |
| `@pytest.mark.parametrize` | a loop with `with self.subTest(case=case):` |
| `monkeypatch.setattr(obj, "name", value)` | `with mock.patch.object(obj, "name", value):` or `self.enterContext(mock.patch.object(...))` |
| `monkeypatch.setenv` | `self.enterContext(mock.patch.dict(os.environ, {"LA_X": "1"}))` |
| `async def test_x():` | `class TestX(unittest.IsolatedAsyncioTestCase): async def testX(self):` |
| `pytest.raises(E, match="x")` | `self.assertRaisesRegex(E, "x")` |
| `pytest.approx(0.5)` | `self.assertAlmostEqual(value, 0.5)` |
| `assert a == b and c` | one `self.assertEqual` / `assertTrue` per fact |
| `with TestClient(app, ...) as c:` | `self.enterContext(makeClient(settings, provider))` |
| `from conftest import TOKEN, wait_jobs` | `from testing import token, waitJobs` |

Fake provider: tests used to patch `provider._sectiondraft = fn` (old style, still honoured). New style:
`provider.responders["SectionDraft"] = fn`, where `fn(request)` gets a dict with `title`, `user`, `system`, `schema`
and `provider`. When you convert a fake area (`ai/fake_module.py`, `fake_video.py`, `fake_refine.py`), move it to
`ai/fake/<area>.py` (names reserved: `module`, `scenes`, `video`, `refine`, `tutor`) and give it a module-level
`responders = {"Title": function}` dict: `ai/fake/provider.py` loads it automatically and it wins over the old
dispatch. Leave a one-line alias module at the old path until the cleanup pass (section 6).

`conftest.py` stays until every test file is converted (the cleanup pass deletes it). A test that checks an old
compat name puts `#compat until the cleanup pass` on the line above.

## 6. Temporary compatibility (removed in the cleanup pass)

- At the end of a converted module, a block of aliases under one marker line:
  ```python
  #compat until the cleanup pass
  ACTIVITY = activity
  unit_lock = unitLock
  ```
  The style checker skips the camel-case rule from the marker to the next blank line (and only that rule). Inside a
  class use the same marker: `log_event = logEvent`, `conn = property(connection)` for an old attribute that was a
  property, or a small wrapper method when the old signature used snake_case keywords (see `Router.structured`,
  `JobRunner.submit`).
- Old attribute names of an object are kept by inheriting `core.compat.OldNames` and listing them:
  `oldNames = {"data_dir": "dataDir"}` (reads and writes both work, including `obj._private_name` used by old tests).
- A moved module leaves an alias module at its old path (`orchestrator/coord.py`, `jobs.py`, `main.py`) that only
  re-exports the old names.
- Keep every name `app.py` uses from your package (`Ingestor(ctx).submit(id)`, `Sandbox(dataDir, dbPath).ready()`,
  `UnitScheduler/VideoScheduler/Improver(ctx).start()/.stop()`, `TTSService(dataDir).close()`,
  `Retriever(db, router)`) or keep an alias for it.
- Only add aliases that something outside your files still uses (`grep` first).

## 7. Rule 0 exceptions (each needs a `#rule 0:` comment line directly above)

Expected in this codebase:
- `@pytest.fixture` in `conftest.py`; FastAPI `@router.*` decorators and their `request: Request` annotations in
  test helpers that build a legacy router.
- Library-named methods and attributes: `url_path_for` on a Starlette route, `conn.row_factory` (sqlite3).
- Required raises: `AttributeError` in `__getattr__`; the exception contract of the AI layer (`AIError` from
  providers, `AIUnavailable`/`StructuredOutputError`/`RuntimeUnavailable` from the router; one comment on the class
  is enough); `HTTPException` raised from deep code; `StopIteration`-style protocol errors.
- `pydantic.create_model` in tests of the old router path (until cleanup).
- Starlette pieces need no rule 0: `Route(...)`, `Mount(...)`, `Middleware(...)`, `BaseHTTPMiddleware.dispatch`,
  the lifespan object (`AppStarter.lifespan(app)` returns an object with `__aenter__`/`__aexit__`; it must return
  `None` from `__aenter__`) are plain calls and methods.
- Avoid: `functools.wraps`, `contextlib.asynccontextmanager`, `@property`, `@staticmethod`, `@classmethod` (use a
  module function), lambdas in `sort`/`key=`.

## 8. Checklist per file

1. Read the file and every importer of its public names (`grep -rn "name" backend`).
2. Convert names, comments, comprehensions, decorators, pydantic models and routes.
3. Add the compat block for names used outside your files.
4. Split files over 500 lines by responsibility (PLAN §3 names the target modules).
5. Convert its tests (unittest classes), run them alone, then `tools/check_all.sh --backend`.
6. `python3 tools/stylecheck.py <your converted files>`; update docs/STYLE_PROGRESS.md.
