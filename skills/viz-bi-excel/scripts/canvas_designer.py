"""
2x Retina (2560x1440) SaaS Canvas Wallpaper Generator for Power BI Desktop (.pbip).
Draws a Dribbble/SaaS-grade executive layout PNG per page:
  - Left navigation sidebar (192px wide) with brand emblem & active-page highlight pill
  - Crisp top header bar with company/dashboard title, subtitle & active section pill
  - Soft Gaussian drop-shadow rounded card slots pixel-aligned to every Power BI visual
  - Minimalist vector-style KPI icon badges (revenue, orders, trend, rating, alert)
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

SIDEBAR_W = 192
HEADER_H = 74
CANVAS_W = 1280
CANVAS_H = 720
SCALE = 2  # Render at 2560x1440 (2x Retina) for crisp text & shadows in Power BI


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def _hex_to_rgba(hex_color: str, alpha: int = 255) -> tuple[int, int, int, int]:
    r, g, b = _hex_to_rgb(hex_color)
    return (r, g, b, alpha)


def _blend(c1: str, c2: str, ratio: float) -> tuple[int, int, int, int]:
    r1, g1, b1 = _hex_to_rgb(c1)
    r2, g2, b2 = _hex_to_rgb(c2)
    return (
        int(r1 * (1 - ratio) + r2 * ratio),
        int(g1 * (1 - ratio) + g2 * ratio),
        int(b1 * (1 - ratio) + b2 * ratio),
        255,
    )


def _load_font(size_px: int, bold: bool = False) -> Any:
    from PIL import ImageFont

    candidates: list[str] = []
    if os.name == "nt":
        win_fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
        if bold:
            candidates.extend([
                str(win_fonts / "segoeuib.ttf"),
                str(win_fonts / "seguisb.ttf"),
                str(win_fonts / "arialbd.ttf"),
            ])
        else:
            candidates.extend([
                str(win_fonts / "segoeui.ttf"),
                str(win_fonts / "arial.ttf"),
            ])
    else:
        if bold:
            candidates.extend([
                "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            ])
        else:
            candidates.extend([
                "/System/Library/Fonts/Supplemental/Arial.ttf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            ])

    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size_px)
            except OSError:
                continue
    return ImageFont.load_default()


def _draw_kpi_icon(
    draw: Any,
    cx: int,
    cy: int,
    radius: int,
    icon_kind: str,
    accent_hex: str,
    card_bg_hex: str,
) -> None:
    """Draw a crisp geometric SaaS icon badge inside a soft-tinted rounded square."""
    tint = _blend(card_bg_hex, accent_hex, 0.14)
    accent_rgba = _hex_to_rgba(accent_hex, 255)
    box = [cx - radius, cy - radius, cx + radius, cy + radius]
    draw.rounded_rectangle(box, radius=int(radius * 0.48), fill=tint)

    s = int(radius * 0.5)
    lw = max(2, int(radius * 0.14))

    if icon_kind == "revenue":
        # Ascending 3-bar mini chart icon
        bw = max(3, int(s * 0.36))
        draw.rounded_rectangle([cx - s, cy + int(s * 0.1), cx - s + bw, cy + s], radius=2, fill=accent_rgba)
        draw.rounded_rectangle([cx - bw // 2, cy - int(s * 0.35), cx + bw // 2 + 1, cy + s], radius=2, fill=accent_rgba)
        draw.rounded_rectangle([cx + s - bw, cy - s, cx + s, cy + s], radius=2, fill=accent_rgba)
    elif icon_kind == "orders":
        # Minimalist package / grid 2x2 icon
        g = max(2, int(s * 0.18))
        draw.rounded_rectangle([cx - s, cy - s, cx - g, cy - g], radius=3, fill=accent_rgba)
        draw.rounded_rectangle([cx + g, cy - s, cx + s, cy - g], radius=3, fill=accent_rgba)
        draw.rounded_rectangle([cx - s, cy + g, cx - g, cy + s], radius=3, fill=accent_rgba)
        draw.rounded_rectangle([cx + g, cy + g, cx + s, cy + s], radius=3, fill=accent_rgba)
    elif icon_kind == "trend":
        # Upward sparkline arrow
        pts = [(cx - s, cy + int(s * 0.55)), (cx - int(s * 0.25), cy - int(s * 0.1)), (cx + int(s * 0.2), cy + int(s * 0.2)), (cx + s, cy - int(s * 0.65))]
        draw.line(pts, fill=accent_rgba, width=lw, joint="curve")
        draw.ellipse([cx + s - lw, cy - int(s * 0.65) - lw, cx + s + lw, cy - int(s * 0.65) + lw], fill=accent_rgba)
    elif icon_kind == "alert":
        # Concentric target / risk ring
        draw.ellipse([cx - s, cy - s, cx + s, cy + s], outline=accent_rgba, width=lw)
        inner = int(s * 0.42)
        draw.ellipse([cx - inner, cy - inner, cx + inner, cy + inner], fill=accent_rgba)
    else:
        # Verified checkmark inside circle
        draw.ellipse([cx - s, cy - s, cx + s, cy + s], outline=accent_rgba, width=lw)
        draw.line(
            [(cx - int(s * 0.45), cy + int(s * 0.05)), (cx - int(s * 0.1), cy + int(s * 0.4)), (cx + int(s * 0.5), cy - int(s * 0.35))],
            fill=accent_rgba,
            width=lw,
            joint="curve",
        )


def sidebar_nav_rects(page_names: list[str]) -> list[dict[str, Any]]:
    """Return exact 1280x720 coordinates of sidebar navigation buttons for Power BI actionButtons."""
    rects: list[dict[str, Any]] = []
    start_y = 112
    pill_h = 40
    gap = 10
    for idx, pname in enumerate(page_names):
        rects.append({
            "index": idx,
            "display_name": pname,
            "x": 14,
            "y": start_y + idx * (pill_h + gap),
            "width": SIDEBAR_W - 28,
            "height": pill_h,
        })
    return rects


def render_page_wallpaper(
    output_png: Path,
    palette: dict[str, Any],
    company_label: str,
    title: str,
    subtitle: str,
    page_names: list[str],
    active_page_idx: int,
    slots: list[dict[str, Any]],
) -> bool:
    """
    Render a 2560x1440 (2x Retina) SaaS canvas wallpaper PNG aligned to 1280x720 Power BI coordinates.
    Returns True if rendered with Pillow, False if Pillow is unavailable.
    """
    try:
        from PIL import Image, ImageDraw, ImageFilter
    except ImportError:
        return False

    W = CANVAS_W * SCALE
    H = CANVAS_H * SCALE
    S = SCALE

    is_dark = _hex_to_rgb(palette["canvas_bg"])[0] < 60
    img = Image.new("RGBA", (W, H), _hex_to_rgba(palette["canvas_bg"], 255))

    # --- 1. Soft drop-shadow layer for all card slots ---
    shadow_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow_layer)
    shadow_alpha = 52 if is_dark else 20
    shadow_color = (0, 0, 0, shadow_alpha)

    for slot in slots:
        sx = int(slot["x"] * S)
        sy = int(slot["y"] * S)
        sw = int(slot["width"] * S)
        sh = int(slot["height"] * S)
        rad = int(12 * S)
        sdraw.rounded_rectangle(
            [sx + 2 * S, sy + 4 * S, sx + sw + 2 * S, sy + sh + 5 * S],
            radius=rad,
            fill=shadow_color,
        )

    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(radius=9 * S))
    img = Image.alpha_composite(img, shadow_layer)

    draw = ImageDraw.Draw(img)

    # --- 2. Top Header Bar (right of sidebar) ---
    draw.rectangle(
        [SIDEBAR_W * S, 0, W, HEADER_H * S],
        fill=_hex_to_rgba(palette["card_bg"], 255),
    )
    draw.line(
        [(SIDEBAR_W * S, HEADER_H * S), (W, HEADER_H * S)],
        fill=_hex_to_rgba(palette["card_border"], 255),
        width=max(1, S),
    )

    f_title = _load_font(19 * S, bold=True)
    f_sub = _load_font(11 * S, bold=False)
    f_brand = _load_font(14 * S, bold=True)
    f_brand_sub = _load_font(9 * S, bold=False)
    f_nav_active = _load_font(10 * S, bold=True)
    f_nav = _load_font(10 * S, bold=False)
    f_badge = _load_font(10 * S, bold=True)

    # Title & Subtitle
    title_trunc = title if len(title) <= 56 else title[:53] + "..."
    sub_trunc = subtitle if len(subtitle) <= 84 else subtitle[:81] + "..."
    draw.text(((SIDEBAR_W + 22) * S, 13 * S), title_trunc, font=f_title, fill=_hex_to_rgba(palette["title_text"], 255))
    draw.text(((SIDEBAR_W + 22) * S, 42 * S), sub_trunc, font=f_sub, fill=_hex_to_rgba(palette["muted_text"], 255))

    # Top-right Active Page Pill Badge
    active_label = page_names[active_page_idx] if active_page_idx < len(page_names) else "Overview"
    pill_w = min(210, max(125, len(active_label) * 8 + 36))
    pill_x2 = (CANVAS_W - 24) * S
    pill_x1 = pill_x2 - pill_w * S
    pill_y1 = 21 * S
    pill_y2 = 53 * S
    pill_fill = _blend(palette["card_bg"], palette["accent"], 0.13)
    draw.rounded_rectangle([pill_x1, pill_y1, pill_x2, pill_y2], radius=16 * S, fill=pill_fill)
    # Small indicator dot inside badge
    dot_r = 4 * S
    dot_cx = pill_x1 + 14 * S
    dot_cy = (pill_y1 + pill_y2) // 2
    draw.ellipse([dot_cx - dot_r, dot_cy - dot_r, dot_cx + dot_r, dot_cy + dot_r], fill=_hex_to_rgba(palette["accent"], 255))
    draw.text((pill_x1 + 24 * S, pill_y1 + 8 * S), active_label[:22], font=f_badge, fill=_hex_to_rgba(palette["accent"], 255))

    # --- 3. Left SaaS Navigation Sidebar ---
    draw.rectangle([0, 0, SIDEBAR_W * S, H], fill=_hex_to_rgba(palette["header_bg"], 255))
    # Subtle vertical accent glow line on right edge of sidebar
    draw.line([(SIDEBAR_W * S - 1, 0), (SIDEBAR_W * S - 1, H)], fill=_hex_to_rgba(palette["accent"], 75), width=S)

    # Sidebar Brand Lockup
    draw.rounded_rectangle([18 * S, 20 * S, 46 * S, 48 * S], radius=8 * S, fill=_hex_to_rgba(palette["accent"], 255))
    # Mini rising bars inside logo mark
    draw.rounded_rectangle([24 * S, 36 * S, 28 * S, 43 * S], radius=1 * S, fill=(255, 255, 255, 240))
    draw.rounded_rectangle([30 * S, 31 * S, 34 * S, 43 * S], radius=1 * S, fill=(255, 255, 255, 240))
    draw.rounded_rectangle([36 * S, 26 * S, 40 * S, 43 * S], radius=1 * S, fill=(255, 255, 255, 240))

    short_brand = (company_label or "Analytics")[:13]
    draw.text((54 * S, 20 * S), short_brand, font=f_brand, fill=_hex_to_rgba(palette["header_text"], 255))
    draw.text((54 * S, 39 * S), "BI SUITE", font=f_brand_sub, fill=_hex_to_rgba(palette["header_sub"], 210))

    # Sidebar divider
    div_col = _blend(palette["header_bg"], "#FFFFFF", 0.14)
    draw.line([(16 * S, 74 * S), ((SIDEBAR_W - 16) * S, 74 * S)], fill=div_col, width=max(1, S))
    draw.text((18 * S, 88 * S), "DASHBOARD PAGES", font=f_brand_sub, fill=_hex_to_rgba(palette["header_sub"], 170))

    # Navigation Pills
    nav_rects = sidebar_nav_rects(page_names)
    for nr in nav_rects:
        nx1 = nr["x"] * S
        ny1 = nr["y"] * S
        nx2 = (nr["x"] + nr["width"]) * S
        ny2 = (nr["y"] + nr["height"]) * S
        is_active = nr["index"] == active_page_idx

        if is_active:
            active_bg = _blend(palette["header_bg"], palette["accent"], 0.25)
            draw.rounded_rectangle([nx1, ny1, nx2, ny2], radius=9 * S, fill=active_bg)
            # Crisp 4px glowing left indicator bar
            draw.rounded_rectangle(
                [nx1, ny1 + 6 * S, nx1 + 4 * S, ny2 - 6 * S],
                radius=2 * S,
                fill=_hex_to_rgba(palette["accent"], 255),
            )
            raw_lbl = nr["display_name"]
            label_txt = raw_lbl if len(raw_lbl) <= 21 else raw_lbl[:20].rstrip() + "…"
            draw.text((nx1 + 14 * S, ny1 + 12 * S), label_txt, font=f_nav_active, fill=_hex_to_rgba(palette["header_text"], 255))
        else:
            inactive_bg = _blend(palette["header_bg"], "#FFFFFF", 0.04)
            draw.rounded_rectangle([nx1, ny1, nx2, ny2], radius=9 * S, fill=inactive_bg)
            raw_lbl = nr["display_name"]
            label_txt = raw_lbl if len(raw_lbl) <= 21 else raw_lbl[:20].rstrip() + "…"
            draw.text((nx1 + 14 * S, ny1 + 12 * S), label_txt, font=f_nav, fill=_hex_to_rgba(palette["header_sub"], 200))

    # Sidebar Bottom Footer Badge
    draw.line([(16 * S, 666 * S), ((SIDEBAR_W - 16) * S, 666 * S)], fill=div_col, width=max(1, S))
    draw.ellipse([18 * S, 684 * S, 26 * S, 692 * S], fill=_hex_to_rgba(palette["accent"], 255))
    draw.text((32 * S, 682 * S), "Verified Data Model", font=f_brand_sub, fill=_hex_to_rgba(palette["header_sub"], 190))

    # --- 4. Card Slots with Rounded Corners, Borders & KPI Icon Badges ---
    card_bg_rgba = _hex_to_rgba(palette["card_bg"], 255)
    card_border_rgba = _hex_to_rgba(palette["card_border"], 255)
    data_colors = palette["data_colors"]
    icon_cycle = ["revenue", "orders", "trend", "check", "alert"]

    kpi_counter = 0
    for slot in slots:
        sx = int(slot["x"] * S)
        sy = int(slot["y"] * S)
        sw = int(slot["width"] * S)
        sh = int(slot["height"] * S)
        rad = int(12 * S)

        draw.rounded_rectangle(
            [sx, sy, sx + sw, sy + sh],
            radius=rad,
            fill=card_bg_rgba,
            outline=card_border_rgba,
            width=max(1, S),
        )

        if slot.get("kind") == "card":
            accent_hex = slot.get("accent") or data_colors[kpi_counter % len(data_colors)]
            # Crisp 3px colored top accent bar inset inside rounded card
            draw.rounded_rectangle(
                [sx + 16 * S, sy + 1 * S, sx + sw - 16 * S, sy + 4 * S],
                radius=2 * S,
                fill=_hex_to_rgba(accent_hex, 255),
            )
            icon_kind = slot.get("icon") or icon_cycle[kpi_counter % len(icon_cycle)]
            _draw_kpi_icon(
                draw,
                cx=sx + sw - 30 * S,
                cy=sy + 30 * S,
                radius=16 * S,
                icon_kind=icon_kind,
                accent_hex=accent_hex,
                card_bg_hex=palette["card_bg"],
            )
            kpi_counter += 1

    output_png.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(output_png, format="PNG", optimize=True)
    return True
