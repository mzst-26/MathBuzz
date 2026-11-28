# Tools research for Learn Anything v3 (P1, tools workstream)

Date: 21 Nov 2026. Scope: PLAN_V3.md sections 0.5, 1 (D6, D7, D8) and 4. Versions were checked on Homebrew,
PyPI and npm on this date. Anything marked **(unverified)** comes from prior knowledge and could not be confirmed
with a live source in this pass (some hosts were blocked: download.kiwix.org, huggingface.co raw files,
docs.blender.org via curl). Speed figures marked **(est.)** are engineering estimates for an M-series Mac. Measure
them in P5 with the micro-benchmark in section 5.4.

Contents: 1 Summary table · 2 Corrections to PLAN_V3 · 3 Integration entries · 4 Template libraries ·
5 Efficiency · 6 Voices (Piper, Kitten, Supertonic) · 7 Best 5 extra tools · 8 Sources

---

## 1. Summary table

Cost classes (D7): **fast** under 2 s, **medium** 2 to 20 s, **slow** over 20 s (background job with progress).
"Sandbox" means the OS sandbox from `tools/runner.py`: sandbox-exec profile with no network, a temp working dir
only, CPU/time/memory/output caps.
Key: OSS = OSI open-source licence. **NOT OSS** = flagged.

| Tool | Version (21 Nov 2026) | Licence | macOS install | Headless command (core) | Cost | Sandbox | Subjects |
|---|---|---|---|---|---|---|---|
| Blender | 5.3.0 | GPL-3.0 | `brew install --cask blender` (or `pip install bpy` 5.3.0, py3.13, 255 MB wheel) | `blender -b --factory-startup -noaudio --offline-mode --python-exit-code 1 -P tpl.py -- params.json out/` | medium (Workbench, GLB) / slow (Eevee, Cycles, video) | yes (Python runs) | 3D/art, biology, physics, chemistry, engineering, geography |
| Manim CE | 0.22.1 | MIT | `brew install cairo pkg-config` + `uv add manim` (py ≥3.11); LaTeX optional | `manim render -ql --format mp4 --media_dir out tpl.py SceneName` | medium (preview) / slow (HD) | yes (Python runs) | maths, physics, CS, statistics, ML |
| GNU Octave | 11.3.0 (+ statistics 2.1.3) | GPL-3.0 | `brew install octave` (31 deps) | `octave-cli --no-gui --norc --eval "run('job.m')"` | medium | **yes** (arbitrary code) | maths, ML, engineering, signals |
| Jupyter (nbclient / papermill) | nbclient 0.11.0, papermill 2.7.0, ipykernel 7.4.0 | BSD-3 | `pip install nbclient nbformat ipykernel papermill` | `NotebookClient(nb, timeout=30, kernel_name="python3").execute()` | medium | **yes** | programming, data science, ML, any with code |
| SymPy | 1.14.0 (1.15 rc) | BSD-3 | `pip install sympy` (+ `lark` for LaTeX parsing) | worker process: `python -I sympyWorker.py job.json` | fast | yes (parse_expr uses eval; simplify can hang) | maths, physics, engineering |
| Graphviz | 16.1.1 | EPL-1.0 (OSS) | `brew install graphviz` | `dot -Tsvg in.dot -o out.svg` | fast | light (strip file attributes) | CS, biology, history, business |
| Mermaid | 12.3.0 | MIT | vendored JS (no install) | browser `mermaid.render()` with `securityLevel:"strict"` | fast (client) | browser only | all (flowcharts, timelines, sequences) |
| Anki export (genanki) | genanki 0.13.1; Anki 26.09.4 | MIT (genanki); AGPL-3.0 (Anki) | `pip install genanki` | Python API, writes `.apkg` | fast | no | all |
| Obsidian / Markdown export | Obsidian app is **NOT OSS** (freeware); JSON Canvas spec MIT | n/a (we only write files) | none | write files into a vault folder | fast | no | all |
| Pandoc | 3.14 | GPL-2.0+ | `brew install pandoc` | `pandoc --sandbox in.md -o out.docx --reference-doc ref.docx` | fast (docx/epub), medium (pdf) | `--sandbox` flag + runner | all (exports) |
| Typst | 0.15.1 | Apache-2.0 | `brew install typst` | `typst compile --root work tpl.typ out.pdf --input data=job.json` | fast | light (`--root`, no packages) | all (PDF handouts, maths) |
| LibreOffice | 26.8.3 | MPL-2.0 | `brew install --cask libreoffice` (~1 GB installed, unverified) | `soffice --headless -env:UserInstallation=file:///tmp/lo1 --convert-to pdf --outdir out in.pptx` | medium (2 to 5 s cold) | yes (macros in input files) | slides, documents |
| whisper.cpp | 1.8.6 | MIT | `brew install whisper-cpp` | `whisper-cli -m ggml-base.en.bin -f in.wav -otxt -of out` or `whisper-server` | fast (short clips) | no (no code) | languages, all (voice input) |
| faster-whisper | 1.2.1 | MIT | `pip install faster-whisper` | `WhisperModel("small", device="cpu", compute_type="int8")` | medium (CPU only on Mac) | no | fallback only |
| Tesseract | 5.5.4 | Apache-2.0 | `brew install tesseract tesseract-lang` | `tesseract page.png out -l eng --psm 6 txt` | fast/medium | no | all (scanned notes) |
| OCRmyPDF | 17.14.2 | MPL-2.0 | `brew install ocrmypdf` | `ocrmypdf --skip-text -l eng --sidecar out.txt in.pdf out.pdf` | slow (per long PDF) | no | all |
| Kiwix (kiwix-serve, libzim) | libzim (py) 4.1.0 | GPL-3.0 | macOS binaries from download.kiwix.org (unverified) or `pip install libzim` | `kiwix-serve -i 127.0.0.1 -p 8090 -b wiki.zim`; `GET /search?books.name=..&pattern=..&format=xml` | fast | no | humanities, history, sciences (source) |
| LanguageTool | 6.8 | LGPL-2.1+ | `brew install languagetool` (needs openjdk@17) | `languagetool-server --port 8081` then `POST /v2/check` | fast (warm) | no | languages, writing |
| LilyPond | 2.26.0 | GPL-3.0+ | `brew install lilypond` | `lilypond --svg -dno-point-and-click -o out tpl.ly` | medium (1 to 3 s, est.) | **yes** (Scheme can run shell) | music |
| abcjs | 6.7.3 | MIT | vendored JS | browser `ABCJS.renderAbc(el, abc)` + synth | fast | browser only | music |
| RDKit | 2026.9.2 | BSD-3 | `pip install rdkit` (arm64 wheels) | Python worker: SMILES → SVG / SDF | fast | light (timeouts, atom cap) | chemistry, biology |
| 3Dmol.js | 2.5.5 | BSD-3 | vendored JS | browser viewer of SDF/PDB/XYZ | fast | browser only | chemistry, biology |
| Leaflet + Natural Earth | Leaflet 1.9.4 (2.0 alpha); NE public domain | BSD-2; public domain | vendored JS + GeoJSON files | browser `L.geoJSON()` | fast | browser only | geography, history, economics |
| FFmpeg | 9.0.2 | GPL-3.0+ (brew build, x264/x265) | `brew install ffmpeg` | `ffmpeg -y -protocol_whitelist file -framerate 30 -i f_%04d.png -c:v h264_videotoolbox -b:v 4M out.mp4` | medium | light (protocol whitelist) | video export |
| R (Rscript) | 4.6.2 | GPL-2.0+ | `brew install r` | `Rscript --vanilla job.R` | medium | **yes** | statistics, economics, psychology, biology |

---

## 2. Corrections to PLAN_V3 found by this research

1. **Piper is no longer MIT (D8 is wrong).** The original `rhasspy/piper` (MIT) is superseded by
   `OHF-Voice/piper1-gpl`. Its engine is **GPL-3.0-or-later**, published on PyPI as `piper-tts` 1.8.0 with macOS
   arm64 wheels. Voices carry their own dataset licences. Lessac-derived voices, including the very common
   `en_US-lessac-medium`, are research-only and must not be used commercially.
   https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/LICENSING.md · https://pypi.org/project/piper-tts/
   Consequence: Learn Anything is free and local, so GPL is acceptable. Still, keep Piper behind a **process
   boundary**: run the CLI or `piper.http_server` as a subprocess and never `import piper` into the backend. That
   keeps the app's own licence unconstrained. Use a vetted voice allow-list (section 6).
2. **Kitten TTS: pin the 0.8 models, not KittenTTS 2.**
   - KittenTTS 0.8 (nano, micro, mini) uses Apache-2.0 code and Apache-2.0 weights.
     https://huggingface.co/KittenML/kitten-tts-mini-0.8
   - **KittenTTS 2** (1.7B parameters, voice cloning) uses the **Stellon Labs Community License**: revocable, a
     USD 1M revenue/funding cap, and an attribution requirement. It is **not open source**, so exclude it.
     https://huggingface.co/KittenML/kitten-tts-2
   - The PyPI name `kittentts` (0.1.3) is **not** the official package. Install the pinned GitHub release wheel
     `kittentts-0.8.1` and check its checksum.
3. **PhET licence changed on 29 Mar 2026.** Only the "historical" HTML simulations published before that date are
   CC BY 4.0. Newer simulations fall under different terms, which this pass could not read. Bundle only
   historical CC BY 4.0 builds with attribution, or link out. https://phet.colorado.edu/en/licensing/html
4. **GeoGebra is not free software as a product.**
   - The source code is EUPL-1.2.
   - The apps and installers carry a non-commercial licence.
   - The language files and docs are CC BY-NC-SA.
   - Exclude it, and use JSXGraph (MIT or LGPL) instead. https://www.geogebra.org/license
5. **Obsidian (the app) is proprietary freeware.** That is fine because we only write a Markdown folder and
   `.canvas` files (JSON Canvas 1.0, open spec), and never ship or call Obsidian.
6. **Supertonic 3 is OpenRAIL-M, which is not OSI open source.**
   - It has use-based restrictions that must be passed downstream.
   - These include a duty to disclaim machine-generated content and a ban on providing medical advice.
   - Recommendation: do not include it by default (section 6).
7. **LilyPond's old `-dsafe` mode is gone from current docs.** The 2.24+ usage manual says untrusted input must be
   sandboxed (`--jail` or a container), because `#(system "...")` runs shell commands.
   https://lilypond.org/doc/v2.24/Documentation/usage/command_002dline-usage
   Templates must forbid `#` and `$` Scheme escapes in model-filled fields.
8. **Template parameter passing (refines D6 and section 4).** For code templates (Blender, Manim, Octave, R,
   LilyPond), do **not** substitute `{{param}}` into source text. Write `params.json` next to the template; the
   template reads it at run time, and every value is validated by JSON Schema first. This removes the whole class
   of string-injection bugs. Keep `{{param}}` slots only for data formats, where the runner escapes values per
   format (DOT, ABC, Typst `sys.inputs`).

