"""
This module contains the ShapeRenderer class for drawing shapes on cards.
"""

import operator
from typing import Any

from PIL import Image, ImageChops, ImageDraw

from boceto.effects import apply_effects, has_element_effects
from boceto.gradients import build_gradient
from boceto.utils import apply_anchor

DEFAULT_OUTLINE_WIDTH = 1


class ShapeRenderer:
    """
    A class to render shape elements on a card.
    """

    def render(
        self,
        card: Image.Image,
        element: dict[str, Any],
        calculate_pos_func,
        store_pos_func,
    ) -> Image.Image:
        """
        Draws a shape on the card.
        Args:
            card (Image.Image): The card image object.
            element (Dict[str, Any]): The shape element specification.
            calculate_pos_func (callable): Function to calculate absolute position.
            store_pos_func (callable): Function to store element position.
        Returns:
            Image.Image: The updated card image.
        """
        element_type = element.get("type")
        draw_methods = {
            "circle": self._draw_shape_circle,
            "ellipse": self._draw_shape_ellipse,
            "line": self._draw_shape_line,
            "polygon": self._draw_shape_polygon,
            "regular-polygon": self._draw_shape_regular_polygon,
            "rectangle": self._draw_shape_rectangle,
        }

        if draw_method := draw_methods.get(element_type):
            return draw_method(card, element, calculate_pos_func, store_pos_func)
        return card

    def _draw_shape_generic(
        self,
        card: Image.Image,
        element: dict[str, Any],
        draw_func,
        size_func,
        calculate_pos_func,
        store_pos_func,
    ) -> Image.Image:
        """Generic method to draw shapes."""
        size = size_func(element)
        absolute_pos = calculate_pos_func(element)

        if "color" in element:
            color = element["color"]
            element["fill"] = color if isinstance(color, dict) else tuple(color)
        if "outline_color" in element:
            element["outline_color"] = tuple(element["outline_color"])

        if "anchor" in element:
            anchor_offset = apply_anchor(size, element.pop("anchor"))
            absolute_pos = tuple(map(operator.sub, absolute_pos, anchor_offset))

        layer = Image.new("RGBA", card.size, (0, 0, 0, 0))
        layer_draw = ImageDraw.Draw(layer, "RGBA")

        if isinstance(element.get("fill"), dict):
            self._draw_gradient(
                layer, element, absolute_pos, size, draw_func, element["fill"]
            )
        else:
            draw_func(layer_draw, absolute_pos, element)

        bbox = (
            absolute_pos[0],
            absolute_pos[1],
            absolute_pos[0] + size[0],
            absolute_pos[1] + size[1],
        )

        if has_element_effects(element):
            region, paste_pos, final_bbox = apply_effects(layer, element, bbox)
            if region.width and region.height:
                card.alpha_composite(region, dest=paste_pos)
        else:
            card = Image.alpha_composite(card, layer)
            final_bbox = bbox

        if "id" in element:
            store_pos_func(element["id"], final_bbox)
        return card

    def _draw_gradient(
        self,
        layer: Image.Image,
        element: dict[str, Any],
        absolute_pos: tuple[int, int],
        size: tuple[int, int],
        draw_func,
        paint: dict[str, Any],
    ):
        """Draws the shape filled with a gradient paint through a shape mask."""
        left = round(absolute_pos[0])
        top = round(absolute_pos[1])
        width = round(size[0])
        height = round(size[1])
        gradient_image = build_gradient(
            (width, height),
            tuple(paint["from"]),
            tuple(paint["to"]),
            paint["gradient"],
            paint.get("angle", 0),
        )
        mask = Image.new("L", layer.size, 0)
        mask_draw = ImageDraw.Draw(mask)
        filled_element = element | {"fill": 255}
        draw_func(mask_draw, (left, top), filled_element)
        mask = mask.crop((left, top, left + width, top + height))
        gradient_image.putalpha(
            ImageChops.multiply(gradient_image.getchannel("A"), mask)
        )
        layer.alpha_composite(gradient_image, dest=(left, top))
        if element.get("outline_color") is not None:
            layer_draw = ImageDraw.Draw(layer, "RGBA")
            draw_func(layer_draw, (left, top), element | {"fill": None})

    def _draw_shape_circle(
        self,
        card: Image.Image,
        element: dict[str, Any],
        calculate_pos_func,
        store_pos_func,
    ) -> Image.Image:
        assert element.pop("type") == "circle", "Element type must be 'circle'"
        radius = element["radius"]

        def draw(layer_draw, pos, element):
            center_pos = (pos[0] + radius, pos[1] + radius)
            layer_draw.circle(
                center_pos,
                radius,
                fill=element.get("fill", None),
                outline=element.get("outline_color", None),
                width=element.get("outline_width", DEFAULT_OUTLINE_WIDTH),
            )

        return self._draw_shape_generic(
            card,
            element,
            draw,
            lambda _: (radius * 2, radius * 2),
            calculate_pos_func,
            store_pos_func,
        )

    def _draw_shape_ellipse(
        self,
        card: Image.Image,
        element: dict[str, Any],
        calculate_pos_func,
        store_pos_func,
    ) -> Image.Image:
        assert element.pop("type") == "ellipse", "Element type must be 'ellipse'"
        size = element["size"]

        def draw(layer_draw, pos, element):
            bbox = (pos[0], pos[1], pos[0] + size[0], pos[1] + size[1])
            layer_draw.ellipse(
                bbox,
                fill=element.get("fill", None),
                outline=element.get("outline_color", None),
                width=element.get("outline_width", DEFAULT_OUTLINE_WIDTH),
            )

        return self._draw_shape_generic(
            card, element, draw, lambda _: size, calculate_pos_func, store_pos_func
        )

    def _draw_shape_line(
        self,
        card: Image.Image,
        element: dict[str, Any],
        calculate_pos_func,
        store_pos_func,
    ) -> Image.Image:
        assert element.pop("type") == "line", "Element type must be 'line'"
        thickness = element.get("thickness", DEFAULT_OUTLINE_WIDTH)
        if "color" in element:
            color = element["color"]
            element["fill"] = color if isinstance(color, dict) else tuple(color)

        geometry = calculate_pos_func(element)
        if "anchor" in element:
            geometry = _apply_line_anchor(geometry, element.pop("anchor"))
        start = (int(geometry[0]), int(geometry[1]))
        end = (int(geometry[2]), int(geometry[3]))

        layer = Image.new("RGBA", card.size, (0, 0, 0, 0))
        fill = element.get("fill")
        if isinstance(fill, dict):
            _draw_gradient_line(layer, start, end, thickness, fill)
        else:
            layer_draw = ImageDraw.Draw(layer, "RGBA")
            layer_draw.line(
                (start[0], start[1], end[0], end[1]),
                fill=fill,
                width=thickness,
            )

        bbox = _line_bbox(start, end, thickness)

        if has_element_effects(element):
            region, paste_pos, final_bbox = apply_effects(layer, element, bbox)
            if region.width and region.height:
                card.alpha_composite(region, dest=paste_pos)
        else:
            card = Image.alpha_composite(card, layer)
            final_bbox = bbox

        if "id" in element:
            store_pos_func(element["id"], final_bbox)
        return card

    def _draw_shape_polygon(
        self,
        card: Image.Image,
        element: dict[str, Any],
        calculate_pos_func,
        store_pos_func,
    ) -> Image.Image:
        assert element.pop("type") == "polygon", "Element type must be 'polygon'"
        points = [tuple(point) for point in element.get("points", [])]
        if not points:
            return card

        min_horizontal = min(point[0] for point in points)
        max_horizontal = max(point[0] for point in points)
        min_vertical = min(point[1] for point in points)
        max_vertical = max(point[1] for point in points)
        bbox_size = (max_horizontal - min_horizontal, max_vertical - min_vertical)

        def draw(layer_draw, pos, element):
            offset_horizontal = pos[0] - min_horizontal
            offset_vertical = pos[1] - min_vertical
            final_points = [
                (point[0] + offset_horizontal, point[1] + offset_vertical)
                for point in points
            ]

            layer_draw.polygon(
                final_points,
                fill=element.get("fill", None),
                outline=element.get("outline_color", None),
                width=element.get("outline_width", DEFAULT_OUTLINE_WIDTH),
            )

        return self._draw_shape_generic(
            card, element, draw, lambda _: bbox_size, calculate_pos_func, store_pos_func
        )

    def _draw_shape_regular_polygon(
        self,
        card: Image.Image,
        element: dict[str, Any],
        calculate_pos_func,
        store_pos_func,
    ) -> Image.Image:
        assert element.pop("type") == "regular-polygon", (
            "Element type must be 'regular-polygon'"
        )
        radius = element["radius"]

        def draw(layer_draw, pos, element):
            center_pos = (pos[0] + radius, pos[1] + radius)
            layer_draw.regular_polygon(
                (center_pos[0], center_pos[1], radius),
                n_sides=element["sides"],
                fill=element.get("fill", None),
                outline=element.get("outline_color", None),
                width=element.get("outline_width", DEFAULT_OUTLINE_WIDTH),
            )

        return self._draw_shape_generic(
            card,
            element,
            draw,
            lambda _: (radius * 2, radius * 2),
            calculate_pos_func,
            store_pos_func,
        )

    def _draw_shape_rectangle(
        self,
        card: Image.Image,
        element: dict[str, Any],
        calculate_pos_func,
        store_pos_func,
    ) -> Image.Image:
        assert element.pop("type") == "rectangle", "Element type must be 'rectangle'"
        size = element["size"]
        if "corners" in element:
            element["corners"] = tuple(element["corners"])

        def draw(layer_draw, pos, element):
            bbox = (pos[0], pos[1], pos[0] + size[0], pos[1] + size[1])
            layer_draw.rounded_rectangle(
                bbox,
                radius=element.get("corner_radius", 0),
                fill=element.get("fill", None),
                outline=element.get("outline_color", None),
                width=element.get("outline_width", DEFAULT_OUTLINE_WIDTH),
                corners=element.get("corners", None),
            )

        return self._draw_shape_generic(
            card, element, draw, lambda _: size, calculate_pos_func, store_pos_func
        )


