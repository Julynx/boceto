# boceto

A command-line tool to render a single card image from a YAML or JSON specification.

It is the minimal, single-card core of [DeckSmith](https://github.com/Julynx/decksmith):
no web UI, no CSV data files, no deck building. One specification, one image.

## Showcase

This card was rendered with `uv run boceto docs/showcase.json -o docs/showcase.png`.

<table>
<tr>
<td valign="top">

```json
{
    "width": 400,
    "height": 528,
    "background_color": [16, 22, 34],
    "elements": [
        {
            "id": "photo",
            "type": "image",
            "path": "../tests/data/resources/example.webp",
            "filters": {
                "crop_box": [0, 0, 1920, 1080],
                "resize": [400, 350]
            },
            "position": [0, 0]
        },
        {
            "type": "rectangle",
            "size": [352, 130],
            "corner_radius": 12,
            "color": [28, 38, 58],
            "id": "info-panel",
            "position": [24, 20],
            "relative_to": ["photo", "bottom-left"]
        },
        {
            "id": "title",
            "type": "text",
            "text": "boceto",
            "font_path": "../tests/data/resources/noto_sans_jp.ttf",
            "font_size": 26,
            "font_variant": "Bold",
            "color": [255, 255, 255],
            "position": [20, 14],
            "relative_to": ["info-panel", "top-left"]
        },
        {
            "id": "tagline",
            "type": "text",
            "text": "A single specification,\none rendered card.",
            "font_path": "../tests/data/resources/noto_sans_jp.ttf",
            "font_size": 20,
            "color": [176, 190, 214],
            "line_spacing": 6,
            "position": [20, 52],
            "relative_to": ["info-panel", "top-left"]
        },
        {
            "id": "label",
            "type": "text",
            "text": "Mansion",
            "font_path": "../tests/data/resources/noto_sans_jp.ttf",
            "font_size": 34,
            "font_variant": "Bold",
            "color": [255, 255, 255],
            "stroke_width": 2,
            "stroke_color": [16, 22, 34],
            "position": [24, -56],
            "relative_to": ["photo", "bottom-left"]
        }
    ]
}
```

</td>
<td valign="top"><img src="docs/showcase.png" width="280" alt="Card rendered from docs/showcase.json"></td>
</tr>
</table>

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

The specification defines the card canvas and the elements drawn on it, in order:

```yaml
width: 250
height: 350
background_color: [255, 255, 255]
elements:
  - id: title
    type: text
    text: "Mansion"
    font_path: arial.ttf
    font_size: 18
    position: [125, 15]
    anchor: top-center
  - type: image
    path: mansion.webp
    filters:
      resize: [200, 200]
    position: [0, 15]
    relative_to: [title, bottom-center]
```

Elements are drawn in list order. Any element with an `id` can be used as a
reference by later elements through `relative_to` and `anchor`.

### Canvas

| Key                | Required | Default     | Description                  |
| ------------------ | -------- | ----------- | ---------------------------- |
| `width`, `height`  | Yes      | -           | Canvas size in pixels.       |
| `background_color` | No       | transparent | Canvas color as `[r, g, b]`. |
| `elements`         | Yes      | -           | List of elements to draw.    |

### Common element properties

| Key           | Default   | Description                                                                |
| ------------- | --------- | -------------------------------------------------------------------------- |
| `type`        | -         | One of `text`, `image`, `rectangle`, `circle`, `ellipse`, `polygon`, `regular-polygon`. |
| `id`          | -         | Name used by later elements for `relative_to`.                              |
| `position`    | `[0, 0]`  | Absolute `[x, y]` position, or offset when `relative_to` is set.            |
| `relative_to` | -         | `[id, anchor]`: place the element at the given anchor of another element.   |
| `anchor`      | -         | Which point of this element lands on `position`. One of `top-left`, `top-center`, `top-right`, `middle-left`, `center`, `middle-right`, `bottom-left`, `bottom-center`, `bottom-right`. |

Without `anchor`, the position is the element's top-left corner.
Without `relative_to`, the position is relative to the canvas top-left corner.

### Text

| Key            | Default    | Description                                             |
| -------------- | ---------- | ------------------------------------------------------- |
| `text`         | -          | Text to draw.                                           |
| `font_path`    | PIL default| Path to a TrueType font file.                           |
| `font_size`    | `10`       | Font size in pixels.                                    |
| `font_variant` | -          | Named variation of a variable font, e.g. `Bold`.        |
| `width`        | -          | Wrap the text at this width, in pixels.                 |
| `align`        | `left`     | `left`, `center` or `right`.                            |
| `line_spacing` | `4`        | Extra spacing between lines, in pixels.                 |
| `color`        | `black`    | Text color as `[r, g, b]`.                              |
| `stroke_width` | `0`        | Outline width around glyphs, in pixels.                 |
| `stroke_color` | -          | Outline color as `[r, g, b]`.                           |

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

### Shapes

Shapes support `color`, `outline_color` and `outline_width` (default width `1`).

| Key         | Required       | Description                                              |
| ----------- | -------------- | -------------------------------------------------------- |
| `rectangle` | `size`         | Optional `corner_radius` and `corners` (4 booleans).      |
| `circle`    | `radius`       | -                                                        |
| `ellipse`   | `size`         | -                                                        |
| `polygon`   | `points`       | List of `[x, y]` vertices.                               |
| `regular-polygon` | `radius`, `sides` | Optional `rotation` in degrees.              |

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