---

## 3. Integration entries

Each entry covers:
- **Lic**: licence
- **Inst**: install
- **Run**: headless run
- **I/O**: inputs and outputs
- **Time**: run time
- **Exec**: whether it executes code, and how to restrict it
- **Detect**: how to detect the install
- **Fail**: failure modes

### 3.1 Blender
- **Lic:** GPL-3.0. Our template scripts only drive Blender through subprocess and JSON, so there is no licence
  impact on the app.
- **Inst:**
  - `brew install --cask blender` installs 5.3.0 on Apple Silicon (macOS ≥13). Intel Macs get 4.5.16.
    https://formulae.brew.sh/cask/blender
  - Alternative: `pip install bpy==5.3.0`. It is Python **3.13 only**, a 255 MB arm64 wheel.
    https://pypi.org/project/bpy/
  - `bpy` allows a **warm worker process** (import once, render many jobs). It needs its own venv because of the
    pinned Python version.
- **Run:**
  `/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -noaudio --offline-mode -t 0 --python-exit-code 1 -P templates/turntable.py -- work/params.json work/out`
  - Flags verified on the 5.3 manual:
    - `-b` runs in the background.
    - `-P` runs a script.
    - `--python-exit-code` gives a non-zero exit on an exception.
    - `--factory-startup` skips the user's startup.blend.
    - `-Y` disables autoexec (it is the default).
    - `--offline-mode` disallows internet access.
    - `-noaudio` disables sound.
    - `-t` sets threads (0 = all).
    - Arguments after `--` reach `sys.argv`.
    - https://docs.blender.org/manual/en/latest/advanced/command_line/arguments.html
  - Also set `BLENDER_USER_CONFIG`, `BLENDER_USER_SCRIPTS` and `BLENDER_USER_DATAFILES` to an empty temp dir, so
    user add-ons never load.
- **Outputs:**
  - PNG still: `scene.render.filepath`, then `bpy.ops.render.render(write_still=True)`.
  - Turntable: render a PNG sequence, then encode with FFmpeg ourselves. Blender 5.x reworked the video output
    settings (`image_settings.media_type`, unverified), so avoiding Blender's own encoder keeps templates stable,
    allows cached frames, and allows low-res previews.
  - GLB: `bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', export_apply=True)` for the in-browser
    three.js viewer (`three` 0.187.0, MIT; GLTFLoader + OrbitControls).
  - **Prefer GLB to video**: export is about 1 s, the student can rotate it, and the files are small.
- **Engines, compared on a simple teaching scene, 960×540 still, M-series GPU (est.):**

| Engine | id for `scene.render.engine` | Still | 120-frame turntable | Look | Use for |
|---|---|---|---|---|---|
| Workbench | `BLENDER_WORKBENCH` | ~0.2 to 0.5 s | ~30 to 60 s | flat or matcap, outlines, X-ray | diagrams, previews, cross-sections |
| EEVEE | `BLENDER_EEVEE` (4.2+ "EEVEE Next"; the old `BLENDER_EEVEE_NEXT` id was renamed, unverified) | ~1 to 3 s (+5 to 20 s first shader compile) | ~2 to 5 min | real-time PBR, soft shadows | default final renders |
| Cycles (Metal GPU, 32 spp + OIDN denoise) | `CYCLES`, `cycles.device='GPU'` | ~4 to 15 s | ~10 to 30 min | path-traced | only on explicit request (glass, caustics) |

  - Blender startup with `--factory-startup` adds about 1 to 2 s (est.). Policy: preview with Workbench at 50%
    resolution, then do the final pass in EEVEE in the background.
  - On macOS, set the Cycles GPU device inside the template through
    `bpy.context.preferences.addons['cycles'].preferences`, call `get_devices()`, and set
    `compute_device_type='METAL'`. A known issue: background renders ignored a Metal preference set the wrong way.
    https://projects.blender.org/blender/blender/issues/114326
- **Exec:**
  - Blender runs Python, and `.blend` files can embed scripts and drivers. Run it in the sandbox.
  - Never open an untrusted `.blend` file.
  - The model never writes bpy code. Templates only.
  - Import only formats that are pure data (OBJ, STL, glTF) when a student supplies a mesh, and cap its size.
- **Detect:** in this order:
  1. `shutil.which("blender")`
  2. `/Applications/Blender.app/Contents/MacOS/Blender`
  3. `blender -b --factory-startup --version`, parsing the line `Blender 5.3.0`
- **Fail:**
  - First EEVEE shader compile is slow.
  - GPU out of memory, which shows up as a Metal error. Fall back to Workbench.
  - A template exception gives exit code 1 with a traceback on stderr; show the last line.
  - Missing fonts for text objects: bundle a TTF in the template dir.
  - Huge imported meshes: cap the vertex count.
  - Python version skew with `bpy`.

### 3.2 Manim Community Edition
- **Lic:** MIT. **Version** 0.22.1 needs Python ≥3.11. https://pypi.org/project/manim/
- **Inst:**
  - `brew install cairo pkg-config`, then `uv add manim`. Check with `manim checkhealth`.
    https://docs.manim.community/en/stable/installation/uv.html
  - Manim now encodes video through PyAV, so no separate ffmpeg binary is needed (unverified for 0.22; the install
    page does not list ffmpeg).
- **LaTeX:**
  - `Text` and `MarkupText` use Pango and need **no TeX**.
  - `MathTex` and `Tex` need a LaTeX install. MacTeX is about 5 GB. TinyTeX is the documented small option,
    about 100 to 250 MB with Manim's package list.
  - **No-TeX alternative:**
    1. Compile the formula with Typst: `typst compile f.typ f.svg`. Typst math syntax is close to LaTeX, and we
       can convert simple LaTeX.
    2. Load it with `SVGMobject("f.svg")`.
    3. The template falls back to this automatically when `latex` is not found.
  - A MathJax-based renderer exists only for ManimGL (`manimgl-mathjax`), not for CE.
- **Run:** `manim render -ql --format mp4 --media_dir work/media -o out tpl.py SceneName --progress_bar none -v WARNING`
  - Quality presets: `-ql` is 854×480 at 15 fps, `-qm` 720p30, `-qh` 1080p60.
  - `-s` saves the last frame as PNG; it is the fastest preview.
  - `--format` takes `png`, `gif`, `mp4`, `webm` or `mov`.
  - `-t` renders with transparency.
  - https://docs.manim.community/en/stable/guides/configuration.html
  - The template reads `params.json` from an environment variable or a fixed path in the work dir.
- **Time (est.):**
  - `-s` still: 1 to 3 s, including the 1 s import.
  - `-ql` 10 s scene: 5 to 15 s.
  - `-qh`: 4 to 10× longer.
  - Each `MathTex` costs about 0.3 to 1 s of LaTeX the first time; Manim caches compiled TeX by hash.
- **Exec:** Python. Sandbox it. Templates only. Model-filled LaTeX strings pass a **macro allow-list**:
  - Reject `\input`, `\include`, `\openin`, `\read`, `\write`, `\immediate`, `\catcode`, `\def`, `\csname`,
    `\usepackage` and `^^` escapes.
  - Cap the length at 300 characters.
  - TeX Live's restricted `\write18` is off by default, but still pass `-no-shell-escape`.
- **Detect:** `python -c "import manim; print(manim.__version__)"` in the tools venv. Check `latex` with
  `shutil.which`.
- **Fail:**
  - Missing cairo or pango gives a build error during pip install.
  - A LaTeX error prints the TeX log path; parse the first `!` line.
  - Very long scenes: enforce a duration cap.
  - Font differences across machines.

### 3.3 GNU Octave
- **Lic:** GPL-3.0. **Version** 11.3.0 on Homebrew, with arm64 bottles for Sonoma, Sequoia and Tahoe and 31
  runtime deps. https://formulae.brew.sh/formula/octave
- **Statistics package** 2.1.3 (13 Nov 2026), install with `pkg install -forge statistics`, provides:
  - `fitcnb` / `ClassificationNaiveBayes`, with DistributionNames `normal`, `kernel`, `mvmn` and `mn`, plus Prior,
    Cost, Width and Kernel options.
  - `fitgmdist` / `gmdistribution`, with CovarianceType full or diagonal, SharedCovariance, Replicates, Start (incl.
    `plus`), RegularizationValue, and Options.MaxIter/TolFun.
  - `kmeans`, `fitcknn`, `pca`, `cvpartition` and `confusionmat`.
  - https://gnu-octave.github.io/statistics/ · https://gnu-octave.github.io/statistics/fitcnb.html ·
    https://gnu-octave.github.io/statistics/fitgmdist.html
- **Run:** `octave-cli --norc --no-history --eval "pkg load statistics; set(0,'defaultfigurevisible','off'); run('job.m')"`.
  - Plot with `print(gcf,'-dpng','-r120','out/fig1.png')`.
  - Without a display, the `qt` toolkit renders invisible figures offscreen (unverified on macOS 26). Fallback:
    `graphics_toolkit gnuplot` (`brew install gnuplot`).
  - Detect the toolkit with `available_graphics_toolkits()` at install time.
- **Gaps with MATLAB that matter for ML coursework (est., verify per function):**
  - Prior/posterior output types differ: Octave computes in double, MATLAB returns single in places (documented
    on the fitcnb page).
  - `fitgmdist` with `MaxIter`=0 behaves differently (documented).
  - Random number streams differ from MATLAB's `rng`, so results never match MATLAB numerically. Tell students
    to compare shapes and accuracies, not exact numbers.
  - Some name-value options and display/plot helpers are missing or partial (`gscatter` options,
    `confusionchart`, `plotconfusion`, unverified).
  - Some `classdef` model methods may be missing (e.g. `crossval`, `compact`, unverified); check with
    `ismethod`.
  - `rng` support is partial (unverified).
  - The Deep Learning, Optimization and Signal toolboxes are absent or only partly covered by forge packages
    (`optim`, `signal`).
- **Exec:** arbitrary code. **OS sandbox mandatory**: no network, work dir only, CPU 30 s, memory 1 GB, output
  20 MB.
- **Detect:** `octave-cli --version`, then
  `octave-cli --eval "disp(any(strcmp('statistics',cellfun(@(p) p.name, pkg('list'),'UniformOutput',false))))"`.
- **Time (est.):**
  - Cold start: 0.5 to 1 s, plus 1 to 2 s for `pkg load statistics`.
  - Use a warm worker (`octave-cli` reading jobs from stdin) to cut that to under 0.1 s per job.
  - Fit plus plot of a small ML job: 1 to 3 s.
- **Fail:**
  - Forge package build needs compilers: run `pkg install` once at setup.
  - A figure toolkit that is missing headless gives an empty PNG; check the file size.
  - MATLAB-only syntax such as string arrays `"a"+"b"` or `arguments` blocks gives a parse error. Map these to a
    friendly "MATLAB-only feature" note.

