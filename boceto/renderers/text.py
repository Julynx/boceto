"""
This module contains the TextRenderer class for drawing text on cards.
"""

import operator
from functools import partial
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageDraw, ImageFont

from boceto.effects import apply_effects, has_element_effects
from boceto.gradients import build_gradient
from boceto.utils import apply_anchor, get_wrapped_text

DEFAULT_LINE_SPACING = 4
DEFAULT_FONT_SIZE = 10
OVERFLOW_MODES = ("wrap", "fit", "crop", "overflow")


class TextRenderer:
    """
    A class to render text elements on a card.
    """

    def __init__(self, base_path: Path | None = None):
        self.base_path = base_path

    def render(
        self,
        card: Image.Image,
        element: dict[str, Any],
        calculate_pos_func,
        store_pos_func,
    ) -> Image.Image:
        """
        Draws text on the card.
        Args:
            card (Image.Image): The card image object.
            element (Dict[str, Any]): The text element specification.
            calculate_pos_func (callable): Function to calculate absolute position.
            store_pos_func (callable): Function to store element position.
        Returns:
            Image.Image: The updated card image.
        """
        assert element.pop("type") == "text", "Element type must be 'text'"

        element = self._prepare_text_element(element)

        original_pos = calculate_pos_func(element)
        element["position"] = original_pos

        layer, text_bbox = self._draw_text_layer(card, element)

        if has_element_effects(element):
            region, paste_pos, final_bbox = apply_effects(layer, element, text_bbox)
            if region.width and region.height:
                card.alpha_composite(region, dest=paste_pos)
        else:
            card = Image.alpha_composite(card, layer)
            final_bbox = text_bbox

        if "id" in element:
            store_pos_func(element["id"], final_bbox)

        return card

    def _prepare_text_element(self, element: dict[str, Any]) -> dict[str, Any]:
        """Prepares text element properties."""
        if element["text"] is None:
            element["text"] = " "

        font_size = element.pop("font_size", DEFAULT_FONT_SIZE)
        element["font"] = self._resolve_font(element.pop("font_path", None), font_size)

        if font_variant := element.pop("font_variant", None):
            self._resolve_font_variant(element["font"], font_variant)

        element["overflow"] = element.get("overflow", "wrap")
        element["limit"] = self._resolve_limit(element)
        element["text"] = self._apply_overflow(element)

        if color := element.pop("color", (0, 0, 0)):
            element["color"] = color if isinstance(color, dict) else tuple(color)
        if stroke_color := element.pop("stroke_color", None):
            element["stroke_color"] = tuple(stroke_color)

        return element

    def _resolve_limit(self, element: dict[str, Any]) -> int | None:
        """Resolves the effective width limit from the width key."""
        limit = element.pop("width", None)
        if limit is None:
            if element["overflow"] in ("fit", "crop"):
                raise ValueError(
                    f"overflow: {element['overflow']} requires width"
                )
            return None
        return int(limit)

    def _apply_overflow(self, element: dict[str, Any]) -> str:
        """Applies the overflow mode to the text and returns the resulting text."""
        text = element["text"]
        limit = element["limit"]
        font = element["font"]

        if element["overflow"] == "wrap":
            if limit is None:
                return text
            measure = None
            if element.get("letter_spacing"):
                spacing = int(element["letter_spacing"])
                measure = partial(
                    self._letter_spaced_line_width, font=font, spacing=spacing
                )
            return get_wrapped_text(text, font, limit, measure)

        if element["overflow"] == "fit":
            return self._fit_text(text, font, limit, element)

        return text

    def _fit_text(
        self,
        text: str,
        font: ImageFont.FreeTypeFont,
        limit: int,
        element: dict[str, Any],
    ) -> str:
        """Scales the font size down until the widest line fits the limit."""
        width = self._text_width(text, font)
        if width <= limit:
            return text
        scale = limit / width
        new_size = max(1, int(font.size * scale))
        font = self._rebuild_font(font, new_size, element.get("font_variant"))
        for _ in range(2):
            width = self._text_width(text, font)
            if width <= limit:
                break
            new_size = max(1, int(new_size * limit / width))
            font = self._rebuild_font(font, new_size, element.get("font_variant"))
        element["font"] = font
        return text

    def _text_width(self, text: str, font: ImageFont.FreeTypeFont) -> float:
        """Returns the width of the widest line of text."""
        return max((font.getlength(line) for line in text.split("\n")), default=0)

    def _rebuild_font(
        self,
        font: ImageFont.FreeTypeFont,
        size: int,
        font_variant: str | None,
    ) -> ImageFont.FreeTypeFont:
        """Rebuilds a font at a new size, keeping its variation."""
        font_path = getattr(font, "path", None)
        if isinstance(font_path, (str, Path)) and Path(font_path).exists():
            new_font = ImageFont.truetype(str(font_path), size, encoding="unic")
        else:
            new_font = ImageFont.load_default(size)
        try:
            names = font.get_variation_names()
        except (AttributeError, OSError):
            names = []
        if font_variant and names:
            new_font.set_variation_by_name(font_variant)
        return new_font

    def _resolve_font(
        self, font_path: list[str] | None, font_size: int
    ) -> ImageFont.ImageFont:
        """Resolves the first loadable font of a fallback chain."""
        if not font_path:
            return ImageFont.load_default(font_size)
        errors = []
        for candidate in font_path:
            try:
                return self._load_font_file(candidate, font_size)
            except OSError as exc:
                errors.append(f"{candidate}: {exc}")
        raise OSError(
            "Could not load any font: " + "; ".join(errors)
        )

    def _load_font_file(self, font_path: str, font_size: int) -> ImageFont.FreeTypeFont:
        """Loads a single font file, resolving relative paths."""
        if self.base_path and not Path(font_path).is_absolute():
            potential_path = self.base_path / font_path
            if potential_path.exists():
                font_path = str(potential_path)
        return ImageFont.truetype(font_path, font_size, encoding="unic")

    def _resolve_font_variant(self, font: ImageFont.FreeTypeFont, font_variant: str):
        """Resolves and sets the font variant."""
        try:
            names = font.get_variation_names()
        except (AttributeError, OSError):
            names = []

        names = [
            name.decode("utf-8") if isinstance(name, bytes) else name for name in names
        ]

        if names:
            if font_variant not in names:
                raise ValueError(
                    f"Font variant '{font_variant}' not found. "
                    f"Available variants: {', '.join(names)}"
                )
            font.set_variation_by_name(font_variant)
        else:
            try:
                font.set_variation_by_name(font_variant)
            except (AttributeError, OSError) as exc:
                raise ValueError(
                    f"Font variant '{font_variant}' not supported for this font."
                ) from exc

    def _draw_text_layer(
        self, card: Image.Image, element: dict[str, Any]
    ) -> tuple[Image.Image, tuple[int, int, int, int]]:
        """Draws the text onto a transparent layer and returns layer and bbox."""
        layer = Image.new("RGBA", card.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(layer, "RGBA")

        draw_kwargs = self._get_draw_kwargs(element)
        text = element["text"]
        font = element["font"]
        position = element["position"]

        if "anchor" in element:
            text_bbox = self._measure_text(draw, element, xy=(0, 0))
            anchor_point = apply_anchor(text_bbox, element.pop("anchor"))
            position = tuple(map(operator.sub, position, anchor_point))
            element["position"] = position

        paint = element.get("color")
        if isinstance(paint, dict):
            self._draw_gradient_text(layer, element)
        elif element.get("letter_spacing"):
            self._draw_letter_spaced(draw, element)
        else:
            draw.text(
                xy=position,
                text=text,
                fill=paint,
                font=font,
                **draw_kwargs,
            )

        if element["overflow"] == "crop" and element["limit"] is not None:
            self._crop_layer(layer, position[0] + element["limit"])

        text_bbox = self._measure_text(draw, element)
        if element["overflow"] == "crop":
            text_bbox = (
                text_bbox[0],
                text_bbox[1],
                min(text_bbox[2], int(position[0]) + element["limit"]),
                text_bbox[3],
            )
        return layer, text_bbox

    def _draw_gradient_text(
        self, layer: Image.Image, element: dict[str, Any]
    ):
        """
        Fills the text with a gradient paint.

        The text ink is drawn into a mask, a gradient is built over the ink
        bounding box and composited through it. The stroke, when it has its
        own color, is drawn solid underneath.
        """
        draw = ImageDraw.Draw(layer, "RGBA")
        paint = element["color"]
        stroke_width = element.get("stroke_width", 0)
        stroke_color = element.get("stroke_color")
        stroke_mask_width = 0 if stroke_color else stroke_width

        fill_mask = Image.new("L", layer.size, 0)
        mask_draw = ImageDraw.Draw(fill_mask)
        if element.get("letter_spacing"):
            self._draw_letter_spaced(
                mask_draw, element, fill=255, stroke_width=stroke_mask_width
            )
        else:
            mask_draw.text(
                xy=element["position"],
                text=element["text"],
                fill=255,
                font=element["font"],
                spacing=element.get("line_spacing", DEFAULT_LINE_SPACING),
                align=element.get("align", "left"),
                stroke_width=stroke_mask_width,
            )
        ink_bbox = fill_mask.getbbox()
        if ink_bbox is None:
            return

        if stroke_width and stroke_color:
            if element.get("letter_spacing"):
                self._draw_letter_spaced(draw, element, fill=stroke_color)
            else:
                draw.text(
                    xy=element["position"],
                    text=element["text"],
                    fill=stroke_color,
                    font=element["font"],
                    spacing=element.get("line_spacing", DEFAULT_LINE_SPACING),
                    align=element.get("align", "left"),
                    stroke_width=stroke_width,
                    stroke_fill=stroke_color,
                )

        size = (ink_bbox[2] - ink_bbox[0], ink_bbox[3] - ink_bbox[1])
        gradient_image = build_gradient(
            size,
            tuple(paint["from"]),
            tuple(paint["to"]),
            paint["gradient"],
            paint.get("angle", 0),
        )
        gradient_image.putalpha(
            ImageChops.multiply(
                gradient_image.getchannel("A"), fill_mask.crop(ink_bbox)
            )
        )
        layer.alpha_composite(gradient_image, dest=(ink_bbox[0], ink_bbox[1]))

    def _get_draw_kwargs(self, element: dict[str, Any]) -> dict[str, Any]:
        """Collects the keyword arguments for ImageDraw.text."""
        return {
            "spacing": element.get("line_spacing", DEFAULT_LINE_SPACING),
            "align": element.get("align", "left"),
            "stroke_width": element.get("stroke_width", 0),
            "stroke_fill": element.get("stroke_color"),
        }

    def _get_measure_kwargs(self, element: dict[str, Any]) -> dict[str, Any]:
        """Collects the keyword arguments for anchor and storage measurements."""
        return {
            "spacing": element.get("line_spacing", DEFAULT_LINE_SPACING),
            "align": element.get("align", "left"),
        }

    def _measure_text(
        self,
        draw: ImageDraw.ImageDraw,
        element: dict[str, Any],
        xy: tuple[int, int] | None = None,
    ) -> tuple[int, int, int, int]:
        """Measures the text bounding box at a position (final by default)."""
        if element.get("letter_spacing"):
            return self._measure_letter_spaced(
                element, element["position"] if xy is None else xy
            )
        bbox = draw.textbbox(
            xy=element["position"] if xy is None else xy,
            text=element["text"],
            font=element["font"],
            stroke_width=element.get("stroke_width", 0),
            **self._get_measure_kwargs(element),
        )
        return bbox

    def _measure_letter_spaced(
        self, element: dict[str, Any], xy: tuple[float, float]
    ) -> tuple[int, int, int, int]:
        """
        Measures the ink bounding box of letter-spaced text at a position.

        Mirrors _draw_letter_spaced: every character is drawn individually, so
        the box is the union of the per-character ink boxes along each line.
        """
        font = element["font"]
        stroke_width = element.get("stroke_width", 0)
        spacing = int(element.get("letter_spacing", 0))
        line_spacing = element.get("line_spacing", DEFAULT_LINE_SPACING)
        align = element.get("align", "left")
        ascent, descent = font.getmetrics()
        line_height = ascent + descent
        lines = element["text"].split("\n")
        line_widths = [
            self._letter_spaced_line_width(line, font, spacing) for line in lines
        ]
        block_width = max(line_widths, default=0)

        x, y = xy
        bbox = None
        for line, line_width in zip(lines, line_widths, strict=True):
            cursor = x + self._align_offset(align, block_width - line_width)
            for char in line:
                char_left, char_top, char_right, char_bottom = font.getbbox(
                    char, stroke_width=stroke_width
                )
                char_box = (
                    cursor + char_left,
                    y + char_top,
                    cursor + char_right,
                    y + char_bottom,
                )
                bbox = (
                    char_box
                    if bbox is None
                    else (
                        min(bbox[0], char_box[0]),
                        min(bbox[1], char_box[1]),
                        max(bbox[2], char_box[2]),
                        max(bbox[3], char_box[3]),
                    )
                )
                cursor += font.getlength(char) + spacing
            y += line_height + line_spacing

        if bbox is None:
            return (round(x), round(y), round(x), round(y))
        return tuple(round(value) for value in bbox)

    def _letter_spaced_size(self, element: dict[str, Any]) -> tuple[float, float]:
        """Returns the width and height of the letter-spaced text block."""
        font = element["font"]
        spacing = int(element.get("letter_spacing", 0))
        line_spacing = element.get("line_spacing", DEFAULT_LINE_SPACING)
        lines = element["text"].split("\n")
        line_widths = [
            self._letter_spaced_line_width(line, font, spacing) for line in lines
        ]
        ascent, descent = font.getmetrics()
        line_height = ascent + descent
        width = max(line_widths, default=0)
        height = len(lines) * line_height + (len(lines) - 1) * line_spacing
        return width, height

    def _letter_spaced_line_width(
        self, line: str, font: ImageFont.ImageFont, spacing: int
    ) -> float:
        """Returns the rendered width of one letter-spaced line."""
        if not line:
            return 0
        return sum(font.getlength(char) for char in line) + spacing * (len(line) - 1)

    def _draw_letter_spaced(
        self,
        draw: ImageDraw.ImageDraw,
        element: dict[str, Any],
        fill: Any = None,
        stroke_width: int | None = None,
    ):
        """Draws text with extra spacing between characters."""
        font = element["font"]
        spacing = int(element.get("letter_spacing", 0))
        line_spacing = element.get("line_spacing", DEFAULT_LINE_SPACING)
        align = element.get("align", "left")
        x, y = element["position"]
        block_width, _ = self._letter_spaced_size(element)
        ascent, descent = font.getmetrics()
        line_height = ascent + descent
        if fill is None:
            fill = element.get("color")
        if stroke_width is None:
            stroke_width = element.get("stroke_width", 0)

        for line in element["text"].split("\n"):
            line_width = self._letter_spaced_line_width(line, font, spacing)
            offset = self._align_offset(
                align, align_target_width=block_width - line_width
            )
            cursor = x + offset
            for char in line:
                draw.text(
                    xy=(cursor, y),
                    text=char,
                    fill=fill,
                    font=font,
                    stroke_width=stroke_width,
                    stroke_fill=element.get("stroke_color"),
                )
                cursor += font.getlength(char) + spacing
            y += line_height + line_spacing

    def _align_offset(self, align: str, align_target_width: float) -> float:
        """Returns the horizontal offset for an alignment mode."""
        if align == "center":
            return align_target_width / 2
        if align == "right":
            return align_target_width
        return 0

    def _crop_layer(self, layer: Image.Image, cut_x: float):
        """Hides all layer content to the right of a cut position."""
        cut_x = int(cut_x)
        if cut_x >= layer.width:
            return
        mask = Image.new("L", layer.size, 0)
        mask_draw = ImageDraw.Draw(mask)
        mask_draw.rectangle((cut_x, 0, layer.width, layer.height), fill=255)
        transparent = Image.new("RGBA", layer.size, (0, 0, 0, 0))
        layer.paste(transparent, (0, 0), mask)
