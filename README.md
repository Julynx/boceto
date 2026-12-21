# boceto

[[PYPI]](https://pypi.org/project/boceto/) | [[SKILL]](https://raw.githubusercontent.com/Julynx/boceto/refs/heads/main/SKILL.md) | [[LICENSE]](https://raw.githubusercontent.com/Julynx/boceto/refs/heads/main/LICENSE)

![boceto showcase: the Jazz Night ticket above the YAML spec that renders it](docs/showcase.png)

boceto renders a single card image from a YAML or JSON specification.

The showcase above is rendered from [docs/showcase.yaml](docs/showcase.yaml). Theater photo: [Rennes Opéra salle](https://commons.wikimedia.org/wiki/File:Rennes_Op%C3%A9ra_salle.jpg) by Pymouss, [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/), via Wikimedia Commons.

## Why not just HTML + CSS?

We compared boceto against an HTML + CSS rendering workflow on Playwright (Chromium) across [10 realistic designs](benchmarks/designs); here are the results:

<br>

![boceto vs Playwright (HTML+CSS) benchmark: 2.4x faster, 11.1x less memory, 1.9x smaller source, 11% fewer tokens, 1.44x smaller PNG output, 27x smaller install](benchmarks/comparison.png)

<div align="center"><sup><em>This diagram was rendered using boceto</em>.</sup></div>

<br>

The HTML + CSS combo is very powerful and flexible for interactive designs and applications. However, you cannot render HTML directly into an image; for that you need to spawn a browser, pass the files for it to render, and capture the output.

For rendering static designs as images, boceto was found to be faster (2.4x), lighter (11.1x less memory, 1.9x smaller source, 27x smaller install), and more secure.

## Installation

```bash
pip install boceto
```

Or, from a clone of this repository:

```bash
uv sync
```

## Usage

```bash
boceto card.yaml --output card.png
boceto card.json --output card.png
cat card.yaml | boceto --output card.png

boceto card.yaml --scale 2 --output card_2x.png
boceto card.yaml --info
boceto card.yaml --debug --output debug.png

boceto --schema > boceto.schema.json
```

- `boceto` accepts a YAML or JSON spec file, or reads one from stdin when no file is given.
- `--output` infers the image format from the file extension. Without `--output`, the image is written to stdout as PNG bytes. Use `--format` to choose another format for stdout.
- `--scale` multiplies the canvas, geometry and font sizes.
- `--info` prints element bounding boxes as JSON.
- `--debug` draws element ids and bounding box outlines on the image.
- `--schema` prints a JSON Schema for editor validation and exits without rendering.
- Relative image and font paths resolve against the spec file's directory, or the working directory when reading from stdin.
- Exit codes: `0` success, `1` rendering error, `2` usage error.

## Specification

A spec defines a canvas and an ordered list of elements. Elements are drawn in list order, so later elements appear on top. Any element with an `id` can be referenced by later elements through `relative_to`.

A minimal example:

![boceto minimal example: a rounded navy panel with a gradient, a drop shadow, a gold accent line and the text "Hello, boceto"](docs/minimal_example.png)

```yaml
width: 400
height: 200
background_color: "#101622"
elements:
  - type: rectangle
    size: [340, 120]
    position: [30, 40]
    corner_radius: 16
    color:
      gradient: linear
      from: "#2a3d63"
      to: "#141c2f"
      angle: 45
    shadow:
      offset: [0, 6]
      blur: 12
      color: "#00000080"
    id: panel

  - type: text
    text: Hello, boceto
    font_size: 30
    color: white
    position: [24, 20]
    relative_to: [panel, top-left]

  - type: line
    position: [24, 64, 120, 64]
    thickness: 2
    color: "#f6c344"
    relative_to: [panel, top-left]

  - type: text
    text: Rendered from one YAML file.
    font_size: 14
    color: "#9fb4d4"
    position: [24, 78]
    relative_to: [panel, top-left]
```

### Canvas

| Key                | Required | Default     | Description                            |
| ------------------ | -------- | ----------- | -------------------------------------- |
| `width`, `height`  | Yes      | -           | Canvas size in pixels.                 |
| `background_color` | No       | transparent | Canvas color. Accepts any plain color. |
| `elements`         | Yes      | -           | List of elements to draw.              |

### Common element properties

| Key           | Default         | Description                                                                                                                                                                     |
| ------------- | --------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `type`        | -               | `text`, `image`, `rectangle`, `circle`, `ellipse`, `line`, `polygon` or `regular-polygon`.                                                                                      |
| `id`          | -               | Name later elements can use in `relative_to`.                                                                                                                                   |
| `position`    | `[0, 0]`        | `[x, y]` vector, or offset when `relative_to` is set. Lines use `[x1, y1, x2, y2]`.                                                                                             |
| `relative_to` | canvas top-left | `[id, anchor]`: reference element and the point on it that `position` starts from.                                                                                              |
| `anchor`      | `top-left`      | Point of this element attached to `position`: `top-left`, `top-center`, `top-right`, `middle-left`, `center`, `middle-right`, `bottom-left`, `bottom-center` or `bottom-right`. |
| `opacity`     | `100`           | Opacity percentage applied to the whole element.                                                                                                                                |
| `rotation`    | `0`             | Rotation around the element's center, in degrees. Supported by every element type.                                                                                              |
| `blur`        | `0`             | Gaussian blur radius applied to the whole element.                                                                                                                              |
| `shadow`      | -               | Drop shadow object: `{offset: [x, y], blur, color}`.                                                                                                                            |

The triad of positioning: `position`, `anchor`, and `relative_to`. By default, `anchor` is `top-left`, and `relative_to` is the top-left corner of the canvas. **What this means:** `position` is a vector from the top-left corner of the image to the top-left corner of each element (y is downwards positive). `anchor` specifies which part of the element this position vector is attached to, while `relative_to` is the reference element and its anchor.

Coordinates are in pixels. Fractional coordinates are rounded to the nearest whole pixel. Percentage strings such as `"50%"` resolve against the canvas width for horizontal values and the canvas height for vertical values, then round the same way.

### Colors

A color can be:

- a component list `[r, g, b]` or `[r, g, b, a]` with values from `0` to `255`,
- a hex string `#rgb`, `#rgba`, `#rrggbb` or `#rrggbbaa`,
- a named color: `black`, `white`, `red`, `green`, `lime`, `blue`, `yellow`, `cyan`, `magenta`, `orange`, `purple`, `pink`, `brown`, `gray`, `grey`, `lightgray`, `lightgrey`, `darkgray`, `darkgrey` or `transparent`.

The fill `color` of any element can also be a gradient:

```yaml
color:
  gradient: linear   # or radial
  from: "#ff0000"    # color at the start
  to: "#0000ff"      # color at the end
  angle: 45          # optional, linear only
```

Linear gradients run from `from` to `to`. Angle `0` runs top to bottom, and positive angles rotate the direction counter-clockwise. Radial gradients radiate from the element center outwards. `stroke_color`, `outline_color` and `shadow.color` accept plain colors only.

### Text

`type: text`

| Key              | Default     | Description                                                                                                                                                         |
| ---------------- | ----------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `text`           | -           | Text to draw. Numbers are converted to strings.                                                                                                                     |
| `font_path`      | PIL default | Path to a TTF or OTF font, or a list of candidate paths tried in order.                                                                                             |
| `font_size`      | `10`        | Font size in pixels.                                                                                                                                                |
| `font_variant`   | -           | Named variation of a variable font, such as `Bold`.                                                                                                                 |
| `width`          | -           | Width limit in pixels.                                                                                                                                              |
| `overflow`       | `wrap`      | How text behaves past `width`: `wrap`, `fit`, `crop` or `overflow`. `true`, `1` and `yes` are aliases for `overflow`; `false`, `0` and `no` are aliases for `crop`. |
| `align`          | `left`      | `left`, `center` or `right`.                                                                                                                                        |
| `letter_spacing` | `0`         | Extra pixels between characters.                                                                                                                                    |
| `line_spacing`   | `4`         | Extra pixels between lines.                                                                                                                                         |
| `color`          | `black`     | Text color, plain or gradient.                                                                                                                                      |
| `stroke_width`   | `0`         | Outline width around glyphs.                                                                                                                                        |
| `stroke_color`   | -           | Outline color, plain only.                                                                                                                                          |

`wrap` breaks lines to fit `width`, `fit` shrinks the font to fit `width`, `crop` cuts text off at `width`, and `overflow` lets text extend past it. `fit` and `crop` require `width`.

### Image

`type: image`

| Key       | Required | Description                         |
| --------- | -------- | ----------------------------------- |
| `path`    | Yes      | Path to the image file.             |
| `filters` | No       | Filters to apply, in written order. |

Supported filters:

| Key           | Value                      | Description                                                               |
| ------------- | -------------------------- | ------------------------------------------------------------------------- |
| `crop_top`    | pixels, negative pads      | Trim the top edge.                                                        |
| `crop_bottom` | pixels, negative pads      | Trim the bottom edge.                                                     |
| `crop_left`   | pixels, negative pads      | Trim the left edge.                                                       |
| `crop_right`  | pixels, negative pads      | Trim the right edge.                                                      |
| `crop_box`    | `[x, y, w, h]`             | Keep a rectangle of the source. Areas outside the source are transparent. |
| `resize`      | `[w, h]`                   | Resize. Use `null` for one axis to preserve the aspect ratio.             |
| `rotate`      | degrees, integer           | Rotate counter-clockwise. The canvas expands to fit.                      |
| `flip`        | `horizontal` or `vertical` | Flip the image.                                                           |
| `opacity`     | `0` to `100`               | Opacity percentage.                                                       |
| `saturate`    | multiplier, `1` unchanged  | Color saturation.                                                         |
| `contrast`    | multiplier, `1` unchanged  | Contrast.                                                                 |
| `brightness`  | multiplier, `1` unchanged  | Brightness.                                                               |
| `greyscale`   | boolean                    | Convert to greyscale.                                                     |
| `blur`        | radius in pixels           | Gaussian blur.                                                            |
| `rounded_corners` | radius in pixels       | Round the image corners, making the area outside transparent.             |

### Line

`type: line`

A line is drawn between two opposite corners of a rectangle. Its `position` takes four values instead of two: `[x1, y1, x2, y2]`.

| Key         | Default | Description                                                  |
| ----------- | ------- | ------------------------------------------------------------ |
| `position`  | -       | Required. `[x1, y1, x2, y2]`, the corners the line connects. |
| `thickness` | `1`     | Line width in pixels.                                        |
| `color`     | -       | Required. Line color, plain or gradient.                     |

`anchor` and `relative_to` work as for other elements, using the line's bounding box. With `relative_to`, both corners move by the same offset.

### Shapes

Shapes accept `color` (plain or gradient), `outline_color`, `outline_width` (default `1`) and all common properties.

| Type              | Required keys           | Extra keys                                                                              |
| ----------------- | ----------------------- | --------------------------------------------------------------------------------------- |
| `rectangle`       | `size: [w, h]`          | `corner_radius`, `corners` (4 booleans: top-left, top-right, bottom-right, bottom-left) |
| `circle`          | `radius`                | -                                                                                       |
| `ellipse`         | `size: [w, h]`          | -                                                                                       |
| `polygon`         | `points: [[x, y], ...]` | -                                                                                       |
| `regular-polygon` | `radius`, `sides`       | -                                                                                       |

For a polygon, `position` locates the top-left of the bounding box around its points, and `anchor` refers to that box. Rotate a regular polygon with the common `rotation` property.

### Python API

```python
from boceto import CardBuilder, load_spec, render_card

spec = {"width": 250, "height": 350, "elements": [...]}
image = render_card(spec)
image = render_card(spec, scale=2)

spec, base_path = load_spec("card.yaml")
builder = CardBuilder(spec, base_path)
image = builder.render()
boxes = builder.element_positions
```

`render_card` returns a Pillow RGBA image. `CardBuilder` exposes the rendered element bounding boxes through `element_positions`, keyed by element `id`.

## DeckSmith

boceto is the single-card core of [DeckSmith](https://github.com/Julynx/decksmith). For rendering a whole deck from one shared template, use DeckSmith.

## Development

```bash
uv sync
uv run pytest
uv run ruff check .
```

Regression tests compare rendered cards against committed baseline images. Rendering depends on font metrics, so re-baseline deliberately after an intended rendering change. See the [technical description](docs/technical_description.md#83-baseline-sensitivity).

```bash
uv run python -m tests.regenerate
```

Architecture notes for contributors are in [docs/technical_description.md](docs/technical_description.md).

## License

[GPL-2.0-only](LICENSE)