### 3.4 Jupyter (nbclient, papermill)
- **Lic:** BSD-3. Versions: nbclient 0.11.0 (Jun 2026), papermill 2.7.0 (Feb 2026), ipykernel 7.4.0.
  https://pypi.org/project/nbclient/ · https://pypi.org/project/papermill/
- **Run:**
  - nbclient:
    `client = NotebookClient(nb, timeout=30, kernel_name="python3", allow_errors=True, resources={"metadata": {"path": workDir}})`,
    then `client.execute()`.
  - papermill, when a notebook template has a `parameters` cell:
    `papermill.execute_notebook(inPath, outPath, parameters=params, kernel_name="python3", execution_timeout=30)`.
    The kwarg name is unverified; check the docs.
  - Kernels: `ipykernel` (Python), `octave_kernel` 1.1.1 (BSD-3) for Octave, IRkernel for R.
- **I/O:** `.ipynb` in, executed `.ipynb` out. Collect `display_data` PNG and SVG and stdout per cell. Convert to
  HTML with `nbconvert` if needed.
- **Exec:** arbitrary code. The kernel process runs inside the sandbox, so the sandbox wraps the kernel launcher,
  not the app.
- **Detect:** `python -c "import nbclient, ipykernel"` and `jupyter kernelspec list --json`.
- **Time (est.):** kernel start 1 to 2 s. Keep one warm kernel per session with `jupyter_client.AsyncKernelManager`,
  and restart it after a timeout or every N jobs.
- **Fail:**
  - Kernel dies (OOM): report the cell index.
  - `CellTimeoutError`.
  - Missing package in the kernel env: install from an allow-list only, never at run time from the network.

### 3.5 SymPy
- **Lic:** BSD-3. **Version** 1.14.0 is stable; 1.15.0rc3 came out 17 Nov 2026. https://pypi.org/project/sympy/
- **Use:**
  - **Equivalence checking** of a student's step:
    1. `simplify(a - b) == 0`.
    2. If that is inconclusive, `a.equals(b)`.
    3. Then a numeric probe at random points.
  - `solve` / `solveset`, `diff`, `integrate`, `limit`, `series`, `Matrix` ops.
  - **Step-by-step integration:** `sympy.integrals.manualintegrate.integral_steps(f, x)` returns a rule tree. Render
    each rule as a step.
  - **LaTeX:** `latex(expr)` for output. Input via `sympy.parsing.latex.parse_latex(s, backend="lark")`, which needs
    `lark`; the ANTLR backend needs `antlr4-python3-runtime==4.11`.
  - Plots: `sympy.plot` (matplotlib) to PNG, or better, send sampled points to the app's own chart component.
- **Exec:**
  - `sympify` and `parse_expr` call **`eval`**, which is unsafe on untrusted strings (SymPy docs warn about this).
  - `simplify` and `integrate` can run for minutes.
  - So run in a **worker subprocess** with a 5 s timeout and a memory cap. Parse student input with `parse_latex`
    (lark) or a restricted tokenizer, never raw `sympify`.
- **Detect:** `import sympy`.
- **Fail:** timeouts on hard integrals (answer "could not verify"); assumptions issues (declare
  `symbols('x', real=True)`); parse errors on ambiguous notation.

### 3.6 Graphviz
- **Lic:** EPL-1.0 (OSS). **Version** 16.1.1. Install `brew install graphviz`. https://formulae.brew.sh/formula/graphviz
- **Run:** `dot -Tsvg in.dot -o out.svg`. Engines: `dot` for hierarchies, `neato` and `fdp` for networks, `circo`
  for cycles, `twopi` for radial layouts.
- **Python:** `graphviz` 0.21 (MIT) builds DOT safely with escaping.
- **Exec:** no code, but DOT attributes can read local files (`image`, `shapefile`, `imagepath`, `fontpath`).
  Build DOT from template JSON (nodes, edges, labels) ourselves; never accept raw DOT. Drop those attributes and
  cap node count at 200.
- **Time:** under 100 ms for teaching graphs (est.).
- **Detect:** `dot -V` (prints to stderr).
- **Fail:** layout explosion on dense graphs (cap edges); non-ASCII fonts (set `fontname="Helvetica"`).

### 3.7 Mermaid
- **Lic:** MIT. **Version** 12.3.0 (Nov 2026; bumped DOMPurify 3.4.17 for two advisories).
  https://github.com/mermaid-js/mermaid/releases
- **Run:** in the browser, from a vendored file: `mermaid.initialize({startOnLoad:false, securityLevel:"strict"})`,
  then `await mermaid.render(id, src)`.
  - `strict` is the default. It encodes HTML in labels and disables click callbacks (unverified for 12.x; keep it
    explicit).
  - Headless `@mermaid-js/mermaid-cli` 12.2.0 needs Puppeteer and Chromium, which is heavy. Only use it for
    exports, and prefer client rendering.
- **I/O:** Mermaid text in, SVG out. Diagram types: flowchart, sequence, class, state, ER, gantt, timeline, mindmap,
  pie, quadrant, xychart, sankey.
- **Exec:** none. Validate with `mermaid.parse(src)` and give the error back to the model for one repair round.
- **Detect:** always available (vendored).
- **Fail:** parse errors from unquoted special characters in labels. The template layer quotes all labels.

### 3.8 Anki (genanki; AnkiConnect alternative)
- **Lic:** genanki is MIT (0.13.1). Anki is AGPL-3.0 (26.09.4 via `brew install --cask anki`).
  https://github.com/kerrickstaley/genanki
- **Use:** `Model(modelId, name, fields, templates)`, `Note(model, fields, guid)`, `Deck(deckId, name)`,
  `Package(deck, media_files=[...]).write_to_file("x.apkg")`. Cloze uses `genanki.CLOZE_MODEL` with 2 fields.
- **Rules:**
  - Hard-code model and deck IDs once, from `random.randrange(1<<30, 1<<31)`; we derive them from a hash of the
    module id.
  - Give notes **stable GUIDs** (`genanki.guid_for(moduleId, itemId)`), so re-export updates cards instead of
    duplicating them.
  - HTML-escape fields.
  - Media basenames must be unique.
- **AnkiConnect** (add-on 2055492159, unverified licence) works only while Anki is running and listens on
  `http://127.0.0.1:8765`. Use it for an optional "send to Anki now". Default is the `.apkg` file.
- **Exec:** none. **Time:** under 0.5 s for 500 cards (est.).
- **Detect:** `import genanki`; AnkiConnect with `POST {"action":"version","version":6}`.
- **Fail:** duplicate notes after an ID change; MathJax in Anki uses `\(...\)`, not `$...$`, so convert.

### 3.9 Obsidian / Markdown export
- **Lic:** the app is proprietary freeware, and we never call it. JSON Canvas 1.0 is an open spec.
  https://jsoncanvas.org/spec/1.0/
- **Format:**
  - One folder (the vault) with `.md` files and YAML frontmatter (`tags`, `aliases`, `created`, `source`).
  - Links: `[[Note]]`, `[[Note#Heading]]`, `[[Note|label]]`. Embeds: `![[image.png]]`.
  - Callouts: `> [!tip]`. Maths: `$...$` and `$$...$$`. Mermaid code blocks render natively.
  - Canvas (`.canvas`) has `nodes[]`, each `{id,type:text|file|link|group,x,y,width,height,color?}`, and
    `edges[]` `{id,fromNode,toNode,fromSide?,toSide?,toEnd?,label?}`.
- **Use:** export a module as a vault: one note per unit, a concept map as `.canvas`, and an `Index.md` of links.
- **Exec:** none. **Detect:** n/a (always available). **Fail:** file-name collisions; sanitise `/\:*?"<>|#^[]`.

### 3.10 Pandoc
- **Lic:** GPL-2.0+ (a subprocess, so fine). **Version** 3.14. https://formulae.brew.sh/formula/pandoc
- **Run:**
  - docx: `pandoc --sandbox -f markdown -t docx --reference-doc=ref.docx -o out.docx in.md`.
  - epub: `-t epub3`.
  - pptx: `-t pptx --reference-doc ref.pptx`.
  - PDF: `--pdf-engine=typst`, which avoids TeX, or `weasyprint` (70.0, BSD) from HTML.
  - `--sandbox` stops readers and writers from touching any file except the inputs (pandoc ≥2.15, unverified).
  - **Never pass `--lua-filter` or `--filter` from model input**; our own vetted Lua filters only.
- **Time (est.):** docx 0.2 to 0.5 s; PDF via typst under 1 s; PDF via LaTeX 3 to 10 s.
- **Detect:** `pandoc --version`.
- **Fail:** missing PDF engine; raw LaTeX in Markdown breaks the typst path. Use `-f markdown-raw_tex`.

### 3.11 Typst
- **Lic:** Apache-2.0. **Version** 0.15.1. https://formulae.brew.sh/formula/typst
- **Run:** `typst compile --root work work/tpl.typ out.pdf --input data=job.json` (also `.png --ppi 144`, `.svg`).
  - Templates read params with `json(sys.inputs.data)`.
  - `--root` restricts file reads to the work dir.
  - Package imports (`@preview/...`) download from the network. Vendor any packages and set
    `--package-cache-path`, or forbid `#import "@` in templates.
- **Exec:** Typst is a sandboxed language: no shell, no network except package fetches. Light restriction is
  enough.
- **Time:** about 50 to 300 ms for a few pages (est.). `typst watch` or the Rust library keeps it warm.
- **Detect:** `typst --version`.
- **Fail:** font fallback (bundle fonts with `--font-path`); syntax errors in model-filled text. Escape them: values
  come from JSON, so they are never parsed as markup unless passed to `eval`, which templates never do.

### 3.12 LibreOffice (headless conversion)
- **Lic:** MPL-2.0. **Version** 26.8.3 (`brew install --cask libreoffice`). https://formulae.brew.sh/cask/libreoffice
- **Run:** `/Applications/LibreOffice.app/Contents/MacOS/soffice --headless --norestore -env:UserInstallation=file:///tmp/lo-<job> --convert-to pdf --outdir out in.pptx`.
  - A separate profile per job allows parallel runs and isolation.
  - Warm alternative: `unoserver` 3.7 (MIT) keeps one `soffice` running, then
    `unoconvert --convert-to pdf in.docx out.pdf`.
- **Use:** pptx/docx/odp to PDF (thumbnails for ingest), and xlsx to csv.
- **Exec:** documents can carry macros. The default security does not run them headless, but run the conversion
  in the sandbox anyway.
- **Time (est.):** cold 2 to 5 s per file; warm with unoserver 0.3 to 1 s.
- **Detect:** the `soffice` path, then `--version`.
- **Fail:** a stuck process holding the profile lock (kill by PID after the timeout); font substitution changes the
  layout.

