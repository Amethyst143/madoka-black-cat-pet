"""Process the 5 chibi cel-shaded 2x2 sheets into clean, halo-free transparent RGBA sprite sheets."""

from __future__ import annotations

from collections import deque
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"
ART_DIR = Path(r"C:\Users\kehan\.gemini\antigravity\brain\e35f0f9f-28c1-43fe-9ea6-0cdac7a4872d")

SOURCES = {
    "base_ribbon": ART_DIR / "preview_chibi_cel_1798152594192.jpg",
    "base_plain": ART_DIR / "cel_base_plain_1798152911029.jpg",
    "extra_ribbon": ART_DIR / "cel_extra_ribbon_1798152967791.jpg",
    "extra_plain": ART_DIR / "cel_extra_plain_1798153041419.jpg",
    "blink_chase": ART_DIR / "cel_blink_chase_1798153044611.jpg",
}

FRAME_SIZE = 160


def split_quadrants(
    img: Image.Image,
    right_split_ratio: float = 0.5,
) -> tuple[Image.Image, Image.Image, Image.Image, Image.Image]:
    w, h = img.size
    mx = w // 2
    my_left = h // 2
    my_right = int(round(h * right_split_ratio))
    return (
        img.crop((0, 0, mx, my_left)),
        img.crop((mx, 0, w, my_right)),
        img.crop((0, my_left, mx, h)),
        img.crop((mx, my_right, w, h)),
    )


def remove_white_bg(im: Image.Image) -> Image.Image:
    """Flood-fill white background + large enclosed leg/tail gaps while preserving eye highlights and defringing edges."""
    rgba = im.convert("RGBA")
    w, h = rgba.size
    px = rgba.load()

    def is_bg_white(r: int, g: int, b: int, thresh: int = 234) -> bool:
        return r >= thresh and g >= thresh and b >= thresh and (max(r, g, b) - min(r, g, b)) <= 24

    bg = bytearray(w * h)
    q: deque[tuple[int, int]] = deque()

    # 1. Seed flood-fill from all 4 edges
    for x in range(w):
        for y in (0, h - 1):
            r, g, b, _ = px[x, y]
            if is_bg_white(r, g, b, 228):
                idx = y * w + x
                if not bg[idx]:
                    bg[idx] = 1
                    q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            r, g, b, _ = px[x, y]
            if is_bg_white(r, g, b, 228):
                idx = y * w + x
                if not bg[idx]:
                    bg[idx] = 1
                    q.append((x, y))

    while q:
        cx, cy = q.popleft()
        for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
            if 0 <= nx < w and 0 <= ny < h:
                nidx = ny * w + nx
                if not bg[nidx]:
                    r, g, b, _ = px[nx, ny]
                    if is_bg_white(r, g, b, 232):
                        bg[nidx] = 1
                        q.append((nx, ny))

    # 2. Remove enclosed pure-white gaps (between legs / tail) with area >= 140 px
    #    Eye sparkles are much smaller (< 90 px) and bordered by golden yellow.
    visited = bytearray(w * h)
    for y in range(1, h - 1):
        for x in range(1, w - 1):
            idx = y * w + x
            if bg[idx] or visited[idx]:
                continue
            r, g, b, _ = px[x, y]
            if not is_bg_white(r, g, b, 240):
                continue
            comp: list[tuple[int, int]] = []
            cq: deque[tuple[int, int]] = deque([(x, y)])
            visited[idx] = 1
            touches_yellow = False
            while cq:
                cx, cy = cq.popleft()
                comp.append((cx, cy))
                for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
                    if 0 <= nx < w and 0 <= ny < h:
                        nidx = ny * w + nx
                        if bg[nidx] or visited[nidx]:
                            continue
                        nr, ng, nb, _ = px[nx, ny]
                        if is_bg_white(nr, ng, nb, 238):
                            visited[nidx] = 1
                            cq.append((nx, ny))
                        elif nr > 180 and ng > 140 and nb < 110:
                            touches_yellow = True
            if len(comp) >= 140 and not touches_yellow:
                for cx, cy in comp:
                    bg[cy * w + cx] = 1

    # 3. Apply transparency + 1-2px anti-halo edge defringe so black outlines stay crisp on dark wallpapers
    for y in range(h):
        for x in range(w):
            if bg[y * w + x]:
                px[x, y] = (0, 0, 0, 0)

    # Soften white-blended anti-aliased pixels directly bordering background
    edge_updates: list[tuple[int, int, tuple[int, int, int, int]]] = []
    for y in range(1, h - 1):
        for x in range(1, w - 1):
            if bg[y * w + x]:
                continue
            # Check if adjacent to background
            adj_bg = (
                bg[y * w + (x - 1)]
                or bg[y * w + (x + 1)]
                or bg[(y - 1) * w + x]
                or bg[(y + 1) * w + x]
            )
            if not adj_bg:
                continue
            r, g, b, a = px[x, y]
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            sat = max(r, g, b) - min(r, g, b)
            if lum > 155 and sat < 35:
                # De-matte from white background assuming dark outline underneath (~28, 25, 36)
                new_a = max(0, min(255, int(round((255.0 - lum) / (255.0 - 32.0) * 255.0))))
                if new_a < 28:
                    edge_updates.append((x, y, (0, 0, 0, 0)))
                else:
                    edge_updates.append((x, y, (28, 25, 36, new_a)))
    for x, y, val in edge_updates:
        px[x, y] = val

    return rgba


