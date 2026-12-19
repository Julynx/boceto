# boceto

[[PYPI]](https://pypi.org/project/boceto/) | [[SKILL]](https://raw.githubusercontent.com/Julynx/boceto/refs/heads/main/SKILL.md) | [[LICENSE]](https://raw.githubusercontent.com/Julynx/boceto/refs/heads/main/LICENSE)

![boceto showcase: the YAML spec and the card it renders](docs/showcase.png)

A command-line tool to render a single card image from a YAML or JSON specification.

## Installation

```bash
pip install boceto
```

Or with [uv](https://docs.astral.sh/uv/), from a clone of this repository:

```bash
uv sync
```

## Usage

```bash
boceto card.yaml --output card.png
boceto card.json --output card.png
cat card.yaml | boceto --output card.png

# Render at 2x for print or retina output:
boceto card.yaml --scale 2 --output card_2x.png

# Inspect layout programmatically (element id -> bounding box):
boceto card.yaml --info

# Draw element ids and bounding box outlines over the image:
boceto card.yaml --debug --output debug.png

# Print a JSON Schema of the specification (for editor validation):
boceto --schema > boceto.schema.json
```

The specification can be YAML or JSON, passed as a file or piped to stdin:

```bash
boceto card.json --output card.png
cat card.yaml | boceto --output card.png
```

If `--output` is omitted, the image is written to stdout as PNG bytes,
so you can pipe it to other tools:

```bash
boceto card.yaml | some-other-tool
```

## Specification

The specification defines the card canvas and the elements drawn on it, in order.
This is the same specification used in the showcase above
([docs/showcase.yaml](docs/showcase.yaml)):

```yaml
width: 552
height: 921
background_color: [16, 22, 34]
elements:
  - type: image
    path: ../tests/data/resources/example.webp
    filters: {resize: [552, 552]}
    position: [0, 0]
    id: photo
  - type: rectangle
    size: [486, 248]
    corner_radius: 17
    color: [28, 38, 58]
    position: [33, 33]
    relative_to: [photo, bottom-left]
    id: panel
  - type: text
    text: boceto
    font_path: ../tests/data/resources/noto_sans_jp.ttf
    font_size: 39
    font_variant: Bold
    color: [255, 255, 255]
    position: [28, 33]
    relative_to: [panel, top-left]
  - type: text
    text: One spec, one rendered card.
    font_path: ../tests/data/resources/noto_sans_jp.ttf
    font_size: 28
    color: [176, 190, 214]
    position: [28, 94]
    relative_to: [panel, top-left]
  - type: text
    text: Mansion
    font_path: ../tests/data/resources/noto_sans_jp.ttf
    font_size: 47
    font_variant: Bold
    color: [255, 255, 255]
    position: [33, -88]
    relative_to: [photo, bottom-left]
```

Elements are drawn in list order. Any element with an `id` can be used as a
reference by later elements through `relative_to` and `anchor`.

### Python API

boceto is also a library. The same specification dictionaries the CLI consumes
can be rendered directly:

```python
from boceto import render_card

spec = {"width": 250, "height": 350, "elements": [...]}
image = render_card(spec)              # RGBA PIL image
image = render_card(spec, scale=2)     # render at 2x
```

`CardBuilder(spec, base_path).render()` and `load_spec(path)` are exported for
finer control, and `builder.element_positions` maps element ids to their
bounding boxes after rendering.

### Canvas

| Key                | Required | Default     | Description                  |
| ------------------ | -------- | ----------- | ---------------------------- |
| `width`, `height`  | Yes      | -           | Canvas size in pixels.       |
| `background_color` | No       | transparent | Canvas color as `[r, g, b]`. |
| `elements`         | Yes      | -           | List of elements to draw.    |

### Common element properties

| Key           | Default   | Description                                                                |
| ------------- | --------- | -------------------------------------------------------------------------- |
| `type`        | -         | One of `text`, `image`, `rectangle`, `circle`, `ellipse`, `line`, `polygon`, `regular-polygon`. |
| `id`          | -         | Name used by later elements for `relative_to`.                              |
| `position`    | `[0, 0]`  | Absolute `[x, y]` position, or offset when `relative_to` is set.            |
| `relative_to` | -         | `[id, anchor]`: place the element at the given anchor of another element.   |
| `anchor`      | -         | Which point of this element lands on `position`. One of `top-left`, `top-center`, `top-right`, `middle-left`, `center`, `middle-right`, `bottom-left`, `bottom-center`, `bottom-right`. |
| `opacity`     | `100`     | Opacity percentage applied to the whole element.                            |
| `rotation`    | `0`       | Rotation of the whole element around its center, in degrees. Supported by every element type. |
| `blur`        | `0`       | Gaussian blur radius applied to the whole element.                          |
| `shadow`      | -         | Drop shadow: `{offset: [x, y], blur, color}`.                               |

Without `anchor`, the position is the element's top-left corner.
Without `relative_to`, the position is relative to the canvas top-left corner.

`opacity`, `rotation`, `blur` and `shadow` decorate the element without
changing its geometry: the element stays anchored to its position, and its
bounding box (used by `relative_to`) is unaffected.

Coordinates accept percentages: `"50%"` resolves to half the canvas width for
the horizontal axis and half the canvas height for the vertical axis.

### Colors

Every color accepts a component list `[r, g, b]` or `[r, g, b, a]`, a hex
string (`#rgb`, `#rgba`, `#rrggbb`, `#rrggbbaa`) or a named color: `black`,
`white`, `red`, `green`, `lime`, `blue`, `yellow`, `cyan`, `magenta`, `orange`,
`purple`, `pink`, `brown`, `gray`/`grey`, `lightgray`/`lightgrey`,
`darkgray`/`darkgrey`, `transparent`.

The fill `color` of any element can also be a gradient object:

```yaml
color:
  gradient: linear   # or radial
  from: "#ff0000"    # color at the gradient start
  to: "#0000ff"      # color at the gradient end
  angle: 45          # optional, linear only, in degrees, 0 = top-to-bottom
```

Radial gradients radiate from the element center outwards. `stroke_color`,
`outline_color` and `shadow.color` only accept plain colors.

### Text

| Key            | Default    | Description                                             |
| -------------- | ---------- | ------------------------------------------------------- |
| `text`         | -          | Text to draw.                                           |
| `font_path`    | PIL default| Path to a TrueType font file, or a list of candidates tried in order. |
| `font_size`    | `10`       | Font size in pixels.                                    |
| `font_variant` | -          | Named variation of a variable font, e.g. `Bold`.        |
| `width`        | -          | Width limit in pixels.                                  |
| `overflow`     | `wrap`     | `wrap` breaks lines at `width`; `fit` scales the font down so the text fits; `crop` cuts the text off at `width`; `overflow` lets the text extend beyond it. `true`/`1`/`yes` are aliases for `overflow`, `false`/`0`/`no` are aliases for `crop`. |
| `letter_spacing` | `0`      | Extra spacing between characters, in pixels. `wrap` accounts for it when measuring lines. |
| `align`        | `left`     | `left`, `center` or `right`.                            |
| `line_spacing` | `4`        | Extra spacing between lines, in pixels.                 |
| `color`        | `black`    | Text color, plain or gradient.                          |
| `stroke_width` | `0`        | Outline width around glyphs, in pixels.                 |
| `stroke_color` | -          | Outline color.                                          |

### Image

| Key       | Default | Description                          |
| --------- | ------- | ------------------------------------ |
| `path`    | -       | Path to the image file.              |
| `filters` | -       | Map of filters applied in key order. |

Filters:

| Key           | Value                   | Description                                      |
| ------------- | ----------------------- | ------------------------------------------------ |
| `crop_top`    | pixels (negative pads)  | Trim the image at the top.                       |
| `crop_bottom` | pixels (negative pads)  | Trim the image at the bottom.                    |
| `crop_left`   | pixels (negative pads)  | Trim the image at the left.                      |
| `crop_right`  | pixels (negative pads)  | Trim the image at the right.                     |
| `crop_box`    | `[x, y, w, h]`          | Keep a rectangle of the source, padding with transparency. |
| `resize`      | `[w, h]`                | Resize; omit one axis to preserve aspect ratio.  |
| `rotate`      | degrees                 | Rotate counter-clockwise, expanding the canvas.  |
| `flip`        | `horizontal`/`vertical` | Flip the image.                                  |
| `opacity`     | `0`-`100`               | Opacity percentage.                              |
| `saturate`    | `0`+ multiplier         | Color saturation multiplier.                     |
| `contrast`    | `0`+ multiplier         | Contrast multiplier.                             |
| `brightness`  | `0`+ multiplier         | Brightness multiplier.                           |
| `greyscale`   | boolean                 | Convert to greyscale.                            |
| `blur`        | radius in pixels        | Gaussian blur.                                   |

Unknown filter names raise an error.

### Line

The line is drawn diagonally inside the rectangle given by `position`:
`[x1, y1, x2, y2]` are the two opposite corners.

| Key         | Required | Description                                                     |
| ----------- | -------- | --------------------------------------------------------------- |
| `position`  | Yes      | `[x1, y1, x2, y2]`: the two corners of the line's bounding rectangle. |
| `thickness` | No       | Line width in pixels (default `1`).                             |
| `color`     | No       | Line color.                                                     |

With `relative_to`, the whole rectangle moves as a block: the coordinates
become offsets from the resolved anchor point. `anchor` works like for other
elements: the selected anchor point of the line's bounding box lands on
`(position[0], position[1])`.

### Shapes

Shapes support `color` (plain or gradient), `outline_color` and
`outline_width` (default width `1`).

| Key         | Required       | Description                                              |
| ----------- | -------------- | -------------------------------------------------------- |
| `rectangle` | `size`         | Optional `corner_radius` and `corners` (4 booleans).      |
| `circle`    | `radius`       | -                                                        |
| `ellipse`   | `size`         | -                                                        |
| `line`      | `end`          | See Line.                                                |
| `polygon`   | `points`       | List of `[x, y]` vertices.                               |
| `regular-polygon` | `radius`, `sides` | -                                            |

## DeckSmith

boceto is the minimal, single-card core of [DeckSmith](https://github.com/Julynx/decksmith):
no web UI, no CSV data files, no deck building. One specification, one image.

If you want to build entire decks instead of single images, use
[DeckSmith](https://github.com/Julynx/decksmith): it renders a stable card
template against a data file, so every card in a deck is generated from one
shared design.

## Development

```bash
uv sync
uv run pytest
uv run ruff check .
```

The regression tests compare rendered cards against committed baseline
images. Because rendering depends on font metrics, re-baseline them after a
deliberate rendering change (see the
[technical description](docs/technical_description.md#83-baseline-sensitivity)):

```bash
uv run python -m tests.regenerate
```

The full architecture documentation lives in
[docs/technical_description.md](docs/technical_description.md).

## License

[GPL-2.0-only](LICENSE)