### 3.13 whisper.cpp vs faster-whisper
- **whisper.cpp**
  - Licence MIT; brew `whisper-cpp` 1.8.6 with an arm64 bottle. Binaries are `whisper-cli` and `whisper-server`
    (an OpenAI-like `/inference`). https://github.com/ggml-org/whisper.cpp · https://formulae.brew.sh/formula/whisper-cpp
  - Metal GPU is used by default on Apple Silicon. An optional Core ML encoder (ANE) is over 3× faster than CPU.
    The first run compiles the model, which is slow.
  - Models on disk: tiny 75 MiB, base 142 MiB, small 466 MiB, medium 1.5 GiB, large 2.9 GiB. `large-v3-turbo`
    and quantised (`q5_0`, `q8_0`) builds exist.
  - VAD: `--vad -vm silero...`.
  - Input must be 16 kHz WAV (convert with ffmpeg).
  - Encoder times on an M1 Ultra (Metal + Core ML): base 34 ms, small 115 ms, medium 347 ms, large-v3-turbo q8_0
    618 ms. https://github.com/ggml-org/whisper.cpp/issues/89
  - Practical: a 10 s utterance with `base.en` or `small.en` returns in under 1 s on M-series (est.).
- **faster-whisper**
  - Licence MIT, 1.2.1. CTranslate2 has **no Metal backend**, so it is CPU only on Mac. Example: small int8 on an
    i7-12700K took 1m42s for 13 min of audio. https://github.com/SYSTRAN/faster-whisper
- **Recommendation:**
  - Use **whisper.cpp** through `whisper-server` (warm, model loaded once) on 127.0.0.1.
  - Default model: `base.en` (q5) for push-to-talk; `small` for multilingual language practice; `large-v3-turbo`
    optional.
  - `mlx-whisper` 0.4.3 (MIT) is a Python-native Metal alternative.
- **Exec:** none (data only). **Detect:** `which whisper-cli` and the model file present.
- **Fail:** wrong sample rate; hallucinated text on silence (enable VAD); first Core ML compile takes minutes.

### 3.14 Tesseract vs OCRmyPDF
- **Tesseract:** Apache-2.0, 5.5.4. `brew install tesseract` ships only eng and osd; `brew install tesseract-lang`
  adds all other languages. https://formulae.brew.sh/formula/tesseract
  - Run `tesseract in.png stdout -l eng+fra --psm 6`. Output formats: `txt`, `hocr`, `tsv`, `pdf`.
  - About 0.5 to 2 s per 300-dpi page (est.).
- **OCRmyPDF:** MPL-2.0, 17.14.2. It wraps Tesseract, Ghostscript, qpdf and unpaper.
  https://formulae.brew.sh/formula/ocrmypdf
  - Run `ocrmypdf --skip-text --jobs 4 -l eng --sidecar out.txt in.pdf out.pdf`. It adds a text layer and keeps
    the page images.
- **Recommendation:**
  - Use OCRmyPDF for scanned PDFs at ingest (a background job) and Tesseract for single images and photos.
  - Use a VLM (glm-ocr, per RESEARCH.md) for formulas and handwriting, where Tesseract is weak.
- **Exec:** none. **Detect:** `tesseract --version`, `tesseract --list-langs`, `ocrmypdf --version`.
- **Fail:** low-DPI photos (upscale to 300 dpi); a wrong `--psm`; Ghostscript errors on broken PDFs.

### 3.15 Kiwix
- **Lic:** GPL-3.0 (kiwix-tools, libzim). https://github.com/kiwix/kiwix-tools · https://en.wikipedia.org/wiki/Kiwix
- **Sizes:** English Wikipedia was **110 GB** with pictures (maxi), **57 GB** without pictures (nopic) and
  **7.4 GB** for the "introduction only" mini, as of 13 Nov 2024 (Wikipedia citing Kiwix). Kiwix's own FAQ says
  nopic is about 75% smaller than maxi and mini about 95% smaller (2026). https://get.kiwix.org/en/faq/
  - Current 2026 files will be somewhat larger. Read the exact size from the OPDS catalogue at download time
    (`/catalog/v2/entries?name=wikipedia_en_all&lang=eng`).
  - Smaller picks: `wikipedia_en_top_*`, `wikipedia_en_simple_all_*`, and subject ZIMs (Wikibooks, Wikiversity,
    LibreTexts, PhET, ...) (unverified names).
- **Run:** `kiwix-serve -i 127.0.0.1 -p 8090 -b -m wikipedia_en_all_nopic_2026-xx.zim`.
  - Search: `GET /search?books.name=<zim>&pattern=<q>&format=xml&pageLength=10` (`content=` is legacy).
  - Suggest: `/suggest?content=<zim>&term=<q>&count=10` (JSON).
  - Article: `/content/<zim>/<path>`; raw: `/raw/<zim>/content/<path>`.
  - Catalogue: `/catalog/v2/entries`.
  - `-b` blocks external links; `-t` sets threads; `-s` sets the search limit.
  - https://kiwix-tools.readthedocs.io/en/latest/kiwix-serve.html
  - In-process alternative: `pip install libzim` (4.1.0, GPL-3.0) has `Archive`, `Searcher` and
    `SuggestionSearcher`, with no server. Keep it in a subprocess for licence separation.
- **Install:** official macOS binaries from download.kiwix.org/release/kiwix-tools (not reachable this pass,
  unverified). No Homebrew formula was found (the formula page errored).
- **Exec:** none. **Time:** full-text search 20 to 200 ms (est.).
- **Detect:** `kiwix-serve -V` and ZIM files in `data/zim/`.
- **Fail:** a ZIM without a full-text index (search returns nothing, so use suggest); disk space; a half-finished
  download (verify the checksum).

### 3.16 LanguageTool
- **Lic:** LGPL-2.1+. **Version** 6.8; brew installs `languagetool`, `languagetool-server` and
  `languagetool-gui`, with openjdk@17. https://formulae.brew.sh/formula/languagetool
- **Run:** `languagetool-server --port 8081 --public false` (unverified flag), then
  `POST /v2/check` with `language=en-GB&text=...`, which returns JSON `matches[]` (offset, length, message,
  replacements, rule.id).
- The optional n-gram data (English about 8 GB) improves confusion-pair detection. Disable it by default.
- `language_tool_python` is GPL-3.0; do not import it. Call the HTTP API ourselves.
- **Time (est.):** JVM start 3 to 6 s, so keep it warm. The first check is about 1 s, then 50 to 300 ms per
  paragraph. Memory 0.5 to 1 GB.
- **Detect:** `which languagetool-server` and `GET /v2/languages`.
- **Fail:** Java missing; slow first request; false positives on technical text. Let assistants filter by rule
  category.

### 3.17 LilyPond and abcjs
- **LilyPond:** licence GPL-3.0+ (docs GFDL, fonts OFL), 2.26.0, `brew install lilypond`.
  https://formulae.brew.sh/formula/lilypond
  - Run `lilypond --svg -dno-point-and-click -dcrop -o out/score tpl.ly`, or `--png -dresolution=150`. MIDI comes
    from a `\midi {}` block.
  - **Exec:** Guile Scheme (`#(system ...)`) runs shell commands. The docs require a sandbox (jail or container)
    for untrusted input. https://lilypond.org/doc/v2.24/Documentation/usage/command_002dline-usage
  - Our rule: model-filled fields accept only the note-token grammar
    `^[a-gr](is|es|isis|eses)?[',]*\d*\.?(~|\(|\))?$` plus whitelisted commands (`\clef`, `\key`, `\time`, `\tempo`
    with enum values). Reject any `#` or `$`. Run in the sandbox.
  - Time: 1 to 3 s per small score (est., Guile start).
- **abcjs:** licence MIT, 6.7.3. In the browser, `ABCJS.renderAbc("el", abc, {responsive:"resize"})`;
  `ABCJS.synth.CreateSynth` gives playback with soundfont samples, which must be vendored for offline use.
  - No code execution.
  - It is the default for interactive exercises. LilyPond is for print-quality engraving and export.
- **Detect:** `lilypond --version`; abcjs is always available.

### 3.18 RDKit and 3Dmol.js
- **RDKit:** BSD-3, 2026.9.2 (11 Nov 2026), macOS arm64 wheels for CPython 3.10 to 3.15. Intel Mac wheels are
  no longer built. https://pypi.org/project/rdkit/
  - `Chem.MolFromSmiles` → `rdMolDraw2D.MolDraw2DSVG` gives a 2D SVG.
  - `AllChem.EmbedMolecule(AddHs(m), randomSeed=7)` + `MMFFOptimizeMolecule` → `MolToMolBlock` gives 3D SDF.
  - Descriptors: MW, logP, TPSA, H-bond donors and acceptors, rings.
  - `RDKit.js` (MinimalLib WASM, BSD-3) can do 2D drawing in the browser.
- **3Dmol.js:** BSD-3, 2.5.5. Vendored. `$3Dmol.createViewer(el).addModel(sdf,"sdf")`, then
  `setStyle({}, {stick:{}})`. Formats: pdb, sdf, mol2, xyz, cif, cube.
- **Exec:** none. Limits: SMILES up to 200 characters, heavy atoms up to 100, embedding timeout 5 s (embedding can
  fail or loop on cages).
- **Detect:** `import rdkit`.
- **Fail:** an invalid SMILES returns None (ask the model to repair); embedding fails (try `useRandomCoords=True`).

### 3.19 Leaflet and Natural Earth (offline maps)
- **Leaflet:** BSD-2, 1.9.4 stable on npm (2.0 is in alpha, unverified). Vendor `leaflet.js` and `leaflet.css`.
- **Natural Earth:** public domain. The 1:110m admin-0 countries are about 1 MB as GeoJSON; 1:50m is about 5 to
  10 MB (unverified). Bundle 110m; 50m is an optional download.
- **Offline basemap:** use no tile server. Draw the country polygons as the base layer (`L.geoJSON`) on a plain
  background, then add teaching layers (points, routes, choropleths) from template params.
- **Exec:** none. **Fail:** projection expectations (Leaflet uses Web Mercator, so polar areas are distorted; say so
  in the guide).

### 3.20 FFmpeg
- **Lic:** the brew build is GPL-3.0+ (x264, x265, SVT-AV1, libvpx enabled). It is a subprocess only.
  9.0.2. https://formulae.brew.sh/formula/ffmpeg
- **Recipes:**
  - Frames to MP4 (fast, hardware):
    `ffmpeg -y -protocol_whitelist file -framerate 30 -i f_%04d.png -c:v h264_videotoolbox -b:v 4M -pix_fmt yuv420p -movflags +faststart out.mp4`
  - Quality (software): `-c:v libx264 -crf 22 -preset veryfast`.
  - Add narration: `-i voice.wav -c:a aac -b:a 128k -shortest`.
  - Poster frame: `-ss 1 -frames:v 1 poster.jpg`.
  - GIF: `-vf "fps=12,scale=640:-1:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse"`.
- **Exec:** none, but playlists (concat, HLS) can reference URLs and local files. Always pass
  `-protocol_whitelist file`, and generate concat lists ourselves with `-safe 1`.
- **Time (est.):** 120 frames at 960×540 with VideoToolbox in under 2 s.
- **Detect:** `ffmpeg -version`.