def fit_pose(
    rgba: Image.Image,
    max_w: int,
    max_h: int,
    bottom_pad: int = 2,
    center_y: bool = False,
) -> Image.Image:
    """Trim transparent margin and fit cleanly onto a 160x160 RGBA canvas."""
    bbox = rgba.getbbox()
    if bbox is None:
        return Image.new("RGBA", (FRAME_SIZE, FRAME_SIZE), (0, 0, 0, 0))
    trimmed = rgba.crop(bbox)
    tw, th = trimmed.size
    ratio = min(max_w / tw, max_h / th)
    nw = max(1, int(round(tw * ratio)))
    nh = max(1, int(round(th * ratio)))
    resized = trimmed.resize((nw, nh), Image.Resampling.LANCZOS)

    canvas = Image.new("RGBA", (FRAME_SIZE, FRAME_SIZE), (0, 0, 0, 0))
    ox = (FRAME_SIZE - nw) // 2
    if center_y:
        oy = (FRAME_SIZE - nh) // 2
    else:
        oy = FRAME_SIZE - bottom_pad - nh
    canvas.alpha_composite(resized, (ox, oy))
    return canvas


def deform_frame(
    frame: Image.Image,
    scale_x: float = 1.0,
    scale_y: float = 1.0,
    dx: int = 0,
    dy: int = 0,
    angle: float = 0.0,
    anchor: str = "bottom",
) -> Image.Image:
    """Create lively animation micro-frames (breathing, bouncing, swaying) cleanly."""
    bbox = frame.getbbox()
    if bbox is None:
        return frame.copy()
    sub = frame.crop(bbox)
    sw, sh = sub.size
    nw = max(1, int(round(sw * scale_x)))
    nh = max(1, int(round(sh * scale_y)))
    work = sub.resize((nw, nh), Image.Resampling.LANCZOS)
    if abs(angle) > 0.01:
        work = work.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)

    ww, wh = work.size
    canvas = Image.new("RGBA", (FRAME_SIZE, FRAME_SIZE), (0, 0, 0, 0))
    cx = (bbox[0] + bbox[2]) // 2
    ox = cx - ww // 2 + dx
    if anchor == "bottom":
        oy = bbox[3] - wh + dy
    elif anchor == "top":
        oy = bbox[1] + dy
    else:
        cy = (bbox[1] + bbox[3]) // 2
        oy = cy - wh // 2 + dy
    canvas.alpha_composite(work, (ox, oy))
    return canvas


def save_sheet(frames: list[Image.Image], path: Path) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    sheet = Image.new("RGBA", (FRAME_SIZE * len(frames), FRAME_SIZE), (0, 0, 0, 0))
    for idx, f in enumerate(frames):
        sheet.alpha_composite(f, (idx * FRAME_SIZE, 0))
    # Quantize smoothly to 256-color RGBA palette for super small, crisp PNG files
    quant = sheet.quantize(colors=256, method=Image.Quantize.FASTOCTREE)
    quant.save(path, format="PNG", optimize=True)
    return path.stat().st_size