def _apply_line_anchor(
    geometry: tuple[int, int, int, int], anchor: str
) -> tuple[int, int, int, int]:
    """
    Shifts the line so the chosen anchor point of its bounding box lands on
    the first corner `(position[0], position[1])`. The second corner keeps its
    offset from the first.
    """
    min_horizontal, max_horizontal = sorted((geometry[0], geometry[2]))
    min_vertical, max_vertical = sorted((geometry[1], geometry[3]))
    anchor_point = apply_anchor(
        (min_horizontal, min_vertical, max_horizontal, max_vertical), anchor
    )
    delta = (geometry[0] - anchor_point[0], geometry[1] - anchor_point[1])
    return (
        geometry[0] + delta[0],
        geometry[1] + delta[1],
        geometry[2] + delta[0],
        geometry[3] + delta[1],
    )


def _draw_gradient_line(
    layer: Image.Image,
    start: tuple[int, int],
    end: tuple[int, int],
    thickness: int,
    paint: dict[str, Any],
):
    """Draws the line filled with a gradient paint through a line mask."""
    mask = Image.new("L", layer.size, 0)
    mask_draw = ImageDraw.Draw(mask)
    mask_draw.line(
        (start[0], start[1], end[0], end[1]),
        fill=255,
        width=thickness,
    )
    bbox = mask.getbbox()
    if bbox is None:
        return
    gradient_image = build_gradient(
        (bbox[2] - bbox[0], bbox[3] - bbox[1]),
        tuple(paint["from"]),
        tuple(paint["to"]),
        paint["gradient"],
        paint.get("angle", 0),
    )
    gradient_image.putalpha(
        ImageChops.multiply(gradient_image.getchannel("A"), mask.crop(bbox))
    )
    layer.alpha_composite(gradient_image, dest=(bbox[0], bbox[1]))


def _line_bbox(
    start: tuple[int, int], end: tuple[int, int], thickness: int
) -> tuple[int, int, int, int]:
    """Returns the bounding box of a line segment, padded by half its thickness."""
    min_x, max_x = sorted((start[0], end[0]))
    min_y, max_y = sorted((start[1], end[1]))
    half = thickness / 2
    return (
        int(min_x - half),
        int(min_y - half),
        int(max_x + half),
        int(max_y + half),
    )