### 3.21 R (Rscript)
- **Lic:** GPL-2.0+. 4.6.2 via `brew install r` (or the CRAN pkg). https://formulae.brew.sh/formula/r
- **Run:** `Rscript --vanilla job.R`. Plots with `png("out.png", 1200, 800, res=150, type="cairo")` or `svg()`.
  Templates read params with `jsonlite::fromJSON("params.json")`.
- **Exec:** arbitrary code, so use the sandbox. Install packages at setup time from a fixed list (`jsonlite`,
  `ggplot2`), never at run time.
- **Time (est.):** start 0.2 to 0.4 s; with `library(ggplot2)` 1 to 2 s; a warm `Rserve` (GPL-2) is possible but
  optional.
- **Detect:** `Rscript --version`.
- **Fail:** missing package; Quartz device errors headless (force `type="cairo"`).

---

## 4. Template libraries (model fills parameters only)

Conventions for every template:
- A header block lists the `params` JSON Schema.
- Strings use a `label` pattern: `^[\p{L}\p{N} .,;:'()+\-=/%°]{1,60}$`.
- Colours are `^#[0-9a-fA-F]{6}$`.
- Numbers have min and max.
- Arrays have `maxItems`.
- Formula fields use the `latexSafe` validator (allow-list, ≤300 chars).
- Every template has a `preview` and a `final` quality preset. The cache key is
  `sha256(toolId, template, templateVersion, canonicalJson(params), quality)`.

### 4.1 Blender (output: PNG still, PNG-sequence turntable → MP4, GLB)
| # | Template | Teaches | Subjects | Parameters (type, range) | Output |
|---|---|---|---|---|---|
| 1 | `primitiveTurntable` | shapes, volume, surface | maths, art | shape enum{cube,sphere,cylinder,cone,torus,prism,pyramid}, dims[3] 0.1–10, colour, wireframe bool, showAxes bool, frames 24–240 | turntable MP4 + GLB |
| 2 | `crossSection` | inside a solid; slicing a plane through it | maths, biology, engineering | shape enum (incl. `cellModel`, `earthLayers`, `heartSimple`), planeAxis enum{x,y,z}, planeOffset −1..1, cutawayColour | PNG still + GLB |
| 3 | `vectorField3d` | vector fields, flux | physics, maths | field enum{uniform,radial,curl,dipole,saddle}, gridN 3–9, scale 0.1–2, colourByMagnitude bool | PNG + GLB |
| 4 | `surfacePlot` | functions z=f(x,y), gradients | maths, ML | surface enum{paraboloid,saddle,ripple,gaussian,rosenbrock,himmelblau}, range 1–10, resolution 16–128, contourLines 0–20, markPoint [x,y] optional | PNG + GLB |
| 5 | `molecularBallStick` | 3D molecular geometry | chemistry | sdfRef (artefact id from RDKit), atomScale 0.2–1, bondRadius 0.05–0.3, labels bool | turntable + GLB |
| 6 | `solarSystemScale` | orbits, relative sizes | physics, geography | bodies subset enum[], scaleMode enum{true,compressed}, showOrbits bool, frames 48–240 | MP4 |
| 7 | `crystalLattice` | unit cells | chemistry, materials | lattice enum{sc,bcc,fcc,hcp,nacl,diamond}, repeats 1–4, atomColours[2], showCell bool | PNG + GLB |
| 8 | `terrainFromFunction` | contour maps, relief | geography | preset enum{valley,volcano,ridge,delta,glacierU}, verticalExaggeration 1–5, contourInterval 0–50, waterLevel 0–1 | PNG + GLB |
| 9 | `explodedAssembly` | parts of a mechanism | engineering, art | preset enum{gearPair,pulley,lever,bicycleHub,pistonCrank}, explode 0–1, labelParts bool | turntable + GLB |
| 10 | `lightingStudy` | key/fill/rim lighting, colour temperature | art, photography, physics of light | subject enum{bust,sphere,cube,teapot}, keyAngle 0–180, keyKelvin 2000–9000, fillRatio 0–1, rim bool, engine enum{workbench,eevee} | 2×2 PNG contact sheet |
| 11 | `geometricTransform` | rotation, reflection, scaling, matrices | maths | matrix[3][3] −3..3, shape enum, steps 10–60 | MP4 + GLB pair |
| 12 | `anatomyPlaceholderLabels` | labelled parts (simple primitives, not medical-grade) | biology | preset enum{plantCell,animalCell,neuron,leafSection}, highlight enum part | PNG + GLB |

### 4.2 Manim (output: MP4 at `-ql`/`-qm`, PNG last frame, GIF)
| # | Template | Teaches | Subjects | Parameters | Output |
|---|---|---|---|---|---|
| 1 | `functionGraphTransform` | f(x) → a·f(b(x−h))+k | maths | base enum{x^2,x^3,sin,cos,exp,ln,abs,sqrt}, a −5..5, b −5..5, h −5..5, k −5..5, xRange[2] | MP4 + last frame |
| 2 | `derivativeTangent` | slope of tangent, limit of secant | maths | function enum or `latexSafe` polynomial (deg ≤4), x0, hStart 0.1–3 | MP4 |
| 3 | `riemannSum` | integrals as area | maths | function enum, a, b, nList[] 1–100 (≤5 values), method enum{left,right,mid,trap} | MP4 |
| 4 | `matrixTransform2d` | linear maps, eigenvectors | maths, ML | matrix[2][2] −4..4, showEigen bool, showUnitSquare bool | MP4 |
| 5 | `gradientDescent2d` | optimisation, learning rate | ML | surface enum{bowl,elongated,rosenbrock,saddle}, lr 0.001–1, start[x,y], steps 5–60, momentum 0–0.99 | MP4 |
| 6 | `kmeansSteps` | k-means assign/update | ML, statistics | k 2–6, points 20–200, seed int, iterations 1–10, spread 0.2–2 | MP4 |
| 7 | `gaussianMixture1d` | mixture densities, responsibilities | ML, statistics | components ≤4 of {mean −5..5, sd 0.2–3, weight 0–1}, showResponsibility bool | MP4 |
| 8 | `sortingAlgorithm` | algorithm steps | CS | algorithm enum{bubble,insertion,selection,merge,quick,heap}, values[] 4–16 ints 1–99 | MP4 |
| 9 | `graphTraversal` | BFS, DFS, Dijkstra | CS | nodes ≤12 labels, edges ≤24 {a,b,w 1–20}, algorithm enum, start node | MP4 |
| 10 | `projectileMotion` | kinematics | physics | v0 1–50, angle 5–85, g enum{earth,moon,mars}, drag bool, showVectors bool | MP4 |
| 11 | `waveSuperposition` | interference, beats, standing waves | physics, music | waves ≤3 {amp 0–2, freq 0.2–5, phase 0–2π, dir ±1}, mode enum{travel,standing} | MP4 |
| 12 | `equationSteps` | algebra step-by-step (morphs between lines) | maths | steps[] 2–8 `latexSafe`, highlight per step optional, pause 0.5–3 | MP4 |
| 13 | `probabilityTree` | conditional probability, Bayes | statistics, ML | levels 1–3, branch labels and probabilities (sum to 1 checked), highlightPath | MP4 + PNG |
| 14 | `unitCircleTrig` | sin/cos from the circle | maths | angleStart, angleEnd, showGraphs enum{sin,cos,tan,all} | MP4 |

### 4.3 Graphviz (output: SVG; DOT is generated by the runner from JSON)
| # | Template | Teaches | Subjects | Parameters | Output |
|---|---|---|---|---|---|
| 1 | `conceptMap` | concept relations | all | nodes ≤40 {id,label,group}, edges ≤80 {from,to,label}, layout enum{dot,neato,fdp} | SVG |
| 2 | `decisionTree` | classification trees, decisions | ML, business | tree ≤31 nodes {question / leaf class, count}, direction enum{TB,LR} | SVG |
| 3 | `stateMachine` | FSA, protocols | CS | states ≤20, start, accepting[], transitions ≤60 {from,to,symbol} | SVG |
| 4 | `familyTree` | genealogy, inheritance | history, biology | people ≤60 {id,name,born,died}, unions ≤30, traitShading optional | SVG |
| 5 | `dependencyGraph` | prerequisites, build order | CS, study planning | items ≤50, dependsOn edges, highlightPath | SVG |
| 6 | `binaryTree` | BST, heap, recursion trees | CS | values[] ≤31 or explicit tree, kind enum{bst,heap,expression}, highlight[] | SVG |
| 7 | `networkGraph` | undirected/weighted graphs | CS, maths | nodes ≤40, edges ≤100 {a,b,w}, showWeights bool, engine enum{neato,circo} | SVG |
| 8 | `orgChart` | organisational hierarchy | business | roles ≤40 {id,title,reportsTo} | SVG |
| 9 | `causeEffect` | causes of an event (fishbone-like) | history, science | effect label, categories ≤6 each with causes ≤6 | SVG |
| 10 | `foodWeb` | energy flow | biology, geography | species ≤30 {id,label,trophicLevel 1–5}, eats edges | SVG |
| 11 | `neuralNetDiagram` | layer architecture | ML | layers ≤6 {name, units 1–8 drawn, kind enum}, showWeights bool | SVG |
| 12 | `parseTree` | grammar, sentence structure | languages, CS | bracketed tree string validated by grammar `^[\[\]\w ]+$` | SVG |

### 4.4 Mermaid (browser, SVG)
| # | Template | Teaches | Subjects | Parameters | Output |
|---|---|---|---|---|---|
| 1 | `processFlow` | algorithms, procedures | all | steps ≤25 {id,label,kind enum{start,step,decision,end}}, links {from,to,label} | flowchart SVG |
| 2 | `timeline` | chronology | history | events ≤30 {year,label}, sections optional | timeline |
| 3 | `sequence` | message passing, protocols | CS, biology (signalling) | actors ≤8, messages ≤40 {from,to,text,kind enum{sync,async,reply}} | sequence diagram |
| 4 | `classDiagram` | OOP design | CS | classes ≤12 {name, attrs[], methods[]}, relations enum | class diagram |
| 5 | `erDiagram` | data modelling | CS, business | entities ≤10, relationships with cardinality enum | ER diagram |
| 6 | `mindmap` | topic overview | all | root, children up to 3 levels ≤40 nodes | mindmap |
| 7 | `gantt` | study or project plan | study skills, business | tasks ≤30 {name, start date, days 1–60, after?} | gantt |
| 8 | `stateDiagram` | life cycles, states | CS, biology | states ≤15, transitions ≤30 | state diagram |
| 9 | `quadrant` | 2×2 analysis (e.g. effort/impact, SWOT-like) | business | axes labels, points ≤15 {label,x 0–1,y 0–1} | quadrant chart |
| 10 | `pieShare` | proportions | statistics, economics | slices ≤8 {label,value>0} | pie |
| 11 | `xyChart` | simple bar/line | statistics | xLabels ≤20, series ≤3 numeric | xy chart |
| 12 | `sankey` | flows (energy, money) | economics, physics | links ≤30 {source,target,value>0} | sankey |

