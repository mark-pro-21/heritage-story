"""Local compositing prototype: place an extracted character onto an existing landscape.

No API calls. Inputs are existing files only:
- a character cut-out (RGBA, alpha = person) extracted from a shot 8 image;
- a landscape photograph (RGB) with its licence recorded in outputs/prototype/sources/LANDSCAPE_SOURCE.md.

Steps:
1. Upscale the landscape to the 16:9 target (1280x720). The source is 712x469, so this is an upscale.
2. Scale the character to a fraction of the frame height and place it near the bottom centre.
3. Match colour: shift the character's per-channel mean and spread towards the landscape at the placement
   point (a simple Reinhard-style transfer). This is a rough match, not a full grade.
4. Add a soft ground shadow under the character's feet.
5. Composite with the alpha mask, keeping a 1 px feathered edge.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageFilter

from pipeline.land_mask import PlacementRejected, check_distant_placement

TARGET_SIZE = (1280, 720)


@dataclass(frozen=True)
class Placement:
    height_fraction: float  # character height as a fraction of the frame height
    center_x_fraction: float  # horizontal centre of the character, 0..1
    bottom_fraction: float  # the character's feet sit at this fraction of the frame height, 0..1


DEFAULT_PLACEMENT = Placement(height_fraction=0.92, center_x_fraction=0.5, bottom_fraction=0.97)


def crop_to_aspect(image: Image.Image, aspect: float) -> Image.Image:
    """Centre-crop to the given width/height ratio. Never adds pixels."""
    w, h = image.size
    if w / h > aspect:  # too wide: trim the sides
        new_w = int(round(h * aspect))
        left = (w - new_w) // 2
        return image.crop((left, 0, left + new_w, h))
    new_h = int(round(w / aspect))  # too tall: trim top and bottom
    top = (h - new_h) // 2
    return image.crop((0, top, w, top + new_h))


def upscale_landscape(landscape: Image.Image, size: tuple[int, int] = TARGET_SIZE) -> Image.Image:
    """Crop to the target aspect ratio first, then resize. Large sources are scaled down, small ones up."""
    rgb = landscape.convert("RGB")
    cropped = crop_to_aspect(rgb, size[0] / size[1])
    return cropped.resize(size, Image.LANCZOS)


def scale_character(character: Image.Image, frame_size: tuple[int, int], placement: Placement) -> Image.Image:
    """Scale the RGBA cut-out to the requested height, keeping its aspect ratio."""
    _, frame_h = frame_size
    target_h = max(1, int(frame_h * placement.height_fraction))
    ratio = target_h / character.height
    target_w = max(1, int(character.width * ratio))
    return character.resize((target_w, target_h), Image.LANCZOS)


def placement_box(char_size: tuple[int, int], frame_size: tuple[int, int], placement: Placement) -> tuple[int, int]:
    """Top-left corner that puts the character's feet at bottom_fraction and centres it horizontally."""
    frame_w, frame_h = frame_size
    char_w, char_h = char_size
    left = int(frame_w * placement.center_x_fraction - char_w / 2)
    bottom = int(frame_h * placement.bottom_fraction)
    top = bottom - char_h
    return left, top


def match_colour(character_rgb: np.ndarray, alpha: np.ndarray, background_patch: np.ndarray) -> np.ndarray:
    """Shift the character's per-channel mean and standard deviation towards the background patch.

    Only pixels with alpha > 0.5 are used for the character's statistics. The shift is blended
    to 60% strength so the character keeps its own contrast.
    """
    mask = alpha > 0.5
    if not mask.any() or background_patch.size == 0:
        return character_rgb
    out = character_rgb.astype(np.float32).copy()
    bg = background_patch.reshape(-1, 3).astype(np.float32)
    bg_mean, bg_std = bg.mean(axis=0), bg.std(axis=0) + 1e-6
    for c in range(3):
        channel = out[..., c][mask]
        ch_mean, ch_std = channel.mean(), channel.std() + 1e-6
        matched = (out[..., c] - ch_mean) * (bg_std[c] / ch_std) + bg_mean[c]
        out[..., c] = out[..., c] * 0.4 + matched * 0.6
    return np.clip(out, 0, 255).astype(np.uint8)


