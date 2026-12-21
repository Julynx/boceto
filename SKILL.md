---
name: boceto
description: Render a single card image (a card, badge, label, slide, or similar) from a declarative YAML or JSON specification using boceto. Use when an image should be generated from structured data - text, images, shapes, colors, gradients and effects laid out on a canvas - instead of hand-editing pixels.
---

# boceto — agent guide

Boceto is a command-line tool that composes a single card image from a declarative YAML or JSON specification: you describe text, images and shapes with positions, colors and effects, and it draws them onto one canvas. Use it when you need a generated card, badge, label, slide or similar image built from structured data instead of hand-editing pixels.

**Why not generative AI?** Generated images are nondeterministic and burn tokens or credits on every attempt, often get small details and spelling wrong, and are harder to edit than a spec file.

**Why not HTML+CSS?** Rendering it requires a browser plus an awkward screenshot-and-crop step, and it is heavier, slower, more verbose (several files for one graphic), a larger attack surface, and overkill for simple, non-interactive graphics.

## Install

```bash
pip install boceto
```

Requires Python 3.11+. Verify with `boceto --version`.

## Calling it

```bash
boceto card.yaml --output card.png     # spec file -> image file
boceto card.json -o card.png           # same, short flag
cat card.yaml | boceto -o card.png     # spec from stdin
boceto card.yaml > card.png            # PNG bytes to stdout
boceto card.yaml                       # PNG bytes to stdout (default)
boceto card.yaml --format webp         # stdout format (png by default)
```

- The output format for `--output` is inferred from the file extension (`.png`, `.webp`, `.jpg`, `.bmp`, ...).
- Relative image and font paths in the spec resolve against the spec file's directory (or the working directory when reading from stdin).
- Exit codes: `0` success, `1` rendering error (message on stderr), `2` usage error.

## Syntax guide

### Canvas (root of the spec)

| Key                | Required | Default     | Meaning                                                   |
| ------------------ | -------- | ----------- | --------------------------------------------------------- |
| `width`, `height`  | yes      | –           | Canvas size in pixels.                                    |
| `background_color` | no       | transparent | Any plain color (see Colors).                             |
| `elements`         | yes      | –           | List of elements, drawn in order (later elements on top). |

### Common element properties

| Key           | Default         | Meaning                                                                                                                                                                          |
| ------------- | --------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `type`        | –               | `text`, `image`, `line`, `rectangle`, `circle`, `ellipse`, `polygon`, `regular-polygon`.                                                                                         |
| `id`          | –               | Name other elements can anchor to.                                                                                                                                               |
| `position`    | `[0, 0]`        | Absolute `[x, y]`, or offset when `relative_to` is set. Coordinates accept percentages, e.g. `"50%"` (horizontal axis uses the canvas width, vertical the height).               |
| `relative_to` | canvas top-left | `[id, anchor]`: place this element at that anchor point of the referenced element.                                                                                               |
| `anchor`      | `top-left`      | Which point of THIS element lands on `position`: `top-left`, `top-center`, `top-right`, `middle-left`, `center`, `middle-right`, `bottom-left`, `bottom-center`, `bottom-right`. |
| `opacity`     | `100`           | Transparency percentage applied to the whole element.                                                                                                                            |
| `rotation`    | `0`             | Rotation of the whole element around its center, in degrees, counter-clockwise. Supported by every element type.                                                                 |
| `blur`        | `0`             | Gaussian blur radius applied to the whole element.                                                                                                                               |
| `shadow`      | –               | Drop shadow: `{offset: [x, y], blur, color}`.                                                                                                                                    |

The triad of positioning: `position`, `anchor`, and `relative_to`. By default, `anchor` is `top-left`, and `relative_to` is the top-left corner of the canvas. **What this means:** `position` is a vector from the top-left corner of the image to the top-left corner of each element (y is downwards positive). `anchor` specifies which part of the element this position vector is attached to, while `relative_to` is the reference element and its anchor.

Coordinates are in pixels. Fractional coordinates are rounded to the nearest whole pixel; percentages are resolved against the canvas and rounded the same way.

Effects (`opacity`, `rotation`, `blur`, `shadow`) decorate the element without changing its geometry: the element stays anchored to its position, and its bounding box (used by `relative_to`) is unaffected.

### Colors

Every color accepts a component list `[r, g, b]` or `[r, g, b, a]`, a hexadecimal string (`#rgb`, `#rgba`, `#rrggbb`, `#rrggbbaa`) or a named color: `black`, `white`, `red`, `green`, `lime`, `blue`, `yellow`, `cyan`, `magenta`, `orange`, `purple`, `pink`, `brown`, `gray`/`grey`, `lightgray`/`lightgrey`, `darkgray`/`darkgrey`, `transparent`.

The fill `color` of any element can also be a gradient object:

```yaml
color:
  gradient: linear # or radial
  from: "#ff0000" # color at the gradient start
  to: "#0000ff" # color at the gradient end
  angle: 45 # optional, linear only, in degrees, 0 = top-to-bottom
```

Radial gradients radiate from the element center outwards. `stroke_color`, `outline_color` and `shadow.color` only accept plain colors.

### Text (`type: text`)