### 4.5 Music: LilyPond (print/export) and abcjs (interactive), shared parameter schemas
| # | Template | Teaches | Parameters | LilyPond output | abcjs output |
|---|---|---|---|---|---|
| 1 | `scale` | major/minor/modal scales | tonic enum (15 keys), mode enum{major,naturalMinor,harmonicMinor,melodicMinor,dorian,…}, octaves 1–2, clef enum, direction enum | SVG + MIDI | score + playback |
| 2 | `intervalDrill` | intervals | root note, intervals[] ≤12 enum{m2..P8}, harmonic bool | SVG | score + play each |
| 3 | `chordProgression` | harmony, Roman numerals | key, progression[] ≤16 enum{I,ii,iii,IV,V,V7,vi,vii°,…}, voicing enum{close,open,SATB}, showNumerals bool | SVG + MIDI | score + playback |
| 4 | `rhythmPattern` | rhythm reading | time enum{2/4,3/4,4/4,6/8}, bars 1–8, durations[] tokens from enum, tempo 40–200 | SVG | score + metronome |
| 5 | `melodyFromNotes` | dictation, sight-reading | key, time, notes[] ≤64 (validated note tokens), tempo | SVG + MIDI | score + playback |
| 6 | `keySignatureCircle` | circle of fifths | highlightKey, showRelativeMinors bool | SVG | n/a (SVG from LilyPond) |
| 7 | `cadenceTypes` | perfect/plagal/imperfect/interrupted | key, cadence enum, voicing | SVG + MIDI | score + playback |
| 8 | `clefReading` | note names on staves | clef enum{treble,bass,alto,tenor}, range enum, count 4–16, seed | SVG | quiz staff |
| 9 | `arpeggio` | broken chords | chord root, quality enum{maj,min,dim,aug,dom7,maj7,min7}, inversion 0–3, octaves 1–2 | SVG | score + playback |
| 10 | `twoPartCounterpoint` | species counterpoint | cantus[] ≤16 note tokens, species 1–4, key | SVG + MIDI | score |
| 11 | `transposition` | transposing instruments | source notes ≤32, from key, interval enum, instrument enum{Bb clarinet, F horn, Eb alto sax} | SVG pair | two staves |
| 12 | `ornamentGlossary` | trills, mordents, turns | ornament enum, note, tempo | SVG + MIDI | score + playback |

### 4.6 Pandoc (exports; templates are reference docs plus our Lua filters, not model code)
| # | Template | Purpose | Parameters | Output |
|---|---|---|---|---|
| 1 | `studyNotesDocx` | unit notes for Word | moduleId, units[] , includeQuizzes bool, includeAnswers enum{none,end,inline}, fontSize 10–14 | .docx |
| 2 | `revisionSheetPdf` | 1–2 page summary | units[], maxPages 1–2, columns 1–2 | PDF (typst engine) |
| 3 | `flashcardPrint` | printable cut-out cards | cards from module, perPage enum{8,10,12}, duplex bool | PDF |
| 4 | `epubBook` | read on e-reader | units[], cover title, includeImages bool | .epub |
| 5 | `slidesPptx` | presentation from a unit | unitId, slideCount 5–30, speakerNotes bool | .pptx |
| 6 | `essayPlan` | writing scaffold | title, sections[] ≤10 {heading, bulletPrompts[]} | .docx |
| 7 | `labWorksheet` | practical worksheet | aim, method steps ≤15, tableColumns ≤8, rows 3–20 | .docx / PDF |
| 8 | `glossary` | term list | terms[] ≤200 {term, definition}, sort enum{alpha,unit} | .docx / PDF |
| 9 | `examPaper` | mock exam | questions[] with marks, timeMinutes 10–180, answerSpace enum | PDF + separate marking scheme |
| 10 | `readingList` | sources with citations | items[] (title, author, year, url/offline id), style enum{harvard,apa,mla} (CSL bundled) | .docx |
| 11 | `obsidianToDocx` | convert an exported vault note set | noteIds[] | .docx |

### 4.7 Typst (fast PDF/PNG; params via `sys.inputs`)
| # | Template | Teaches / purpose | Subjects | Parameters | Output |
|---|---|---|---|---|---|
| 1 | `formulaCard` | one formula, named symbols, units | maths, physics | formula (typst math or converted latexSafe), symbols[] ≤10 {sym, meaning, unit} | PNG/SVG card |
| 2 | `workedExample` | worked example then faded steps | maths, stats, physics | problem, steps[] ≤10 {line, reason}, fadeFrom 0–10 | PDF |
| 3 | `cornellNotes` | note layout | all | cues[], notes[], summary | PDF |
| 4 | `conceptGrid` | compare/contrast table | all | rows ≤12, cols ≤5, cell text ≤120 chars | PDF/PNG |
| 5 | `timelineStrip` | horizontal timeline | history | events ≤25 {year,label}, start, end | PDF/PNG |
| 6 | `vocabSheet` | words + IPA + example | languages | entries ≤60 {word, ipa?, gloss, example}, columns 1–3 | PDF |
| 7 | `periodicTableHighlight` | element groups | chemistry | highlight enum{group,period,block,metals,...} or symbols[] | PNG/PDF |
| 8 | `truthTable` | logic | CS, maths | variables ≤5 names, expression (validated boolean grammar) | PNG/PDF |
| 9 | `certificate` | module completion | all | name (local only), module title, date | PDF |
| 10 | `examCoverSheet` | timed practice header | exam coach | title, minutes, marks, instructions[] | PDF |
| 11 | `matrixDisplay` | matrices step by step | maths, ML | matrices ≤4 each ≤6×6 numbers, operations[] enum | PNG |
| 12 | `chemEquation` | balanced equations | chemistry | reactants[], products[] (formula grammar `^[A-Z][a-z]?\d*(...)$`), conditions | PNG |

### 4.8 Octave (sandboxed; templates are vetted `.m` files reading `params.json` with `jsondecode`)
| # | Template | Teaches | Parameters | Output |
|---|---|---|---|---|
| 1 | `gaussianData2d` | generating class data (parallel to lab GenerateGaussianData) | classes 2–4, n 20–500, means[], covs[] (SPD checked), seed | CSV + scatter PNG |
| 2 | `naiveBayesDemo` | fitcnb on parallel data, decision regions | dataset enum{iris, synthetic}, distribution enum{normal,kernel}, prior enum{empirical,uniform} | PNG regions + confusion matrix |
| 3 | `kmeansDemo` | k-means, elbow | k 1–8, replicates 1–10, distance enum{sqeuclidean,cityblock}, dataset enum | PNG clusters + elbow plot |
| 4 | `gmmDemo` | fitgmdist, contours, BIC | k 1–6, covType enum{full,diagonal}, sharedCov bool, regularisation 0–0.1 | PNG contours + BIC table |
| 5 | `pcaDemo` | PCA projection, explained variance | dataset enum, components 1–3 | scree + projection PNG |
| 6 | `linearRegression` | least squares, residuals | n, noise 0–5, degree 1–6, seed | fit + residual PNG |
| 7 | `confusionMetrics` | precision/recall/F1 | 2–5 class confusion matrix ints | table + bar PNG |
| 8 | `functionPlot` | plotting f(x) | function enum or validated expression (Octave sandboxed anyway), range | PNG |
| 9 | `odeSolve` | ODEs (decay, logistic, SHM, SIR) | model enum, params, tspan | PNG |
| 10 | `signalFft` | Fourier transform | components ≤4 {freq, amp}, noise, fs | time + spectrum PNG |
| 11 | `knnBoundary` | k-NN decision boundary | k 1–25, dataset enum | PNG |
| 12 | `studentCodeRun` | run the student's own code (Tutor "Run this") | code string (student-authored, sandboxed), timeout ≤30 s | stdout + figures |

### 4.9 SymPy (worker process; actions rather than renders, still templated)
| # | Template | Purpose | Parameters | Output |
|---|---|---|---|---|
| 1 | `checkEquivalent` | is the student's step equal to the previous one? | before, after (latex), variables[], assumptions enum | {equal: true/false/unknown, counterexample?} |
| 2 | `solveEquation` | solutions with steps | equation latex, variable, domain enum{real,complex,integer} | solutions + LaTeX |
| 3 | `differentiate` | derivative + rule names | expr, variable, order 1–4 | result + rule list |
| 4 | `integrateSteps` | manualintegrate steps | expr, variable, bounds? | step tree as LaTeX lines |
| 5 | `limitSteps` | limits | expr, variable, point, direction | value + method |
| 6 | `simplifyForms` | expand/factor/simplify/partial fractions | expr, form enum | LaTeX |
| 7 | `seriesExpand` | Taylor series | expr, variable, point, order 1–10 | LaTeX + sample points for chart |
| 8 | `matrixOps` | det, inverse, eigen, RREF | matrix ≤5×5 rationals, op enum | LaTeX steps |
| 9 | `unitConvert` | physical units | value, from, to (sympy.physics.units enum) | value |
| 10 | `numericExampleGen` | make a small example with nice numbers | template enum{linearEq, quadratic, systems2, derivativeAtPoint}, seed | problem + answer key (never shown in prompts to student before answering) |
| 11 | `plotPoints` | sample f(x) for the app's chart | expr, range, n 50–500 | JSON points |

### 4.10 Anki (genanki)
| # | Note type | Purpose | Fields | Notes |
|---|---|---|---|---|
| 1 | `basic` | Q → A | Front, Back, Source | stable GUID from item id |
| 2 | `basicReversed` | vocab both ways | Term, Meaning | languages |
| 3 | `cloze` | fill in | Text, Extra | CLOZE_MODEL 2 fields |
| 4 | `formula` | symbol meaning | Formula (MathJax `\(\)`), Meaning, Units | maths/physics |
| 5 | `imageOcclusionLite` | label diagram | Image, Label, Hint | uses rendered artefact PNG |
| 6 | `audioVocab` | listening | Word, Audio [sound:], IPA, Example | audio from local TTS |
| 7 | `codeOutput` | predict output | Code (escaped, monospace), Output | programming |
| 8 | `dateEvent` | chronology | Event, Date, Significance | history |
| 9 | `workedStep` | next step in a derivation | Previous steps, Next step, Reason | maths |
| 10 | `misconception` | confident-mistake fix | Wrong belief, Why wrong, Correct idea | from tutor memory "misconception" kind |
| 11 | `musicInterval` | aural | Audio, Interval | from abcjs/LilyPond MIDI → wav via FluidSynth (optional) |