def build_icon(sit_ribbon_rgba: Image.Image) -> None:
    """Create crisp 256x256 icon.png and multi-size Windows icon.ico from the cel-shaded cat's head."""
    bbox = sit_ribbon_rgba.getbbox()
    assert bbox is not None
    trimmed = sit_ribbon_rgba.crop(bbox)
    tw, th = trimmed.size
    # Tight square portrait focused on head + golden eyes + pink bow
    side = int(min(tw, th * 0.72))
    cx = tw // 2
    crop_box = (
        max(0, cx - side // 2),
        0,
        min(tw, cx + side // 2),
        min(th, side),
    )
    head = trimmed.crop(crop_box)
    hw, hh = head.size
    icon = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    ratio = min(244 / hw, 244 / hh)
    nw, nh = int(round(hw * ratio)), int(round(hh * ratio))
    resized = head.resize((nw, nh), Image.Resampling.LANCZOS)
    icon.alpha_composite(resized, ((256 - nw) // 2, (256 - nh) // 2))

    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    icon.save(ASSETS_DIR / "icon.png", optimize=True)
    icon.save(
        ASSETS_DIR / "icon.ico",
        format="ICO",
        sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )


def build_variant(
    variant: str,
    sit_raw: Image.Image,
    walk1_raw: Image.Image,
    sleep_raw: Image.Image,
    happy_raw: Image.Image,
    walk2_raw: Image.Image,
    drag_raw: Image.Image,
    eat_raw: Image.Image,
    groom_raw: Image.Image,
    blink_raw: Image.Image,
    chase_raw: Image.Image,
) -> int:
    sit = fit_pose(sit_raw, 134, 136, bottom_pad=2)
    blink = fit_pose(blink_raw, 134, 136, bottom_pad=2)
    walk1 = fit_pose(walk1_raw, 142, 128, bottom_pad=2)
    walk2 = fit_pose(walk2_raw, 142, 128, bottom_pad=2)
    sleep = fit_pose(sleep_raw, 144, 102, bottom_pad=2)
    happy = fit_pose(happy_raw, 138, 136, bottom_pad=2)
    drag = fit_pose(drag_raw, 124, 142, center_y=True)
    eat = fit_pose(eat_raw, 146, 114, bottom_pad=2)
    groom = fit_pose(groom_raw, 136, 136, bottom_pad=2)
    chase = fit_pose(chase_raw, 152, 134, bottom_pad=2)

    sheets: dict[str, list[Image.Image]] = {
        "idle": [
            sit,
            deform_frame(sit, scale_x=1.01, scale_y=0.985),
            deform_frame(sit, scale_x=1.015, scale_y=0.978),
            deform_frame(sit, scale_x=1.008, scale_y=0.99),
            sit,
            blink,
            sit,
            deform_frame(sit, scale_x=1.01, scale_y=0.988),
        ],
        "walk": [
            walk1,
            deform_frame(walk2, dy=-3, angle=1.5),
            deform_frame(walk1, dy=-1, angle=-1.0),
            deform_frame(walk2, dy=-2, angle=1.0),
        ],
        "chase": [
            deform_frame(chase, scale_x=1.03, scale_y=0.96, dy=-1, angle=1.5),
            deform_frame(chase, scale_x=0.98, scale_y=1.04, dy=-6, angle=3.5),
            deform_frame(chase, scale_x=1.02, scale_y=0.97, dy=-1, angle=0.5),
            deform_frame(chase, scale_x=0.99, scale_y=1.03, dy=-5, angle=2.5),
        ],
        "sleep": [
            sleep,
            deform_frame(sleep, scale_x=1.015, scale_y=1.02),
            deform_frame(sleep, scale_x=1.022, scale_y=1.032),
            deform_frame(sleep, scale_x=1.012, scale_y=1.015),
        ],
        "drag": [
            deform_frame(drag, angle=-5.0, anchor="top"),
            drag,
            deform_frame(drag, angle=5.0, anchor="top"),
            drag,
        ],
        "happy": [
            happy,
            deform_frame(happy, scale_x=0.985, scale_y=1.02, dy=-4, angle=-2.0),
            deform_frame(happy, scale_x=1.015, scale_y=0.985, dy=0),
            deform_frame(happy, scale_x=0.985, scale_y=1.02, dy=-4, angle=2.0),
        ],
        "eat": [
            eat,
            deform_frame(eat, scale_x=1.02, scale_y=0.96, dy=1, angle=-2.5),
            deform_frame(eat, scale_x=0.995, scale_y=1.01, dy=-1),
            deform_frame(eat, scale_x=1.02, scale_y=0.96, dy=1, angle=-2.5),
        ],
        "groom": [
            groom,
            deform_frame(groom, scale_x=1.01, scale_y=0.99, angle=-2.2),
            deform_frame(groom, scale_x=0.995, scale_y=1.008, angle=1.5),
            deform_frame(groom, scale_x=1.01, scale_y=0.99, angle=-1.8),
        ],
    }

    total_bytes = 0
    out_dir = ASSETS_DIR / variant
    for name, frames in sheets.items():
        sz = save_sheet(frames, out_dir / f"{name}.png")
        total_bytes += sz
        print(f"  {variant}/{name}.png: {len(frames)} frames, {sz / 1024:.1f} KB")
    return total_bytes


def build_preview_grid() -> None:
    """Render a dark + light checkerboard contact sheet to verify zero white halo."""
    anims = ["idle", "walk", "chase", "sleep", "drag", "happy", "eat", "groom"]
    cell = 160
    cols = 4
    preview = Image.new("RGBA", (cols * cell, len(anims) * cell), (36, 38, 52, 255))
    # Checkerboard half dark, half light to prove clean transparency on both themes
    for r, anim in enumerate(anims):
        s_plain = Image.open(ASSETS_DIR / "cat" / f"{anim}.png").convert("RGBA")
        s_rib = Image.open(ASSETS_DIR / "cat_ribbon" / f"{anim}.png").convert("RGBA")
        samples = [
            (s_plain.crop((0, 0, cell, cell)), (34, 36, 48, 255)),
            (s_plain.crop((cell, 0, cell * 2, cell)), (242, 240, 248, 255)),
            (s_rib.crop((0, 0, cell, cell)), (34, 36, 48, 255)),
            (s_rib.crop((cell, 0, cell * 2, cell)), (242, 240, 248, 255)),
        ]
        for c, (frame, bg_col) in enumerate(samples):
            tile = Image.new("RGBA", (cell, cell), bg_col)
            tile.alpha_composite(frame)
            preview.paste(tile, (c * cell, r * cell))
    preview.save(ROOT / "tools" / "preview_sheet.png", optimize=True)


def main() -> None:
    for k, p in SOURCES.items():
        if not p.exists():
            raise FileNotFoundError(f"Missing source art {k}: {p}")

    br = [remove_white_bg(q) for q in split_quadrants(Image.open(SOURCES["base_ribbon"]))]
    bp = [remove_white_bg(q) for q in split_quadrants(Image.open(SOURCES["base_plain"]))]
    er = [remove_white_bg(q) for q in split_quadrants(Image.open(SOURCES["extra_ribbon"]), right_split_ratio=0.565)]
    ep = [remove_white_bg(q) for q in split_quadrants(Image.open(SOURCES["extra_plain"]), right_split_ratio=0.565)]
    bc = [remove_white_bg(q) for q in split_quadrants(Image.open(SOURCES["blink_chase"]))]
    # bc quadrants: 0=blink_ribbon, 1=blink_plain, 2=chase_ribbon, 3=chase_plain

    print("Building cel-shaded transparent sprite sheets...")
    t_plain = build_variant(
        "cat",
        sit_raw=bp[0], walk1_raw=bp[1], sleep_raw=bp[2], happy_raw=bp[3],
        walk2_raw=ep[0], drag_raw=ep[1], eat_raw=ep[2], groom_raw=ep[3],
        blink_raw=bc[1], chase_raw=bc[3],
    )
    t_rib = build_variant(
        "cat_ribbon",
        sit_raw=br[0], walk1_raw=br[1], sleep_raw=br[2], happy_raw=br[3],
        walk2_raw=er[0], drag_raw=er[1], eat_raw=er[2], groom_raw=er[3],
        blink_raw=bc[0], chase_raw=bc[2],
    )

    build_icon(br[0])
    build_preview_grid()
    print(f"Total sprite assets: {(t_plain + t_rib) / 1024:.1f} KB across both variants!")
    print("Saved assets/icon.ico, assets/icon.png, and tools/preview_sheet.png")


if __name__ == "__main__":
    main()
