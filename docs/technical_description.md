# boceto — technical description

Exhaustive description of the project for contributors. For user-facing usage,
see the [README](../README.md).

## 1. Overview

### 1.1 Purpose

boceto renders a single card image from a declarative specification.
The specification is YAML or JSON; the output is an image file or PNG bytes
on stdout. It is the single-card core of
[DeckSmith](https://github.com/Julynx/decksmith), extracted and simplified.

### 1.2 Scope

The project does exactly one thing: given a valid card specification, produce
one image. Everything around it is deliberately out of scope:

| Out of scope             | Rationale                                              |
| ------------------------ | ------------------------------------------------------ |
| CSV data files           | One card, one spec: no per-card data to merge.          |
| Deck building            | Looping over cards belongs to the full DeckSmith.       |
| Web UI                   | The tool is a CLI only.                                 |
| PDF export               | Single images only; printing tools can compose them.    |
| Spec macros (`%column%`) | No data source exists to expand macros from.            |

### 1.3 Design principles

- Faithful port: rendering behavior is identical to DeckSmith 0.9.9's
  single-card path. Verified bit-for-bit against the original renderer.
- Minimal dependencies: only five runtime packages, each with a clear role.
- No hidden state: the CLI is a thin layer over a pure rendering core.
- Fail loudly: errors print a short message to stderr and the full traceback
  to the log file.

## 2. Quick reference

| Task                     | Command                                  |
| ------------------------ | ---------------------------------------- |
| Install (editable)       | `uv sync`                                |
| Render a card            | `boceto card.yaml -o card.png`   |
| Run tests                | `uv run pytest`                          |
| Lint                     | `uv run ruff check .`                    |
| Format                   | `uv run ruff format .`                   |
| Regenerate test baselines| `uv run python -m tests.regenerate`      |

## 3. Architecture

### 3.1 Data flow

```
spec file or stdin
        │  spec_loader.load_spec()      parse YAML/JSON, pick base path
        ▼
spec dict (plain data)
        │  CardBuilder.render()         validate, then draw elements
        ▼
PIL Image (RGBA)
        │  main.save_image()            encode PNG/WEBP/…, write out
        ▼
image file or stdout bytes
```

### 3.2 Module map

```
boceto/
├── main.py            CLI entry point: argument handling, save, exit codes
├── spec_loader.py     Spec parsing (YAML and JSON) and base path resolution
├── card_builder.py    Rendering orchestrator
├── validate.py        Spec validation, percentage resolution, pixel rounding, scaling
├── colors.py          Color parsing: component lists, hex strings, named colors
├── effects.py         Element-level blur, shadow, rotation and opacity
├── gradients.py       Linear and radial gradient fills for shapes
├── schema.py          JSON Schema generation from the jval specs
├── renderers/
│   ├── text.py        Text drawing: fonts, wrapping, overflow, spacing, background
│   ├── image.py       Image drawing: loading, filters, anchoring
│   └── shapes.py      Geometric shapes: rectangle, circle, ellipse, line, polygons
├── image_ops.py       Image filters applied by the image renderer
├── utils.py           Anchors, text wrapping, pixel tuple rounding
└── logger.py          Logging setup: stderr console + user log file
```

Dependency direction is strictly downward: `main` → `card_builder` →
`renderers` → `effects`/`utils`/`image_ops`. No module imports upward, and
nothing imports `main` except tests.

## 4. Module reference

### 4.1 `main.py`

The only public object is `cli`, a click command registered as the
`boceto` console script.

| Function           | Responsibility                                                     |
| ------------------ | ------------------------------------------------------------------ |
| `resolve_spec_path`| Maps the `SPEC` argument to a `Path`; `-` or absence means stdin.   |
| `resolve_format`   | Picks the Pillow format: `--format` for stdout, file extension for files. |
| `save_image`       | Encodes the image and writes it to stdout bytes or a file.         |
| `draw_debug_overlay`| Draws element ids and bounding box outlines (`--debug`).          |
| `print_info`       | Prints element bounding boxes as JSON (`--info`).                  |
| `render_command`   | Orchestrates load → render → save; catches all render errors.      |

Design notes:

- Image bytes go through `sys.stdout.buffer`, which works both in real
  terminals and under click's test runner.
- `render_command` re-raises `click.UsageError` so that usage mistakes exit
  with code 2, while rendering failures exit with code 1.
- The output file's parent directory is created if missing.
- Format inference uses `Image.registered_extensions()`, so every format
  Pillow can write is supported for files.
- `--scale` multiplies all geometry through `CardBuilder(scale=...)`; `--info`
  renders without saving and prints `element_positions` as JSON; `--debug`
  draws a red overlay of ids and bounding boxes; `--schema` prints the JSON
  Schema and exits without rendering.

Exit codes: `0` success, `1` rendering or I/O error, `2` usage error.

### 4.2 `spec_loader.py`

| Function    | Responsibility                                                  |
| ----------- | --------------------------------------------------------------- |
| `load_spec` | Returns `(spec_dict, base_path)` from a file or stdin.          |

Both YAML and JSON are parsed by a single ruamel-yaml safe loader, because
JSON is a subset of YAML. Verified behavior:

- Standard JSON (including numbers, booleans, null, nesting) parses correctly.
- Duplicate keys are rejected with a clear error.
- A non-mapping root (scalar or list) raises `ValueError`.

The base path is the spec file's directory, or the current working directory
for stdin. It resolves relative `font_path` and image `path` values; a path
that does not exist relative to the base path falls back to being relative to
the working directory.

### 4.3 `card_builder.py`

`CardBuilder(spec, base_path, scale)` owns the canvas. It deep-copies the
spec in the constructor, so rendering never mutates the caller's dictionary
and one spec can render repeatedly. Scaling is applied in
the constructor, so the canvas and all element geometry share one scale
factor. Its public method is `render()`, which:

1. Applies `transform_card` (type casts, color normalization, percentage
   resolution, alias normalization).
2. Applies `normalize_pixels`, rounding resolved pixel geometry (canvas size,
   positions, sizes, points, shadow offsets, pixel filters) to whole pixels.
3. Runs `validate_card` (raises on any invalid property).
4. Draws each element in list order through the matching renderer.
5. Returns the composed RGBA image.

Elements get absolute positions via `_calculate_absolute_position`, which
resolves `relative_to` against stored bounding boxes in `element_positions`.
Every element with an `id` records its bounding box, so later elements can
anchor to it. The card itself is registered by its optional `id`.

`CardBuilder.build(output_path)` renders and saves in one call, which is what
DeckSmith's deck pipeline uses.

### 4.4 `validate.py`

Three public pieces:

| Member             | Responsibility                                            |
| ------------------ | --------------------------------------------------------- |
| `CARD_SPEC`        | Schema of the card root (width, height, background, elements). |
| `SPECS_FOR_TYPE`   | Schema per element type; merged with `ELEMENT_SPEC`.      |
| `validate_card`    | Validates the root and every element, raising on failure.  |
| `transform_card`   | Normalizes colors and gradient paints, resolves percentages, normalizes aliases and casts text values before validation. Values with an unexpected shape are left untouched so validation reports them as jval errors. |
| `normalize_pixels` | Rounds resolved pixel geometry to whole pixels after scaling and percentage resolution. Non-numeric values are left for validation to reject. |
| `scale_card`       | Scales every geometric value by a uniform factor.          |

Schemas are expressed in the `jval` mini-language: `*` marks required keys,
`?` optional, `<?str>` nullable strings, lists declare typed arrays. Because
jval specs are single-typed, anything richer is normalized into that form
before validation: colors become `[r, g, b, a]` lists (via `colors.py`),
percentage strings become pixels, `overflow` aliases become mode names, and a
string `font_path` becomes a one-element fallback list. A gradient fill
`color` is a dict and cannot fit the single-typed element schemas, so
`validate_element` validates it against `GRADIENT_SPEC` with a `color`
context and keeps it as a normalized dict for the renderers. Pair lengths
(`position`, `size`, `shadow.offset`, `points`) are checked explicitly,
because jval validates item types but not list lengths.

### 4.5 `colors.py`

`parse_color` accepts component lists, hex strings (`#rgb`, `#rgba`,
`#rrggbb`, `#rrggbbaa`) and a small set of named colors, returning an
`(r, g, b, a)` tuple. It is used by `transform_card` and by
`CardBuilder` for the canvas background, which is parsed before validation.

### 4.5.1 `effects.py`

Element-level visual effects shared by text, images and shapes. Renderers
draw the element on a transparent layer as usual, then call
`apply_effects(layer, element, bbox)`, which crops the layer around the
element bounding box with a symmetric margin large enough to hold every
effect (crop pads areas past the card edges with transparency) and applies,
in order: `rotation` (around the element center, expanding), `blur`,
`shadow` (`offset`, `blur`, `color`, composited as its own layer under the
element) and `opacity`.

Effects decorate the element without ever moving it: the element content
stays anchored to its bounding box, whatever the shadow offset, blur radius
or rotation angle are, and the returned bounding box is the element
geometry, so `relative_to` anchoring is unaffected. The function returns the
processed region, the position to paste it back at (clipped to the card),
and the element bounding box. Renderers composite the region with
`alpha_composite`, so semi-transparent elements blend correctly even on
transparent cards. When no effect keys are present the renderers take the
original `alpha_composite` path, so specs without effects render
byte-identically to pre-effects baselines.

`rotation` is a top-level property of every element type, including
`regular-polygon`, where it rotates the drawn polygon with the generic
layer rotation.

### 4.5.2 `gradients.py`

`build_gradient(size, from_color, to_color, type, angle)` produces linear
and radial gradient images. Linear gradients place each pixel at its
projection onto the gradient direction (angle 0 = top-to-bottom, positive
angles rotate the direction counter-clockwise), normalized to the shape
extent. Radial gradients radiate from the center outwards. Gradients are
used as fill colors: renderers rasterize the element into a mask and
composite the gradient through it, multiplying the gradient stop alpha with
the mask so transparent stops blend over what is underneath, then draw
strokes or outlines on top.

### 4.5.3 `schema.py`

`build_json_schema` translates the jval specs into a draft-07 JSON Schema
(the `--schema` CLI output), so editors can validate and autocomplete card
specifications. The jval schemas remain the source of truth.

### 4.6 `renderers/`

Each renderer draws on a fresh transparent layer and alpha-composites it
onto the card, so semi-transparent elements blend correctly regardless of
order within one layer.

- `TextRenderer.render` — loads a font (`font_path` list tried in order +
  `font_size`, with `base_path` resolution and `font_variant` support),
  applies the `overflow` mode (`wrap` at `width`, measured with the letter
  spacing when present; `fit` scaling the font
  down, `crop` cutting pixels, `overflow` unlimited), computes the anchor
  offset from the measured bounding box, draws with `align`, `line_spacing`,
  `letter_spacing` (per-character drawing), `stroke_width` and
  `stroke_color`, and stores the drawn bounding box under the element `id`.
  A gradient `color` fills the text ink through a mask, with a solid stroke
  drawn underneath when `stroke_color` is set.
- `ImageRenderer.render` — resolves the path, applies `filters` (see 4.7),
  computes the anchor offset from the filtered image size, pastes with
  alpha mask when the source has transparency (palette images are converted
  to RGBA first), stores the bounding box.
- `ShapeRenderer.render` — dispatches by element type to one draw method.
  All shapes share `_draw_shape_generic`: resolve size, position, anchor
  offset and fill/outline colors, draw, store the bounding box. A gradient
  fill color is rasterized through a shape mask. Shapes:
  `rectangle` (rounded corners, per-corner control), `circle`, `ellipse`,
  `line` (`position` is `[x1, y1, x2, y2]`: the bounding rectangle the line
  crosses diagonally; `thickness`, `color`; `relative_to` moves the whole
  rectangle; `anchor` places the selected point of the line's bounding box
  on `(position[0], position[1])`), `polygon` (arbitrary vertices),
  `regular-polygon` (radius, sides).

### 4.7 `image_ops.py`

`ImageOps.apply_filters` applies named filters in spec order. Supported
filters: `crop_top`, `crop_bottom`, `crop_left`, `crop_right` (negative
values pad with transparency), `crop_box` (`[x, y, w, h]` window that pads
outside the source), `resize` (one axis may be None to keep aspect ratio),
`rotate` (degrees, expands canvas), `flip` (`horizontal`/`vertical`),
`opacity` (0–100 percent), `saturate`, `contrast`, `brightness`
(multipliers), `greyscale` (boolean), `blur` (radius) and `rounded_corners`
(radius, clears the area outside the rounded mask). Unknown filter
names raise a `ValueError` listing the supported filters. Images in modes
the filters cannot process (palette, bilevel, integer and float images) are
converted to RGBA first, so filtering never fails with an "image has wrong
mode" error.

### 4.8 `utils.py`

| Function          | Responsibility                                          |
| ----------------- | -------------------------------------------------------- |
| `get_wrapped_text`| Greedy word wrap measured with the target font (an optional measuring function, used for letter-spaced text). |
| `apply_anchor`    | Maps an anchor name to a point of a size or bounding box. |
| `pixel_tuple`     | Rounds a tuple of pixel coordinates to integers, raising on non-numeric values. |

Anchor names: `top-left`, `top-center`, `top-right`, `middle-left`,
`center`, `middle-right`, `bottom-left`, `bottom-center`, `bottom-right`.

### 4.9 `logger.py`

Module-level `logger`, configured once at import:

- Console handler on **stderr** (stdout carries image bytes), message-only
  format.
- File handler at `PlatformDirs("boceto").user_log_path /
  boceto.log`, full timestamped format including tracebacks.
- If the log file cannot be opened, a warning is printed and logging
  continues to stderr only.

## 5. Specification schema

The complete property reference with defaults lives in the
[README](../README.md#specification). The authoritative validation rules are
the `jval` schemas in `validate.py`; when the two disagree, `validate.py`
wins. Both are kept in sync.

## 6. Dependencies

| Package      | Role                                     | Why this one                      |
| ------------ | ---------------------------------------- | --------------------------------- |
| `click`      | CLI argument parsing, help, exit codes   | Industry standard for CLIs.       |
| `jval`       | Spec validation                          | Same validator as DeckSmith.      |
| `pillow`     | All drawing and image encoding           | De-facto standard imaging library.|
| `platformdirs`| User log file location                  | Correct path on every OS.         |
| `ruamel-yaml`| Spec parsing (YAML and JSON)             | Same parser as DeckSmith; strict duplicate-key rejection. |

`pandas`, `flask`, `waitress`, `reportlab`, `crossfiledialog`, `toml` and
`pywin32` were all dropped relative to DeckSmith; their uses (CSV handling,
GUI, PDF export, file dialogs) are out of scope.

Pillow is the only dependency whose rendering internals (font kerning and
glyph metrics through its bundled FreeType) visibly affect output across
major versions. See section 8.

## 7. Error handling

Errors surface in three places, in increasing detail:

1. **stderr** — one line: `(x) <message>`. Exit code 1 (or 2 for usage).
2. **Log file** — full traceback with timestamp for every rendering error.
3. **Element context** — `CardBuilder` logs which element type failed before
   re-raising, so the traceback names the offending element.

Known user errors (missing file, missing image, bad font, unknown element
type, invalid property, bad extension) all produce clear, actionable
messages. There are no silent failures: an unparsable spec, an invalid
property or a missing asset stops the run with a non-zero exit code.

## 8. Testing

### 8.1 Structure

```
tests/
├── test_cli.py         End-to-end: every user-facing flow and error path
├── test_spec_loader.py Unit: YAML/JSON parsing, stdin, base path, bad roots
├── regenerate.py       Baseline regeneration helper (see 8.3)
├── utils.py            Image comparison without extra dependencies
├── data/               Regression specs and their assets
└── expected/           Regression baselines
```

### 8.2 Coverage

- **End-to-end success**: all eight regression specs render to file, YAML and
  JSON from both file and stdin, stdout bytes, output directory creation,
  format inference from extension, explicit `--format`.
- **End-to-end failure**: unparseable spec, non-mapping root, unknown element
  type, missing image, unknown output extension, missing spec file (exit 2),
  plus `--help` and `--version`.
- **Regression images**: each spec's output is compared against a committed
  baseline with a 0.005% pixel-difference threshold. `compare_images` uses
  PIL only (no numpy) and reports max/avg/percent differences.
- **Units**: `load_spec` parsing, stdin handling, base path selection and
  non-mapping rejection.

### 8.3 Baseline sensitivity

The baselines in `tests/expected/` are exact renders of the specs in
`tests/data/` under the environment that generated them. Rendering depends
on font kerning and glyph metrics, which change across Pillow's bundled
FreeType versions, and on system fonts (the specs use `arial.ttf`). When
this changes, the image comparisons fail — that is the intended signal,
not a bug.

To re-baseline deliberately, after reviewing that the new rendering is
correct (compare actual vs expected outputs, as with a visual diff):

```
uv run python -m tests.regenerate
```

Then commit the updated baselines together with the dependency or
environment change that caused them. Never re-baseline to make a failing
test pass without checking the visual difference first.

### 8.4 Verified port parity

The renderer was verified to produce byte-identical output to DeckSmith
0.9.9's single-card path for the regression specs in the same environment
(March 2026 baselines). The baselines were regenerated in December 2026,
first after a kerning change in the rendering stack, and again after fixing
the effects geometry (effects no longer displace the element) and the
regular-polygon rotation move to the top-level property.

## 9. Packaging

- `pyproject.toml` declares the package, the `boceto` console script
  and the dev dependency group (pytest, ruff). Build backend is hatchling.
- `uv.lock` pins the exact dependency versions for reproducible development
  and testing. Publishing is `uv build` + `uv publish` (or `pip install .`).
- Versioning follows semver; `__version__` in `boceto/__init__.py`
  is the single source, surfaced through `--version`.
- License: GPL-2.0-only, matching DeckSmith.

## 10. Security and performance

### 10.1 Security

- Static analysis (`bandit`) reports 7 low-severity findings, all B101
  "assert used". These asserts are internal sanity checks inside the
  renderers, inherited from DeckSmith's design; user input validation
  happens earlier in `validate.py`, which does not use asserts. Accepted
  as-is.
- Vulnerability scanning (`pip-audit`) reports no known vulnerabilities
  for the locked dependency set. The editable distribution itself is
  skipped by pip-audit; rerun against a built wheel before publishing.
- No secrets exist in the repository or the logs. The log file records
  file paths of the rendered card only.

### 10.2 Performance

Import, render and save of a 250x350 card takes about 0.1 seconds on the
development machine, and a 2000x2000 card well under one second. The work
is dominated by Pillow's native rasterization, so no profiling or
optimization is warranted. If deck composition is ever ported from
DeckSmith, revisit this: DeckSmith uses multiprocessing for whole decks,
which a single-card tool does not need.