### 4.11 Obsidian / Markdown vault export
| # | Template | Output |
|---|---|---|
| 1 | `unitNote` | frontmatter (tags, aliases, module, unit, created) + headings + callouts for key ideas |
| 2 | `conceptNote` | one note per concept, `[[links]]` to related concepts |
| 3 | `moduleIndex` | MOC (map of content) with links to every unit |
| 4 | `conceptCanvas` | `.canvas` grid of concept nodes and labelled edges (from the Graphviz conceptMap JSON; layout via Graphviz positions) |
| 5 | `quizNote` | questions in `> [!question]-` collapsible callouts with answers folded |
| 6 | `glossaryNote` | definition list with aliases for wikilink resolution |
| 7 | `dailyReview` | spaced-repetition due list as checkboxes |
| 8 | `sourceNote` | per source document: citation, key quotes (short), links to units |
| 9 | `misconceptionLog` | from tutor memory |
| 10 | `artefactEmbeds` | `![[diagram.svg]]` embeds of rendered artefacts copied into `attachments/` |

### 4.12 Chemistry (RDKit + 3Dmol.js)
| # | Template | Teaches | Parameters | Output |
|---|---|---|---|---|
| 1 | `molecule2d` | structure drawing | smiles, highlightAtoms[], showHydrogens bool | SVG |
| 2 | `molecule3d` | 3D shape | smiles, style enum{stick,sphere,line,cartoon}, surface bool | SDF + 3Dmol viewer |
| 3 | `functionalGroups` | find groups | smiles, groups enum[] (SMARTS from our list) | SVG with highlights |
| 4 | `isomerCompare` | structural/stereo isomers | smiles[] 2–4 | SVG grid + descriptor table |
| 5 | `descriptorTable` | MW, logP, TPSA, Lipinski | smiles[] ≤10 | table |
| 6 | `reactionScheme` | reactions | reaction SMILES | SVG |
| 7 | `vseprShape` | geometry | central atom, ligands 2–6, lonePairs 0–3 | 3D viewer (generated XYZ) |
| 8 | `proteinView` | protein structure | bundled PDB id from local set (no network), style enum | 3Dmol viewer |
| 9 | `homologousSeries` | trends | family enum{alkanes,alcohols,acids}, n 1–10 | grid + property chart |
| 10 | `chiralityDemo` | R/S, enantiomers | smiles with one stereocentre | two 3D views + labels |

### 4.13 Maps (Leaflet + Natural Earth)
| # | Template | Teaches | Parameters | Output |
|---|---|---|---|---|
| 1 | `choropleth` | data by country | values {ISO3: number} ≤250, scale enum{seq,div}, legend title | interactive map |
| 2 | `pointsOfInterest` | places | points ≤50 {name, lat, lon, note} | map with markers |
| 3 | `routeMap` | journeys, trade routes, migrations | routes ≤10 {name, waypoints[] lat/lon, colour} | map with lines |
| 4 | `empireExtent` | historical extents (from bundled simplified polygons) | entity enum, year enum | map (labelled as approximate) |
| 5 | `blankMapQuiz` | locate countries | region enum, count 5–20, seed | click-to-answer quiz |
| 6 | `climateZones` | Köppen (bundled simplified layer) | highlight enum | map |
| 7 | `tectonicPlates` | plates, boundaries (bundled public-domain layer, unverified source) | boundary types enum | map |
| 8 | `latLongGrid` | coordinates, time zones | gridStep enum{10,15,30}, showTimeZones bool | map |
| 9 | `compareRegions` | side-by-side stats | regions ≤4 ISO3, metrics ≤4 | map + table |
| 10 | `battleOrEventMap` | event locations with dates | events ≤30 {name, date, lat, lon} | map + timeline slider |

### 4.14 R (sandboxed templates)
| # | Template | Teaches | Parameters | Output |
|---|---|---|---|---|
| 1 | `describeData` | summary stats | csv artefact id, columns[] | table + histograms |
| 2 | `tTest` | one/two-sample, paired | data or (means, sds, ns), alternative enum, alpha | result + plot |
| 3 | `chiSquare` | contingency tests | table ≤6×6 counts | result + mosaic |
| 4 | `linearModel` | regression, diagnostics | formula from column enum, data id | coefs + 4 diagnostic plots |
| 5 | `anovaOneWay` | ANOVA | groups ≤6 data | F, p + boxplot |
| 6 | `samplingDistribution` | CLT | population enum, n 2–200, reps 100–10000 | histogram |
| 7 | `powerAnalysis` | sample size | effect size, alpha, power | n + curve |
| 8 | `correlationMatrix` | correlation | data id, method enum | heatmap |
| 9 | `bootstrapCI` | resampling | data id, statistic enum, B 200–10000 | CI + histogram |
| 10 | `supplyDemand` | equilibrium, shifts | intercepts/slopes, shift enum | PNG |

### 4.15 Jupyter notebook templates (papermill `parameters` cell)
| # | Template | Purpose | Parameters |
|---|---|---|---|
| 1 | `pythonBasics` | variables, loops exercises | topic enum, difficulty 1–3 |
| 2 | `numpyArrays` | array ops | sizes, seed |
| 3 | `pandasExplore` | load CSV, groupby, plot | dataset id |
| 4 | `sklearnClassifier` | train/test/evaluate (parallel to coursework, never assessed data) | model enum{nb,knn,tree,logreg}, testSize 0.1–0.5, seed |
| 5 | `clustering` | kmeans/GMM | k, covType |
| 6 | `regression` | linear/poly | degree, noise |
| 7 | `probabilitySim` | Monte Carlo | experiment enum, trials |
| 8 | `textAnalysis` | word counts | text artefact id |
| 9 | `physicsSim` | Euler/RK4 integration | system enum, dt |
| 10 | `studentNotebook` | run the student's own notebook | path (sandboxed) |

### 4.16 FFmpeg recipes (not model-facing templates; used by the video pipeline)
`framesToMp4`, `mp4WithNarration`, `posterFrame`, `gifPreview`, `concatClips` (we write the list), `normaliseAudio`
(`loudnorm`), `toWav16k` (for whisper), `trim`, `scalePreview` (360p), `burnSubtitles` (from our own SRT).

---

## 5. Efficiency

### 5.1 Principles
1. **Pick the cheapest tool that teaches the point.** Prefer browser renderers, which cost the backend nothing:
   Mermaid, abcjs, 3Dmol, Leaflet, three.js for GLB, and the app's own charts. Use a backend renderer only for
   export or when the browser cannot render the thing.
2. **Cache by content hash** (D7). Key: `sha256(tool, template, templateVersion, canonicalJson(params), quality,
   toolVersion)`, with artefacts under `data/artifacts/<hash>/`. A cache hit costs about 1 ms, so an improver pass
   that reuses a visual is free. Include the tool version so an upgrade invalidates the cache.
3. **Preview first, final later.**

| Tool | Preview (sync, shown at once) | Final (background job) |
|---|---|---|
| Blender | Workbench, 50% res, single still (~1 to 3 s incl. start) | EEVEE turntable 120 frames → FFmpeg (~2 to 5 min) |
| Manim | `-s` last frame (~1 to 3 s) or `-ql` | `-qm` (720p30) |
| LilyPond | abcjs render of the same schema in the browser | LilyPond SVG/PDF |
| Pandoc PDF | Typst engine | (same) |
| OCR | Tesseract on page 1 | OCRmyPDF whole file |

4. **Warm processes.** Cold start dominates small jobs.

| Process | Cold start (est.) | Warm strategy |
|---|---|---|
| Octave + statistics | 1.5 to 3 s | one `octave-cli` worker reading jobs on stdin; restart every 50 jobs or after a timeout |
| Jupyter kernel | 1 to 2 s | `AsyncKernelManager`, one per session, restart on error |
| LibreOffice | 2 to 5 s | `unoserver` |
| LanguageTool | 3 to 6 s (JVM) | start on first writing module open, stop after 10 min idle |
| whisper.cpp | 0.3 to 2 s (model load) | `whisper-server` with the model loaded, start when the mic button first shows |
| Blender | 1 to 2 s | `bpy` worker (py3.13 venv) for previews; the CLI for finals |
| SymPy | 0.3 to 0.6 s import | worker pool of 1 to 2 processes |
| Manim | ~1 s import | acceptable; batch several scenes in one run when possible |
| Kiwix | under 1 s | `kiwix-serve` while any ZIM is installed |

5. **Do not block the model.** `toolCall` returns at once with `{status:"queued", jobId, previewUrl?}` for medium
   and slow tools. The section, tutor or creator continues, and the artefact block fills in when the job ends
   (jobs.py + SSE). Only fast tools are awaited inline, with a 2 s budget.
6. **Concurrency limits:**
   - One GPU-heavy job at a time (Blender, Manim, whisper large), via a semaphore in the runner.
   - CPU jobs share `os.cpu_count() - 2` slots.
   - LLM generation has priority: pause starting new slow renders while a tutor answer streams. Measured on
     Apple Silicon, render jobs contend for unified memory bandwidth with the LLM (est.).
7. **Progressive disclosure for tokens (D7).**
   - The catalogue line is about 15 tokens per tool.
   - The tool guide for one action is about 300 to 600 tokens.
   - Template cards are about 60 to 120 tokens each; send at most the 3 to 5 best matches, picked by keyword score.
   - JSON Schema `format` decoding keeps params valid with one repair round.

### 5.2 Time budgets (runner hard timeouts)
| Class | Tools and actions | Budget (timeout) | Notes |
|---|---|---|---|
| inline-fast | Graphviz, Typst, genanki, Obsidian export, RDKit 2D, SymPy check, Kiwix search, LanguageTool check (warm), Pandoc docx | 2 s (hard 5 s) | awaited inline |
| medium | Octave job, Jupyter cell, R, LilyPond, Manim `-s`, Blender Workbench still, GLB export, whisper ≤30 s audio, Tesseract page, LibreOffice convert | 20 s (hard 60 s) | queued, but usually done before the reader scrolls |
| slow | Manim video, Blender EEVEE/Cycles, OCRmyPDF, LaTeX PDF, FFmpeg long encode | 10 min (hard 30 min) | background with progress; cancellable |

Output caps: 50 MB per artefact (video 200 MB); stdout/stderr 1 MB; memory 2 GB (Blender 4 GB).

### 5.3 Other numbers worth knowing
- Supertonic (v1/v2 data, M4 Pro CPU, 2 steps) runs at about 900 to 1,260 characters per second, RTF 0.012 to
  0.015. https://huggingface.co/Supertone/supertonic/blob/main/README.md
- whisper.cpp encoder on an M1 Ultra: base 34 ms, small 115 ms, medium 347 ms. https://github.com/ggml-org/whisper.cpp/issues/89
- Kitten 0.8 nano int8 is 25 MB and mini is 80 MB; both are CPU-only and 24 kHz. https://github.com/KittenML/KittenTTS

### 5.4 Micro-benchmark to run in P5 (on the Mac)
`tools/bench.py` should run each installed tool's `preview` template three times (cold, then warm twice) and the
`final` template once. It writes `data/bench.json` with `{tool, template, coldMs, warmMs, finalMs, toolVersion}`.
- The router uses those numbers to pick preview versus final and to set the cost class per machine.
- Replace every **(est.)** in this file with the measured values.

---

## 6. Voices beside Phonon, Pocket TTS and Kokoro (D8)