def ground_shadow(frame_size: tuple[int, int], feet_x: int, feet_y: int, width: int) -> Image.Image:
    """Soft dark ellipse under the feet, as an alpha layer."""
    frame_w, frame_h = frame_size
    layer = Image.new("L", (frame_w, frame_h), 0)
    from PIL import ImageDraw

    draw = ImageDraw.Draw(layer)
    rx = int(width * 0.45)
    ry = max(6, int(width * 0.08))
    draw.ellipse([feet_x - rx, feet_y - ry, feet_x + rx, feet_y + ry], fill=200)
    return layer.filter(ImageFilter.GaussianBlur(radius=max(3, ry // 2)))


def clean_alpha(alpha: Image.Image, erode_px: int = 1) -> Image.Image:
    """Erode the mask slightly to remove background fringe, then keep only solid-enough pixels."""
    from PIL import ImageFilter as _F

    eroded = alpha.filter(_F.MinFilter(erode_px))
    return eroded.point(lambda v: 255 if v >= 128 else 0)


def fade_bottom(alpha: Image.Image, fade_px: int = 60) -> Image.Image:
    """Fade the alpha to zero over the bottom rows, so a waist-up cut-out has no hard bottom edge."""
    import numpy as _np

    arr = _np.asarray(alpha).astype(_np.float32)
    h = arr.shape[0]
    ramp = _np.ones(h, dtype=_np.float32)
    start = max(0, h - fade_px)
    ramp[start:] = _np.linspace(1.0, 0.0, h - start)
    return Image.fromarray((arr * ramp[:, None]).astype(_np.uint8), mode="L")


# Physical model for depth placement (eye-level camera, standing adult):
# - the visible cut-out runs from the top of the head to the waist. That is about 0.445 of a full figure.
# - the top of the head sits about 0.2 m above a 1.6 m eye line, i.e. 0.11 of a 1.8 m figure above the horizon.
# So the head top lies HEAD_ABOVE_HORIZON * visible height above the horizon, whatever the distance.
VISIBLE_FRACTION_OF_FIGURE = 0.445
HEAD_ABOVE_HORIZON = 0.11 / VISIBLE_FRACTION_OF_FIGURE  # about 0.247 of visible height
FEET_BELOW_HORIZON = 0.89  # feet sit this fraction of a full figure height below the horizon


def _paste(
    frame: Image.Image,
    char_rgba: Image.Image,
    left: int,
    top: int,
    frame_size: tuple[int, int],
    feet_y: int | None = None,
    shadow_width: int | None = None,
    colour_match: bool = True,
    draw_shadow: bool = True,
) -> Image.Image:
    """Colour-match, optionally shadow, and paste a character at an explicit position."""
    x0, x1 = max(0, left), min(frame_size[0], left + char_rgba.width)
    y0, y1 = max(0, top), min(frame_size[1], top + char_rgba.height)
    alpha = np.asarray(char_rgba.split()[3]).astype(np.float32) / 255.0
    rgb = np.asarray(char_rgba.convert("RGB"))
    if colour_match:
        bg_patch = np.asarray(frame.convert("RGB"))[y0:y1, x0:x1]
        rgb = match_colour(rgb, alpha, bg_patch)

    if feet_y is None:
        feet_y = top + char_rgba.height - 4
    if shadow_width is None:
        shadow_width = char_rgba.width
    if draw_shadow and 0 <= feet_y < frame_size[1]:
        shadow = ground_shadow(frame_size, left + char_rgba.width // 2, feet_y, shadow_width)
        shadow_layer = Image.new("RGBA", frame_size, (0, 0, 0, 0))
        shadow_layer.putalpha(shadow)
        frame = Image.alpha_composite(frame.convert("RGBA"), shadow_layer)

    char_layer = Image.fromarray(rgb).convert("RGBA")
    char_layer.putalpha(char_rgba.split()[3].filter(ImageFilter.GaussianBlur(radius=0.8)))
    layer = Image.new("RGBA", frame_size, (0, 0, 0, 0))
    layer.paste(char_layer, (left, top), char_layer)
    return Image.alpha_composite(frame.convert("RGBA"), layer).convert("RGB")


def composite(
    character_rgba: Image.Image,
    landscape_rgb: Image.Image,
    placement: Placement = DEFAULT_PLACEMENT,
    frame_size: tuple[int, int] = TARGET_SIZE,
) -> Image.Image:
    """Original placement (used by the validation round). Kept unchanged for comparison."""
    frame = upscale_landscape(landscape_rgb, frame_size).convert("RGBA")
    char = scale_character(character_rgba.convert("RGBA"), frame_size, placement)
    char.putalpha(fade_bottom(clean_alpha(char.split()[3])))
    left, top = placement_box(char.size, frame_size, placement)
    return _paste(frame, char, left, top, frame_size)


def cropped_to_figure(character_rgba: Image.Image) -> Image.Image:
    """Trim empty margins so the cut-out's bounding box is the visible figure."""
    box = clean_alpha(character_rgba.convert("RGBA").split()[3]).getbbox()
    return character_rgba.convert("RGBA").crop(box) if box else character_rgba.convert("RGBA")


# Documented foreground objects or terrain features that hide a waist-up figure's missing lower body.
# Each entry: landscape name -> list of (description, (x0, y0, x1, y1) box in the 1280x720 frame).
# Empty: no occluder has been documented for any landscape yet, so no visible gap is allowed.
LOWER_BODY_OCCLUDERS: dict[str, list[tuple[str, tuple[int, int, int, int]]]] = {}


def horizon_geometry(visible_height_fraction: float, horizon_fraction: float,
                     frame_size: tuple[int, int] = TARGET_SIZE) -> dict:
    """Where the head, the waist (bottom of the cut-out) and the inferred feet fall, in frame pixels."""
    fh = frame_size[1]
    visible_h = int(round(fh * visible_height_fraction))
    horizon_px = horizon_fraction * fh
    top = int(round(horizon_px - HEAD_ABOVE_HORIZON * visible_h))
    full_figure_h = visible_h / VISIBLE_FRACTION_OF_FIGURE
    return {
        "visible_h": visible_h,
        "top": top,
        "waist_y": top + visible_h,
        "feet_y": int(round(horizon_px + FEET_BELOW_HORIZON * full_figure_h)),
    }


def missing_lower_body_visible(geometry: dict, left: int, width: int, frame_size: tuple[int, int],
                               occluders: list[tuple[str, tuple[int, int, int, int]]] | None = None) -> bool:
    """True if the gap between the waist and the frame bottom (or feet) is on screen and not fully occluded."""
    fh = frame_size[1]
    gap_top, gap_bottom = geometry["waist_y"], min(geometry["feet_y"], fh)
    if gap_top >= fh or gap_bottom <= gap_top:
        return False  # the waist is at or below the frame edge: nothing missing is visible
    gap = (left, gap_top, left + width, gap_bottom)
    for _desc, (x0, y0, x1, y1) in occluders or []:
        if x0 <= gap[0] and y0 <= gap[1] and x1 >= gap[2] and y1 >= gap[3]:
            return False  # a documented occluder covers the whole gap
    return True


def composite_at_horizon(
    character_rgba: Image.Image,
    landscape_rgb: Image.Image,
    visible_height_fraction: float,
    horizon_fraction: float,
    frame_size: tuple[int, int] = TARGET_SIZE,
    landscape_name: str | None = None,
    require_land: bool = True,
    lighting: str | None = None,
    colour_match: bool = True,
) -> Image.Image:
    """Place the figure by the physical model: size sets distance, the horizon sets the depth plane.

    visible_height_fraction: figure's visible height (head to waist) as a fraction of the frame height.
    horizon_fraction: the landscape's horizon line as a fraction of the frame height (a visual estimate).
    """
    fw, fh = frame_size
    frame = upscale_landscape(landscape_rgb, frame_size).convert("RGBA")
    figure = cropped_to_figure(character_rgba)
    visible_h = int(round(fh * visible_height_fraction))
    scale = visible_h / figure.height
    figure = figure.resize((max(1, int(figure.width * scale)), visible_h), Image.LANCZOS)
    figure = figure.copy()
    figure.putalpha(fade_bottom(clean_alpha(figure.split()[3]), fade_px=max(8, visible_h // 12)))

    geometry = horizon_geometry(visible_height_fraction, horizon_fraction, frame_size)
    top, feet_y = geometry["top"], geometry["feet_y"]
    left = int(round(fw * 0.5 - figure.width / 2))
    # The cut-out is waist-up. Validate what is actually visible, not where the invisible feet would be.
    if missing_lower_body_visible(geometry, left, figure.width, frame_size,
                                  LOWER_BODY_OCCLUDERS.get(landscape_name or "", [])):
        raise PlacementRejected(
            f"missing lower body would be visible between y={geometry['waist_y']} and "
            f"y={min(feet_y, fh)}; no documented occluder covers it"
        )
    if require_land and feet_y < fh:
        if landscape_name == "lake_hashenge":
            from pipeline import shoreline as _shore

            ok, reason = _shore.placement_allowed(_shore.build_mask(frame_size), int(round(fw * 0.5)), feet_y)
            if not ok:
                raise PlacementRejected(f"lake_hashenge: {reason}")
        else:
            check_distant_placement(frame, int(round(fw * 0.5)), feet_y)
    shadow_width = int(round(figure.width * 1.1))
    if lighting:
        figure = _apply_lighting(figure, frame, lighting)
        colour_match = False  # the lighting adjustments replace the mean/spread match
    # No ground shadow: a waist-up cut-out has no visible ground contact, so none is drawn or implied.
    return _paste(frame, figure, left, top, frame_size, feet_y=feet_y, shadow_width=shadow_width,
                  colour_match=colour_match, draw_shadow=False)


def _apply_lighting(figure: Image.Image, frame: Image.Image, mode: str) -> Image.Image:
    """Adjust the figure's pixels to the environment's estimated light. mode: directional, temperature, combined."""
    from pipeline.lighting import (
        contrast_adjust,
        directional_adjust,
        estimate_environment_light,
        figure_contrast,
        temperature_adjust,
    )

    if mode not in {"directional", "temperature", "combined"}:
        raise ValueError(f"unknown lighting mode: {mode}")
    env = estimate_environment_light(np.asarray(frame.convert("RGB")))
    alpha_img = figure.split()[3]
    alpha = np.asarray(alpha_img).astype(np.float32) / 255.0
    rgb = np.asarray(figure.convert("RGB"))
    if mode in ("directional", "combined"):
        rgb = directional_adjust(rgb, alpha, env.direction)
    if mode in ("temperature", "combined"):
        rgb = temperature_adjust(rgb, alpha, env.temperature_ratio)
    if mode == "combined":
        rgb = contrast_adjust(rgb, alpha, env.contrast, figure_contrast(rgb, alpha))
    out = Image.fromarray(rgb).convert("RGBA")
    out.putalpha(alpha_img)
    return out


def before_after(original: Image.Image, result: Image.Image, label_left: str, label_right: str) -> Image.Image:
    """Side-by-side comparison, scaled to a common height, with simple labels."""
    from PIL import ImageDraw

    h = 360
    left = original.convert("RGB").resize((int(original.width * h / original.height), h), Image.LANCZOS)
    right = result.convert("RGB").resize((int(result.width * h / result.height), h), Image.LANCZOS)
    canvas = Image.new("RGB", (left.width + right.width + 20, h + 30), (20, 20, 20))
    canvas.paste(left, (0, 30))
    canvas.paste(right, (left.width + 20, 30))
    draw = ImageDraw.Draw(canvas)
    draw.text((8, 8), label_left, fill=(230, 230, 230))
    draw.text((left.width + 28, 8), label_right, fill=(230, 230, 230))
    return canvas
