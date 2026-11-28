# CODE_STYLE.md: how Mobin writes code (v1, 18 Nov 2026)

Master copy: `00_Project_Context/CODE_STYLE.md` (a mirror sits in `14_Coursework/Code_Style/`). Every line of code in the repo follows these rules. They come from Mobin's own answers (Q&A rounds 1–2, 18 Nov 2026).
Rules marked **ASSUMED** were not asked yet. Mobin confirms or changes them in his next review.
Each review that changes code adds a line to `Code_Review_Log.md`, and a rule here changes when the same fix is made twice.

## 0. Golden rule (Mobin, 18 Nov 2026)
**If something is required, we use it. If it is optional, we use Mobin's style.**
"Required" means the code or the method cannot work without it. Examples: a library's own syntax (PuLP `LpProblem`, the Hypothesis `@given` decorator), or a test that the proofs depend on. Every required exception gets a one-line `#comment` above it saying why it is there.

## 1. Naming
- **camelCase everywhere**: functions and variables (`findCreds`, `folderPath`, `fullPath`).
- **Mixed length:** short names for small temporary things (`f`, `i`, `p`, `creds`). Descriptive names for important values (`unrecoverableEffects`, `backupLocation`).
- Classes use PascalCase (`Scanner`). **ASSUMED**
- Values that never change are camelCase too (`guardFile = "/etc/rba-testvm"`), not UPPER_CASE. **ASSUMED**

## 2. Comments
- Written as `#comment`: **no space after `#`**.
- Most start with a lower-case letter. A few start with upper case.
- **Always on their own line, directly above the code they explain.** Never at the end of a line of code.
- A comment on most steps.
- **Plain text only:** no `-`, arrows, bullets, colons as headers, `====` banners or title comments. No apostrophes either: write `dont`, `its`. A small spelling issue is fine.
- Short and student-like, but not childish.
- **No docstrings.** A function is explained by a `#comment` above its `def`.
- The top of a file has at most one short comment line, following the same rules. No long file description.

## 3. Layout and spacing
- One simple statement per line. No long combined lines, no chained calls. Break work into separate lines with in-between variables.
- Blank lines vary with the place: 1, 2, 3 or even 4. **There is no fixed rule.** Usually there is a blank line after a loop, `if` block or function, to separate it from the next part. The exception is a very small (1–2 line) block.
- **No auto-formatter** (black, ruff format). A formatter would erase this spacing.

## 4. Structure
A mix, chosen by size, like a student would:
- **Short and simple:** a top-to-bottom script.
- **Medium:** small functions plus a `main()` with `if __name__ == "__main__":`.
- **Where grouping helps and it stays simple:** a class with methods.
- Always keep it super simple and readable.

## 5. Python features
- **Used:** f-strings, `+=`, both `for item in items` and `for i in range(len(items))`, double quotes `"text"`.
- **Not used:** type hints, list comprehensions, dataclasses, lambdas, one-line tricks.
- Decorators only where a library requires them (for example Hypothesis `@given`). Confirmed by rule 0.

## 6. Errors
- Check with `if` first, then `print` a clear message and `return None`:
  ```python
  #check the file exists first
  if not os.path.exists(path):
      print(f"File not found {path}")
      return None
  ```
- Where the program must stop for safety (for example the test VM guard), use `print` then `sys.exit(1)`. **ASSUMED**

## 7. Tests
- `unittest` classes (`class TestScanner(unittest.TestCase)`) with `self.assertEqual`, `self.assertTrue` and the like.
- Tests are run with `python -m unittest`. pytest can also run them, so CI can use either.
- Property tests (Hypothesis) go inside the same `unittest` classes.

## 8. Effect on the tools in the Detailed Plan
| Planned tool | Change | Why |
|---|---|---|
| mypy | dropped | no type hints to check |
| ruff | keep only error rules (F: unused or undefined names); no style rules; no `ruff format` | it must not fight this style |
| black | not used | it changes blank lines and quotes |
| pydantic models | replaced by plain classes or dicts | pydantic needs type hints |
| pytest | runner only | tests are written as unittest classes |