| Engine | Version | Engine licence | Weights / voice licence | Size | Quality | Speed on M-series | Verdict |
|---|---|---|---|---|---|---|---|
| **Piper** (`piper-tts`) | 1.8.0 (arm64 wheel) | **GPL-3.0-or-later** (piper1-gpl; MIT rhasspy/piper superseded) | per voice: check each `MODEL_CARD`. Lessac-derived = research only; `hifi_tts` = CC BY 4.0; some CC0 | 20 to 120 MB per voice | good, robotic edges; many accents incl. en_GB | very fast; RTF ~0.05 to 0.1 on CPU (est.) | **Include**, subprocess only, vetted voice allow-list |
| **Kitten TTS 0.8** | 0.8.1 | Apache-2.0 | Apache-2.0 (nano 15M / micro 40M / mini 80M) | 25 to 80 MB | fair (nano) to good (mini); 8 voices, US English only | real-time or better on CPU (est.) | **Include** as the tiny fallback (mini default, nano for low-RAM) |
| KittenTTS 2 | n/a | Apache-2.0 package | Stellon Labs Community License (revocable, revenue cap, attribution) | 0.5 to 3.5 GB | high, voice cloning | n/a | **Exclude** (not open source) |
| **Supertonic 3** | `supertonic` 1.3.1 (MIT SDK) | MIT code | **OpenRAIL-M** (use restrictions: must disclaim machine-generated content; no medical advice; no impersonation; restrictions must pass downstream) | ~400 MB first download, 99M params, 31 languages, 10 voices | high, 44.1 kHz | very fast (v1 data: RTF ~0.012 on M4 Pro CPU) | **Optional, off by default.** Not OSI open source. Only show it behind an explicit licence acknowledgement, if at all |

**Piper voice allow-list (English).** Verify each voice's `MODEL_CARD` chain at install time (unverified list):
- `en_GB-cori-high` / `-medium`: LibriVox public-domain recordings (unverified).
- `en_GB-southern_english_female-low` and `en_GB-northern_english_male-medium`: Google crowdsourced dataset,
  CC BY-SA 4.0 (unverified).
- `en_GB-alba-medium` (unverified).
- `en_US-hfc_female-medium` and `en_US-hfc_male-medium`: Hi-Fi TTS, CC BY 4.0, the base cited in LICENSING.md.
- `en_US-libritts_r-medium`: multi-speaker, CC BY 4.0 (unverified).
- **Exclude** `en_US-lessac-*` and any voice fine-tuned from it.

**Piper use:**
- Download a voice: `python3 -m piper.download_voices en_GB-cori-medium --data-dir data/voices/piper`.
- Synthesise: `python3 -m piper -m en_GB-cori-medium --data-dir data/voices/piper -f out.wav -- "text"`.
- For streaming, run Piper's HTTP server once and keep it warm (`docs/API_HTTP.md` in piper1-gpl).
- https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/CLI.md

**Kitten use:**
- Install the pinned wheel from the GitHub release, not PyPI `kittentts`.
- `KittenTTS("KittenML/kitten-tts-mini-0.8").generate(text, voice="Jasper")` gives 24 kHz audio.
- Voices: Bella, Jasper, Luna, Bruno, Rosie, Hugo, Kiki, Leo.

**Recommendation:**
- Add **Piper** (best choice of British voices, fastest, many languages for language learners) and **Kitten 0.8**
  (Apache, tiny).
- Leave Supertonic 3 out of the default set. Revisit only if the user accepts OpenRAIL-M terms.
- Update D8's "Piper (MIT engine)" to "Piper (GPL-3.0 engine, run as a separate process; voices vetted per
  dataset licence)".

---

## 7. Other free and open-source tools: best 5 extras

| Rank | Tool | Licence | Why it materially helps | Integration |
|---|---|---|---|---|
| 1 | **JSXGraph** 1.14.3 | MIT or LGPL-3.0 | Interactive geometry, function sliders and constructions in the browser. It is a genuinely free replacement for GeoGebra, whose product licence is non-commercial. | vendored JS; templates: `sliderFunction`, `triangleCentres`, `circleTheorems`, `conicSections`, `riemannInteractive`, `vectorAddition`, `transformations`, `locus`, `parametricCurve`, `probabilityArea` |
| 2 | **Pyodide** 314.0.8 (npm) | MPL-2.0 | Runs student Python in a **WASM sandbox in the browser**: instant, no OS sandbox, NumPy and Matplotlib included. It takes the fast path for "Run this" in programming modules; the backend Jupyter path stays for heavy jobs. | vendored (~14 MB core, more for packages); worker thread with timeout |
| 3 | **Falstad CircuitJS1** | GPL-2.0 | The best free circuit simulator for teaching (live current animation, scopes). It runs offline from a built `circuitjs.html` and loads circuits by URL (`cct=` text or `ctz=` compressed). https://github.com/pfalstad/circuitjs1 | iframe in our CSP; templates: `ohmsLaw`, `seriesParallel`, `rcCharge`, `rlcResonance`, `diodeRectifier`, `transistorSwitch`, `opAmpInverting`, `logicGates`, `flipFlop`, `555Timer` |
| 4 | **Excalidraw** 0.18.1 | MIT | Hand-drawn whiteboard for the student's own diagrams and "explain it back" sketches. Its scene JSON is data, so the model can fill a scene template (boxes, arrows, labels). | React component; save as JSON + SVG; export to Obsidian |
| 5 | **Ketcher** 3.21.0 (ketcher-react) | Apache-2.0 | Lets students **draw** molecules, closing the loop with RDKit checks ("draw ethanoic acid"; RDKit compares canonical SMILES). | React component; outputs SMILES or molfile |

Also considered:
- **Historical PhET** sims (CC BY 4.0, pre-29 Mar 2026 builds only). Very good for physics and chemistry, but the
  licence changed, so only bundle archived builds with attribution.
- **Stellarium** (GPL-2.0+): a desktop planetarium with a script engine and an HTTP RemoteControl plugin. Heavy;
  a link-out is better.
- **Verovio** 6.4.1 (LGPL-3.0): MusicXML/MEI rendering. Use it if import of MusicXML scores is needed.
- **matter.js** 0.20.0 (MIT): 2D physics sandbox.
- **OpenSCAD** (GPL-2.0): parametric CAD. Overlaps with Blender templates.
- **KiCad**: too heavy for learning.
- **QGIS**: too heavy; Leaflet covers teaching needs.
- **function-plot** (MIT) and **Cytoscape.js** (MIT): lighter in-browser plotting and graphs.

---

## 8. Sources (all fetched 21 Nov 2026)
- Blender: https://formulae.brew.sh/cask/blender · https://docs.blender.org/manual/en/latest/advanced/command_line/arguments.html · https://pypi.org/project/bpy/ · https://projects.blender.org/blender/blender/issues/114326
- Manim: https://pypi.org/project/manim/ · https://docs.manim.community/en/stable/installation/uv.html · https://docs.manim.community/en/stable/guides/configuration.html · https://pypi.org/project/manimgl-mathjax/0.1.0/
- Octave: https://formulae.brew.sh/formula/octave · https://gnu-octave.github.io/statistics/ · https://gnu-octave.github.io/statistics/fitcnb.html · https://gnu-octave.github.io/statistics/fitgmdist.html
- Jupyter: https://pypi.org/project/nbclient/ · https://pypi.org/project/papermill/ · https://pypi.org/project/ipykernel/ · https://pypi.org/project/octave-kernel/
- SymPy: https://pypi.org/project/sympy/
- Graphviz: https://formulae.brew.sh/formula/graphviz · https://pypi.org/project/graphviz/
- Mermaid: https://github.com/mermaid-js/mermaid/releases · https://registry.npmjs.org/mermaid/latest
- Anki: https://github.com/kerrickstaley/genanki · https://formulae.brew.sh/cask/anki
- Obsidian Canvas: https://jsoncanvas.org/spec/1.0/
- Pandoc / Typst / LibreOffice: https://formulae.brew.sh/formula/pandoc · https://formulae.brew.sh/formula/typst · https://formulae.brew.sh/cask/libreoffice · https://pypi.org/project/unoserver/
- Whisper: https://github.com/ggml-org/whisper.cpp · https://formulae.brew.sh/formula/whisper-cpp · https://github.com/ggml-org/whisper.cpp/issues/89 · https://github.com/SYSTRAN/faster-whisper · https://pypi.org/project/mlx-whisper/
- OCR: https://formulae.brew.sh/formula/tesseract · https://formulae.brew.sh/formula/ocrmypdf
- Kiwix: https://en.wikipedia.org/wiki/Kiwix · https://get.kiwix.org/en/faq/ · https://kiwix-tools.readthedocs.io/en/latest/kiwix-serve.html · https://github.com/kiwix/kiwix-tools · https://pypi.org/project/libzim/
- LanguageTool: https://formulae.brew.sh/formula/languagetool · https://pypi.org/project/language-tool-python/
- Music: https://formulae.brew.sh/formula/lilypond · https://lilypond.org/doc/v2.24/Documentation/usage/command_002dline-usage · https://registry.npmjs.org/abcjs/latest · https://registry.npmjs.org/verovio/latest
- Chemistry: https://pypi.org/project/rdkit/ · https://registry.npmjs.org/3dmol/latest · https://registry.npmjs.org/ketcher-react/latest
- Maps: https://registry.npmjs.org/leaflet/latest
- FFmpeg / R: https://formulae.brew.sh/formula/ffmpeg · https://formulae.brew.sh/formula/r
- Voices: https://github.com/OHF-Voice/piper1-gpl · https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/LICENSING.md · https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/CLI.md · https://pypi.org/project/piper-tts/ · https://github.com/KittenML/KittenTTS · https://huggingface.co/KittenML/kitten-tts-mini-0.8 · https://huggingface.co/KittenML/kitten-tts-2 · https://betterstack.com/community/guides/ai/kitten-tts-2/ · https://huggingface.co/Supertone/supertonic-3 · https://huggingface.co/Supertone/supertonic/blob/main/LICENSE · https://huggingface.co/Supertone/supertonic/blob/main/README.md · https://pypi.org/project/supertonic/
- Extras: https://phet.colorado.edu/en/licensing/html · https://www.geogebra.org/license · https://github.com/pfalstad/circuitjs1 · https://registry.npmjs.org/jsxgraph/latest · https://registry.npmjs.org/pyodide/latest · https://registry.npmjs.org/@excalidraw/excalidraw/latest · https://registry.npmjs.org/three/latest

**Not verified in this pass (blocked or no source found):**
- Exact 2026 Kiwix ZIM sizes and whether kiwix-tools has macOS binaries.
- Blender 5.x video `media_type` API and the EEVEE engine id.
- Absolute Blender, Manim, Octave and LilyPond timings.
- Octave headless qt printing on macOS 26.
- The Piper English voice licences beyond lessac and hifi_tts.
- AnkiConnect's licence.
- Pandoc's `--sandbox` semantics in 3.14.
- LanguageTool server flags.
- Natural Earth file sizes.