| Key              | Default     | Meaning                                                                                                                                                                                                                             |
| ---------------- | ----------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `text`           | –           | The string to draw (numbers are cast to text).                                                                                                                                                                                      |
| `font_path`      | PIL default | Path to a TTF/OTF font file, or a list of candidates tried in order.                                                                                                                                                                |
| `font_size`      | `10`        | Font size in pixels.                                                                                                                                                                                                                |
| `font_variant`   | –           | Named variation of a variable font (e.g. `Bold`).                                                                                                                                                                                   |
| `width`          | –           | Width limit in pixels for each line.                                                                                                                                                                                                |
| `overflow`       | `wrap`      | What happens when text exceeds `width`: `wrap` breaks lines, `fit` scales the font down, `crop` cuts the text off, `overflow` lets it extend. `true`/`1`/`yes` are aliases for `overflow`; `false`/`0`/`no` are aliases for `crop`. |
| `letter_spacing` | `0`         | Extra pixels between characters (`wrap` accounts for it).                                                                                                                                                                           |
| `align`          | `left`      | `left`, `center`, `right`.                                                                                                                                                                                                          |
| `line_spacing`   | `4`         | Extra pixels between lines.                                                                                                                                                                                                         |
| `color`          | black       | Text color, plain or gradient.                                                                                                                                                                                                      |
| `stroke_width`   | `0`         | Outline width around glyphs.                                                                                                                                                                                                        |
| `stroke_color`   | –           | Outline color (plain color).                                                                                                                                                                                                        |

### Image (`type: image`)

| Key       | Meaning                                   |
| --------- | ----------------------------------------- |
| `path`    | Image file path.                          |
| `filters` | Map of filters, applied in written order. |

Filters: `crop_top`, `crop_bottom`, `crop_left`, `crop_right` (pixels; negative values pad), `crop_box: [x, y, w, h]` (keeps a rectangle, pads outside with transparency), `resize: [w, h]` (use `null` for one axis to keep aspect ratio), `rotate` (degrees, counter-clockwise), `flip` (`horizontal` or `vertical`), `opacity` (0–100), `saturate`, `contrast`, `brightness` (multipliers, `1` = unchanged), `greyscale` (boolean), `blur` (radius), `rounded_corners` (radius in pixels).

### Line (`type: line`)

The line is drawn diagonally inside the rectangle given by `position`: `[x1, y1, x2, y2]` are the two opposite corners.

| Key         | Default | Meaning                                                               |
| ----------- | ------- | --------------------------------------------------------------------- |
| `position`  | –       | `[x1, y1, x2, y2]`: the two corners of the line's bounding rectangle. |
| `thickness` | `1`     | Line width in pixels.                                                 |
| `color`     | –       | Required. Line color, plain or gradient.                              |

`anchor` and `relative_to` work as for other elements, using the line's bounding box. With `relative_to`, both corners move by the same offset.

### Shapes

All shapes accept `color` (plain or gradient), `outline_color`, `outline_width` (default 1), plus the common properties.

| Type              | Required keys        | Extra keys                                                       |
| ----------------- | -------------------- | ---------------------------------------------------------------- |
| `rectangle`       | `size: [w, h]`       | `corner_radius`, `corners` (4 booleans).                         |
| `circle`          | `radius`             | –                                                                |
| `ellipse`         | `size: [w, h]`       | –                                                                |
| `polygon`         | `points: [[x, y],…]` | – (`position` locates the top-left of the points' bounding box). |
| `regular-polygon` | `radius`, `sides`    | – (rotate with the common `rotation`)                            |

## Practical example — event badge

A common use-case: a badge with a gradient header band, a centered photo with a drop shadow, a divider line, and text anchored to other elements.

```yaml
width: 300
height: 420
background_color: "#f4efe6"
elements:
  - type: rectangle # gradient header band
    size: [300, 64]
    color:
      gradient: linear
      from: "#1c263a"
      to: "#2f4468"
    id: header
  - type: text # card title, centered on the band
    text: "PLAYER CARD"
    font_size: 20
    letter_spacing: 4
    color: [255, 255, 255]
    position: [150, 22]
    anchor: top-center
  - type: text # badge number, right-aligned on the band
    text: "NO. 0017"
    font_size: 12
    color: "#9fb4d4"
    position: [284, 42]
    anchor: top-right
  - type: image # portrait, centered, with a soft drop shadow
    path: photo.jpg
    filters: { resize: [200, 200] }
    position: [50, 88]
    shadow: { offset: [4, 4], blur: 6, color: "#000000" }
    id: photo
  - type: line # divider under the photo
    position: [50, 300, 250, 300]
    thickness: 2
    color: "#2f4468"
  - type: text # name, centered under the photo
    text: "Ada Lovelace"
    font_size: 24
    color: "#101622"
    relative_to: ["photo", "bottom-center"]
    position: [0, 24]
    anchor: top-center
    id: name
  - type: text # role line, centered under the name
    text: "Analyst - London"
    font_size: 14
    color: "#5f7ba8"
    relative_to: ["name", "bottom-center"]
    position: [0, 10]
    anchor: top-center
```

## Verify before sharing

After calling boceto, do not assume the image is correct — inspect the actual output image if you can (open or view the file and look at it). Check that:

- every element is present, positioned and aligned as intended,
- no text is clipped, wrapped badly or overlapping other elements,
- images load, are not distorted, and filters look right,
- colors, gradients and transparency match the intent.

If anything is off, edit the YAML and regenerate, then inspect again. Repeat until the image looks correct, and only share it with the user once it does.

## Links

- [DeckSmith](https://github.com/Julynx/decksmith) — integrates boceto for multi-card workflows that reuse the same card layout across a large deck of cards.
- [boceto repository](https://github.com/Julynx/boceto) — source code.
- [boceto on PyPI](https://pypi.org/project/boceto/) — the published package.
