"""Generate crisp 32x32 pixel-art sprites and app icon for the Madoka-inspired black kitty."""

from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"

PALETTE: dict[str, tuple[int, int, int, int]] = {
    ".": (0, 0, 0, 0),
    "K": (11, 10, 18, 255),      # Deep outline
    "D": (18, 17, 29, 255),      # Deep shadow fur
    "B": (28, 27, 43, 255),      # Main obsidian fur
    "H": (48, 47, 74, 255),      # Soft indigo highlight
    "S": (72, 70, 108, 255),     # Glossy sheen
    "P": (232, 140, 168, 255),   # Inner ear / nose pink
    "p": (176, 86, 118, 255),    # Deeper pink
    "Y": (255, 214, 58, 255),    # Iconic golden-yellow eye
    "A": (224, 150, 18, 255),    # Amber eye shade
    "W": (255, 252, 240, 255),   # Eye sparkle white
    "E": (16, 12, 24, 255),      # Pupil
    "R": (255, 114, 172, 255),   # Madoka pink ribbon main
    "r": (204, 58, 118, 255),    # Ribbon shade
    "L": (255, 192, 220, 255),   # Ribbon highlight
    "C": (255, 100, 152, 255),   # Heart / blush pink
    "c": (255, 196, 220, 255),   # Heart highlight
    "Z": (196, 214, 255, 255),   # Sleep Zzz light
    "z": (92, 108, 176, 255),    # Sleep Zzz outline
    "F": (164, 212, 242, 255),   # Fish body
    "f": (88, 140, 182, 255),    # Fish shade
    "G": (232, 248, 255, 255),   # Fish highlight
    "w": (214, 124, 154, 255),   # Soft paw pad
    "M": (244, 174, 196, 255),   # Cute mouth
}


def make_grid(rows: list[str]) -> list[list[str]]:
    assert len(rows) == 32, f"Expected 32 rows, got {len(rows)}"
    grid: list[list[str]] = []
    for idx, row in enumerate(rows):
        assert len(row) == 32, f"Row {idx} length is {len(row)}, expected 32: {row!r}"
        grid.append(list(row))
    return grid


def clone_grid(grid: list[list[str]]) -> list[list[str]]:
    return [row[:] for row in grid]


def paint_pixels(grid: list[list[str]], pixels: dict[tuple[int, int], str]) -> None:
    for (x, y), ch in pixels.items():
        if 0 <= x < 32 and 0 <= y < 32:
            grid[y][x] = ch


def stamp_sprite(grid: list[list[str]], ox: int, oy: int, pattern: list[str]) -> None:
    for dy, row in enumerate(pattern):
        for dx, ch in enumerate(row):
            if ch != " ":
                x, y = ox + dx, oy + dy
                if 0 <= x < 32 and 0 <= y < 32:
                    grid[y][x] = ch


def grid_to_image(grid: list[list[str]]) -> Image.Image:
    img = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    px = img.load()
    for y in range(32):
        for x in range(32):
            ch = grid[y][x]
            if ch not in PALETTE:
                raise ValueError(f"Unknown palette symbol {ch!r} at ({x}, {y})")
            px[x, y] = PALETTE[ch]
    return img


def save_sheet(frames: list[list[list[str]]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    sheet = Image.new("RGBA", (32 * len(frames), 32), (0, 0, 0, 0))
    for i, grid in enumerate(frames):
        sheet.paste(grid_to_image(grid), (i * 32, 0))
    sheet.save(path)


# ---------------------------------------------------------------------------
# Reusable small pixel stamps
# ---------------------------------------------------------------------------

HEART_SMALL = [
    " C C ",
    "CcCCC",
    " CCC ",
    "  C  ",
]

HEART_TINY = [
    "C C",
    "CCC",
    " C ",
]

Z_BIG = [
    "ZZZZ",
    "  Z ",
    " Z  ",
    "ZZZZ",
]

Z_SMALL = [
    "ZZZ",
    " Z ",
    "ZZZ",
]

RIBBON_FRONT = [
    " RrLrR ",
    "RLrRrLR",
    " Rr rR ",
]

RIBBON_SIDE = [
    "RrLR",
    "rRLr",
    " r R",
]


# ---------------------------------------------------------------------------
# 1. SITTING BASE (used by idle, happy, groom)
# ---------------------------------------------------------------------------

SITTING_BASE = make_grid([
    "................................",  # 0
    "................................",  # 1
    "................................",  # 2
    "................................",  # 3
    "...........KK.......KK..........",  # 4
    "..........KBPK.....KPBK.........",  # 5
    "..........KBpBK...KBpBK.........",  # 6
    ".........KBBpBKKKKKBpBBK........",  # 7
    ".........KBBBBHHSHHBBBBK........",  # 8
    "........KBBBBHBBBBBHBBBBK.......",  # 9
    "........KBBBBBBBBBBBBBBBK.......",  # 10
    "........KBBBKKKBBBKKKBBBK.......",  # 11
    "........KBBKWYEKBBKWYEKBK.......",  # 12
    "........KBBKYYEKBBKYYEKBK.......",  # 13
    "........KBBKAAAKBBKAAAKBK.......",  # 14
    "........KBBBBBBBPPBBBBBBK.......",  # 15
    ".........KBBBBBBMMBBBBBK........",  # 16
    "..........KKBBBBBBBBKKK.........",  # 17
    "...........KDBBBBBBBBK..........",  # 18
    "..........KDBBBHHBBBBBK.........",  # 19
    ".........KDBBBHBBBBBBBBK........",  # 20
    ".........KDBBBBBBBBBBBBK........",  # 21
    "........KDBBBBBBBBBBBBBBK.......",  # 22
    "........KDBBBBBBBBBBBBBBK.......",  # 23
    "........KDBBBBBBBBBBBBBBK.......",  # 24
    "........KDBBBBKBBKBBKBBBK.......",  # 25
    "........KDBBBBKBBKBBKBBBK.......",  # 26
    "........KDDBBBKBBKBBKBBBK.......",  # 27
    ".........KKDBBKBBKBBKBBK........",  # 28
    "..........KBBBKBBKBBKBBK........",  # 29
    "..........KBBBKBBKBBKBBK........",  # 30
    "...........KKK.KK.KK.KK.........",  # 31
])

TAIL_SIT_0 = [
    (7, 27, "K"), (6, 26, "K"), (5, 25, "K"), (4, 24, "K"), (4, 23, "K"),
    (4, 22, "K"), (4, 21, "K"), (5, 20, "K"), (6, 20, "K"), (7, 21, "K"),
    (7, 22, "K"), (6, 23, "K"), (6, 24, "K"), (7, 25, "K"),
    (6, 25, "B"), (5, 24, "B"), (5, 23, "H"), (5, 22, "H"), (5, 21, "B"),
    (6, 21, "B"), (6, 22, "B"), (7, 26, "D"),
]

TAIL_SIT_1 = [
    (7, 27, "K"), (6, 26, "K"), (5, 25, "K"), (5, 24, "K"), (5, 23, "K"),
    (5, 22, "K"), (5, 21, "K"), (6, 20, "K"), (7, 20, "K"), (8, 21, "K"),
    (7, 22, "K"), (7, 23, "K"), (7, 24, "K"), (7, 25, "K"),
    (6, 25, "B"), (6, 24, "B"), (6, 23, "H"), (6, 22, "H"), (6, 21, "B"),
    (7, 21, "B"), (7, 26, "D"),
]

TAIL_SIT_2 = [
    (7, 27, "K"), (6, 26, "K"), (5, 26, "K"), (4, 25, "K"), (3, 24, "K"),
    (3, 23, "K"), (3, 22, "K"), (4, 21, "K"), (5, 21, "K"), (6, 22, "K"),
    (5, 23, "K"), (5, 24, "K"), (6, 25, "K"), (7, 25, "K"),
    (6, 25, "B"), (5, 25, "B"), (4, 24, "B"), (4, 23, "H"), (4, 22, "H"),
    (5, 22, "B"), (7, 26, "D"),
]


def apply_tail(grid: list[list[str]], tail_pts: list[tuple[int, int, str]]) -> None:
    for x, y, ch in tail_pts:
        grid[y][x] = ch


def apply_sit_ribbon(grid: list[list[str]], dy: int = 0) -> None:
    stamp_sprite(grid, 13, 18 + dy, RIBBON_FRONT)


def build_idle_frames(ribbon: bool) -> list[list[list[str]]]:
    frames = []
    # 6 frames: alert -> tail sway -> half-blink -> blink -> open -> sway back
    tail_seq = [TAIL_SIT_0, TAIL_SIT_1, TAIL_SIT_1, TAIL_SIT_2, TAIL_SIT_2, TAIL_SIT_0]
    for i in range(6):
        g = clone_grid(SITTING_BASE)
        apply_tail(g, tail_seq[i])
        if i == 2:
            # Half blink
            stamp_sprite(g, 11, 12, ["KBBBKKBBKBBB"])
            stamp_sprite(g, 11, 13, ["KYYEKBBKYYEK"])
        elif i == 3:
            # Full gentle blink
            stamp_sprite(g, 11, 12, ["KBBBBBBBBBBK"])
            stamp_sprite(g, 11, 13, ["KBBKKKBBKKBK"])
            stamp_sprite(g, 11, 14, ["KBBBBBBBBBBK"])
        elif i == 4:
            # Cute clean right-ear flick (tilt tip 1px outward)
            paint_pixels(g, {
                (20, 4): ".", (21, 4): ".", (21, 4): "K", (22, 4): "K",
                (19, 5): "K", (20, 5): "B", (21, 5): "P", (22, 5): "B", (23, 5): "K",
            })
        if ribbon:
            apply_sit_ribbon(g)
        frames.append(g)
    return frames


def build_happy_frames(ribbon: bool) -> list[list[list[str]]]:
    frames = []
    heart_positions = [(24, 5), (25, 3), (24, 2), (25, 4)]
    tail_seq = [TAIL_SIT_1, TAIL_SIT_0, TAIL_SIT_1, TAIL_SIT_2]
    for i in range(4):
        g = clone_grid(SITTING_BASE)
        apply_tail(g, tail_seq[i])
        # Happy curved eyes (^ ^) + pink blush cheeks
        stamp_sprite(g, 11, 12, ["KBKKKBBBKKKB"])
        stamp_sprite(g, 11, 13, ["KKBBBKKBBBKK"])
        stamp_sprite(g, 11, 14, ["KBCBBBBBBCBK"])
        # Slight joyful bob on frames 1 & 3
        if i % 2 == 1:
            # Shift upper body/head up by 1 px cleanly by shifting rows 4..26 up 1
            shifted = clone_grid(g)
            for y in range(3, 25):
                shifted[y] = g[y + 1][:]
            shifted[25] = g[25][:]
            g = shifted
        if ribbon:
            apply_sit_ribbon(g, dy=-1 if i % 2 == 1 else 0)
        hx, hy = heart_positions[i]
        stamp_sprite(g, hx, hy, HEART_SMALL if i % 2 == 0 else HEART_TINY)
        if i in (1, 2):
            stamp_sprite(g, 4, 7 - (i - 1), HEART_TINY)
        frames.append(g)
    return frames


def build_groom_frames(ribbon: bool) -> list[list[list[str]]]:
    """Cute sitting kitty lifting paw to wash cheek."""
    frames = []
    for i in range(4):
        g = clone_grid(SITTING_BASE)
        apply_tail(g, TAIL_SIT_0 if i % 2 == 0 else TAIL_SIT_1)
        # Closed content eyes while washing face
        stamp_sprite(g, 11, 12, ["KBBBBBBBBBBK"])
        stamp_sprite(g, 11, 13, ["KBBKKKBBKKBK"])
        stamp_sprite(g, 11, 14, ["KBBBBBBBBBBK"])
        if ribbon:
            apply_sit_ribbon(g)
        # Raised right paw brushing cheek (moves up/down smoothly)
        paw_y = 14 if i in (1, 2) else 17
        stamp_sprite(g, 20, paw_y, [
            " KKK ",
            "KBBwK",
            "KBwBK",
            "KBBBK",
            " KKK ",
        ])
        if i in (1, 2):
            # Subtle cute blush
            paint_pixels(g, {(12, 14): "C", (13, 14): "C"})
        frames.append(g)
    return frames


# ---------------------------------------------------------------------------
# 2. WALKING BASE (facing RIGHT, 4-frame cat stride)
# ---------------------------------------------------------------------------

WALK_BODY_BASE = make_grid([
    "................................",  # 0
    "................................",  # 1
    "................................",  # 2
    "................................",  # 3
    "................................",  # 4
    "................................",  # 5
    "................................",  # 6
    "..................KK....KK......",  # 7
    ".................KBPK..KPBK.....",  # 8
    ".................KBpBKKBpBK.....",  # 9
    "................KBBHHSHHBBBK....",  # 10
    "...............KBBBHBBBBHBBBK...",  # 11
    "...............KBBBBBBBBBBBBK...",  # 12
    "...............KBBBBKKKBBKKBK...",  # 13
    "...............KBBBKWYEKWYEKK...",  # 14
    "...............KBBBKYYEKYYEKK...",  # 15
    "...............KBBBKAAAKAAAPK...",  # 16
    "........KKKKKKKKBBBBBBBBBBMK....",  # 17
    ".......KDBBHHSHHBBBBBBBBKKK.....",  # 18
    "......KDBBHBBBBBBBBBBBBK........",  # 19
    "......KDBBBBBBBBBBBBBBBK........",  # 20
    "......KDBBBBBBBBBBBBBBBK........",  # 21
    "......KDBBBBBBBBBBBBBBBK........",  # 22
    "......KDDBBBBBBBBBBBBBBK........",  # 23
    ".......KKBBBBBBBBBBBBKK.........",  # 24
    "................................",  # 25
    "................................",  # 26
    "................................",  # 27
    "................................",  # 28
    "................................",  # 29
    "................................",  # 30
    "................................",  # 31
])

WALK_TAILS = [
    # Frame 0: graceful raised S-tail
    [(6, 19, "K"), (5, 18, "K"), (4, 17, "K"), (3, 16, "K"), (3, 15, "K"),
     (3, 14, "K"), (4, 13, "K"), (5, 13, "K"), (6, 14, "K"), (5, 15, "K"),
     (5, 16, "K"), (6, 17, "K"), (7, 18, "K"),
     (6, 18, "B"), (5, 17, "B"), (4, 16, "H"), (4, 15, "H"), (4, 14, "B"), (5, 14, "B")],
    # Frame 1: tail sways slightly up/forward
    [(6, 19, "K"), (5, 18, "K"), (4, 17, "K"), (4, 16, "K"), (4, 15, "K"),
     (4, 14, "K"), (5, 13, "K"), (6, 13, "K"), (7, 14, "K"), (6, 15, "K"),
     (6, 16, "K"), (6, 17, "K"), (7, 18, "K"),
     (6, 18, "B"), (5, 17, "B"), (5, 16, "H"), (5, 15, "H"), (5, 14, "B"), (6, 14, "B")],
    # Frame 2: tail sways back
    [(6, 19, "K"), (5, 18, "K"), (4, 17, "K"), (3, 16, "K"), (2, 15, "K"),
     (2, 14, "K"), (3, 13, "K"), (4, 13, "K"), (5, 14, "K"), (4, 15, "K"),
     (5, 16, "K"), (6, 17, "K"), (7, 18, "K"),
     (6, 18, "B"), (5, 17, "B"), (4, 16, "B"), (3, 15, "H"), (3, 14, "H"), (4, 14, "B")],
    # Frame 3: middle return
    [(6, 19, "K"), (5, 18, "K"), (4, 17, "K"), (4, 16, "K"), (3, 15, "K"),
     (4, 14, "K"), (5, 13, "K"), (6, 13, "K"), (6, 14, "K"), (5, 15, "K"),
     (6, 16, "K"), (6, 17, "K"), (7, 18, "K"),
     (6, 18, "B"), (5, 17, "B"), (5, 16, "H"), (4, 15, "H"), (5, 14, "B")],
]

WALK_LEGS = [
    # Frame 0: stride wide (rows 24..31 so legs always connect smoothly to torso)
    [
        ".......KKBBBBBBBBBBBBKK.........",  # 24
        ".......KBBK.....KBBK............",  # 25
        "......KBBK.....KBBK.............",  # 26
        ".....KBBK.KK..KBBK.KK...........",  # 27
        ".....KBBKKBK..KBBKKBK...........",  # 28
        "....KBBK.KBK...KBBKKBK..........",  # 29
        "....KBBK.KBK....KBBKKBK.........",  # 30
        ".....KK...KK.....KK..KK.........",  # 31
    ],
    # Frame 1: passing step (connects seamlessly to lifted torso at row 23)
    [
        "........KBBK....KBBK............",  # 24
        "........KBBK....KBBK............",  # 25
        "........KBBK....KBBK............",  # 26
        "........KBBKK...KBBKK...........",  # 27
        "........KBBKBK..KBBKBK..........",  # 28
        "........KBBKBK..KBBKBK..........",  # 29
        "........KBBK.K..KBBK............",  # 30
        ".........KK......KK.............",  # 31
    ],
    # Frame 2: opposite stride
    [
        ".......KKBBBBBBBBBBBBKK.........",  # 24
        ".......KBBK....KBBK.............",  # 25
        ".......KBBK....KBBK.............",  # 26
        "......KKKBBK..KKKBBK............",  # 27
        "......KBKKBBK.KBKKBBK...........",  # 28
        ".....KBK..KBBKKBK.KBBK..........",  # 29
        ".....KBK..KBBKKBK..KBBK.........",  # 30
        "......KK...KK..KK...KK..........",  # 31
    ],
    # Frame 3: passing step (connects seamlessly to lifted torso at row 23)
    [
        "........KBBK....KBBK............",  # 24
        "........KBBK....KBBK............",  # 25
        "........KBBK....KBBK............",  # 26
        ".......KKBBK...KKBBK............",  # 27
        ".......KBKBBK..KBKBBK...........",  # 28
        ".......KBKBBK..KBKBBK...........",  # 29
        "........KKBBK...KKBBK...........",  # 30
        "..........KK......KK............",  # 31
    ],
]


def build_walk_frames(ribbon: bool) -> list[list[list[str]]]:
    frames = []
    for i in range(4):
        g = clone_grid(WALK_BODY_BASE)
        apply_tail(g, WALK_TAILS[i])
        # Slight natural bounce on passing frames 1 & 3 (lift body & head 1px)
        if i in (1, 3):
            lifted = [["." for _ in range(32)] for _ in range(32)]
            for y in range(1, 25):
                lifted[y - 1] = g[y][:]
            g = lifted
        # Paint legs onto rows 24..31 so there is never a gap
        for offset, leg_row in enumerate(WALK_LEGS[i]):
            y = 24 + offset
            for x, ch in enumerate(leg_row):
                if ch != ".":
                    g[y][x] = ch
        if ribbon:
            dy = -1 if i in (1, 3) else 0
            stamp_sprite(g, 18, 17 + dy, RIBBON_SIDE)
        frames.append(g)
    return frames


# ---------------------------------------------------------------------------
# 3. SLEEPING CURLED-UP KITTY (4 frames with breathing & floating Zzz)
# ---------------------------------------------------------------------------

SLEEP_BASE = make_grid([
    "................................",  # 0
    "................................",  # 1
    "................................",  # 2
    "................................",  # 3
    "................................",  # 4
    "................................",  # 5
    "................................",  # 6
    "................................",  # 7
    "................................",  # 8
    "................................",  # 9
    "................................",  # 10
    "................................",  # 11
    "................................",  # 12
    "................................",  # 13
    "................................",  # 14
    "................................",  # 15
    "................................",  # 16
    "..................KK....KK......",  # 17
    ".........KKKKKK..KBPK..KPBK.....",  # 18
    ".......KKBBHHSHKKKBpBKKBpBK.....",  # 19
    "......KDBBHBBBBBBBHHSHHBBBBK....",  # 20
    ".....KDBBBBBBBBBBHBBBBBHBBBBK...",  # 21
    "....KDBBBBBBBBBBBBBBBBBBBBBBK...",  # 22
    "....KDBBBBBBBBBBBBBBBBBBBBBBK...",  # 23
    "....KDBBBBBBBBBBBKKKBBBKKKBBK...",  # 24
    "....KDBBBBBBBBBBBBBBKKBBBBBBK...",  # 25
    "....KDDBBBBBBBBBBBBBPPBBBBBK....",  # 26
    ".....KDDDBBBBBBBBBBBBBBBBBK.....",  # 27
    ".....KBBKKKKKKKKBBBBBBBBKK......",  # 28
    "......KBBBBBBHHBBBBBBBBK........",  # 29
    ".......KDBBBBBBBBBBBBBK.........",  # 30
    "........KKKKKKKKKKKKKK..........",  # 31
])


def build_sleep_frames(ribbon: bool) -> list[list[list[str]]]:
    frames = []
    for i in range(4):
        g = clone_grid(SLEEP_BASE)
        # Gentle breathing on frames 1 & 2 (raise back curve by 1px)
        if i in (1, 2):
            paint_pixels(g, {
                (9, 17): "K", (10, 17): "K", (11, 17): "K", (12, 17): "K", (13, 17): "K", (14, 17): "K",
                (9, 18): "B", (10, 18): "H", (11, 18): "H", (12, 18): "S", (13, 18): "H", (14, 18): "B",
                (8, 18): "K", (15, 18): "K",
            })
        if ribbon:
            stamp_sprite(g, 14, 24, RIBBON_SIDE)
        # Floating Zzz animation
        if i == 0:
            stamp_sprite(g, 23, 11, Z_SMALL)
        elif i == 1:
            stamp_sprite(g, 24, 9, Z_SMALL)
            stamp_sprite(g, 20, 13, Z_SMALL)
        elif i == 2:
            stamp_sprite(g, 24, 6, Z_BIG)
            stamp_sprite(g, 21, 12, Z_SMALL)
        else:
            stamp_sprite(g, 25, 4, Z_BIG)
        frames.append(g)
    return frames


# ---------------------------------------------------------------------------
# 4. DRAGGED / DANGLING KITTY (4 frames, kicking little paws + swinging tail)
# ---------------------------------------------------------------------------

DRAG_BASE = make_grid([
    "................................",  # 0
    "................................",  # 1
    "................................",  # 2
    "................................",  # 3
    "..........KK........KK..........",  # 4
    ".........KBPK......KPBK.........",  # 5
    "........KBBpBK....KBpBBK........",  # 6
    "........KBBBBKKKKKKBBBBK........",  # 7
    "........KBBBHHSHHBBBBBBK........",  # 8
    "........KBBBBBBBBBBBBBBK........",  # 9
    "........KBBKKKKBBKKKKBBK........",  # 10
    "........KBBKWYEKBBKWYEBK........",  # 11
    "........KBBKYYEKBBKYYEBK........",  # 12
    "........KBBKAAAKBBKAAABK........",  # 13
    "........KBBBBBBBPPBBBBBK........",  # 14
    ".........KBBBBBBMMBBBBK.........",  # 15
    "..........KKBBBBBBBBKK..........",  # 16
    "...........KDBBBBBBBK...........",  # 17
    "..........KDBBBHHBBBBK..........",  # 18
    "..........KDBBBBBBBBBK..........",  # 19
    "..........KDBBBBBBBBBK..........",  # 20
    "..........KDBBBBBBBBBK..........",  # 21
    "..........KDBBBBBBBBBK..........",  # 22
    "..........KDBBBBBBBBBK..........",  # 23
    "..........KDBBBBBBBBBK..........",  # 24
    "...........KDBBBBBBBK...........",  # 25
    "...........KKBBBBBBKK...........",  # 26
    "................................",  # 27
    "................................",  # 28
    "................................",  # 29
    "................................",  # 30
    "................................",  # 31
])


def build_drag_frames(ribbon: bool) -> list[list[list[str]]]:
    frames = []
    for i in range(4):
        g = clone_grid(DRAG_BASE)
        # Front dangling paws kicking subtly
        if i in (0, 2):
            stamp_sprite(g, 7, 19, ["KKK", "KBB", "Kwk", "KK."][:0])
            paint_pixels(g, {
                (8, 19): "K", (9, 19): "K", (8, 20): "K", (9, 20): "B", (8, 21): "K", (9, 21): "w", (9, 22): "K",
                (21, 19): "K", (22, 19): "K", (21, 20): "B", (22, 20): "K", (21, 21): "w", (22, 21): "K", (21, 22): "K",
            })
        elif i == 1:
            paint_pixels(g, {
                (7, 18): "K", (8, 18): "K", (9, 18): "K", (7, 19): "K", (8, 19): "w", (9, 19): "B", (8, 20): "K", (9, 20): "K",
                (21, 20): "K", (22, 20): "K", (21, 21): "B", (22, 21): "K", (21, 22): "w", (22, 22): "K", (21, 23): "K",
            })
        else:
            paint_pixels(g, {
                (8, 20): "K", (9, 20): "K", (8, 21): "K", (9, 21): "B", (8, 22): "K", (9, 22): "w", (9, 23): "K",
                (21, 18): "K", (22, 18): "K", (23, 18): "K", (21, 19): "B", (22, 19): "w", (23, 19): "K", (21, 20): "K", (22, 20): "K",
            })

        # Hind legs kicking alternately
        left_y = 27 if i != 1 else 26
        right_y = 27 if i != 3 else 26
        stamp_sprite(g, 11, left_y, ["KBBK", "KBwK", " KK "])
        stamp_sprite(g, 16, right_y, ["KBBK", "KBwK", " KK "])

        # Connected swinging tail attached cleanly to lower hip
        drag_tails = [
            [(10, 24, "K"), (9, 25, "K"), (8, 26, "K"), (8, 27, "K"), (8, 28, "K"),
             (9, 28, "K"), (10, 27, "K"), (10, 26, "K"), (9, 26, "B"), (9, 27, "H")],
            [(10, 24, "K"), (9, 24, "K"), (8, 25, "K"), (7, 26, "K"), (7, 27, "K"),
             (8, 27, "K"), (9, 26, "K"), (8, 26, "H"), (9, 25, "B")],
            [(20, 24, "K"), (21, 25, "K"), (22, 26, "K"), (22, 27, "K"), (22, 28, "K"),
             (21, 28, "K"), (20, 27, "K"), (20, 26, "K"), (21, 26, "B"), (21, 27, "H")],
            [(20, 24, "K"), (21, 24, "K"), (22, 25, "K"), (23, 26, "K"), (23, 27, "K"),
             (22, 27, "K"), (21, 26, "K"), (22, 26, "H"), (21, 25, "B")],
        ]
        apply_tail(g, drag_tails[i])

        if ribbon:
            stamp_sprite(g, 12, 17, RIBBON_FRONT)
        frames.append(g)
    return frames


# ---------------------------------------------------------------------------
# 5. EATING FISH KITTY (4 frames, nibbling a cute blue-silver fish)
# ---------------------------------------------------------------------------

EAT_BASE = make_grid([
    "................................",  # 0
    "................................",  # 1
    "................................",  # 2
    "................................",  # 3
    "................................",  # 4
    "................................",  # 5
    "................................",  # 6
    "................................",  # 7
    "................................",  # 8
    "................................",  # 9
    "................................",  # 10
    "................................",  # 11
    "..............KK....KK..........",  # 12
    ".............KBPK..KPBK.........",  # 13
    ".............KBpBKKBpBK.........",  # 14
    "............KBBHHSHHBBBK........",  # 15
    "...........KBBBHBBBBHBBBK.......",  # 16
    "......KKKKKKBBBBBBBBBBBBK.......",  # 17
    ".....KDBBHHKBBBBKKKBBKKBK.......",  # 18
    "....KDBBHBBKBBBKWYEKWYEKK.......",  # 19
    "....KDBBBBBKBBBKYYEKYYEKK.......",  # 20
    "....KDBBBBBKBBBBBBBBBBBPK.......",  # 21
    "....KDBBBBBKBBBBBBBBBBMK........",  # 22
    "....KDBBBBBBBBBBBBBBBKK.........",  # 23
    "....KDBBBBBBBBBBBBBBK...........",  # 24
    "....KDDBBBBBBBBBBBBBK...........",  # 25
    ".....KKBBBBBKBBBKBBBK...........",  # 26
    ".......KBBBBKBBBKBBBK...........",  # 27
    ".......KBBBBKBBBKBBBK...........",  # 28
    ".......KBBBBKBBBKBBBK...........",  # 29
    ".......KBBBBKBBBKBBBK...........",  # 30
    "........KKKK.KKK.KKK............",  # 31
])

FISH_FULL = [
    "  KKKK  K ",
    " KGGFFKKFK",
    "KGFKFFFGFK",
    " KffFFKKfK",
    "  KKKK  K ",
]

FISH_BITTEN = [
    "   KKK  K ",
    "  KGGFKKFK",
    "  KFFFFGFK",
    "  KffFKKfK",
    "   KKK  K ",
]


def build_eat_frames(ribbon: bool) -> list[list[list[str]]]:
    frames = []
    for i in range(4):
        g = clone_grid(EAT_BASE)
        apply_tail(g, [
            (3, 24, "K"), (2, 23, "K"), (2, 22, "K"), (2, 21, "K"),
            (3, 20, "K"), (4, 21, "K"), (3, 22, "H"), (3, 23, "B"),
        ])
        if i in (1, 3):
            # Cleanly close both eyes happily while munching
            for x in range(15, 25):
                if g[19][x] in ("W", "Y", "E", "A"):
                    g[19][x] = "B"
                if g[20][x] in ("W", "Y", "E", "A"):
                    g[20][x] = "K"
            # Dip the head area (x >= 11, y = 12..23) down by 1px for a munch motion
            dipped = clone_grid(g)
            for y in range(23, 12, -1):
                for x in range(11, 26):
                    dipped[y][x] = g[y - 1][x]
            for x in range(11, 26):
                dipped[12][x] = "."
            g = dipped
            # Happy sparkle above fish
            paint_pixels(g, {(24, 24): "Y", (25, 23): "W", (26, 24): "Y"})
        if ribbon:
            stamp_sprite(g, 15, 23 if i in (1, 3) else 22, RIBBON_SIDE)
        # Draw fish on the ground in front of kitty
        stamp_sprite(g, 21, 27, FISH_FULL if i < 2 else FISH_BITTEN)
        frames.append(g)
    return frames


# ---------------------------------------------------------------------------
# 6. APP / TRAY ICON (32x32 portrait close-up of the black kitty face)
# ---------------------------------------------------------------------------

ICON_PORTRAIT = make_grid([
    "................................",  # 0
    "................................",  # 1
    ".....KKK................KKK.....",  # 2
    "....KBBPK..............KPBBK....",  # 3
    "....KBBPPK............KPPBBK....",  # 4
    "...KBBBpPPK..........KPPpBBBK...",  # 5
    "...KBBBBpPPK........KPPpBBBBK...",  # 6
    "...KBBBBBpPPKKKKKKKKPPpBBBBBK...",  # 7
    "..KBBBBBBBHHSSSHHHSSSHBBBBBBBK..",  # 8
    "..KBBBBBBHBBBBBBBBBBBBHBBBBBBK..",  # 9
    "..KBBBBBBBBBBBBBBBBBBBBBBBBBBK..",  # 10
    ".KBBBBBBBBBBBBBBBBBBBBBBBBBBBBK.",  # 11
    ".KBBBBKKKKKKBBBBBBBBKKKKKKBBBBK.",  # 12
    ".KBBBKWWYEYYKKBBBBKKWWYEYYKKBBK.",  # 13
    ".KBBBKWYYEYYYKBBBBKKWYYEYYYKBBK.",  # 14
    ".KBBBKYYYEYYYKBBBBKKYYYEYYYKBBK.",  # 15
    ".KBBBKAYYEYAAKBBBBKKAYYEYAAKBBK.",  # 16
    ".KBBBBKAAAAAKBBBBBBBKAAAAAKBBBK.",  # 17
    ".KBBBBBKPPKKBBBBBBBBBBKKPPKBBBK.",  # 18
    ".KBBBBBBBBBBBBPPPPBBBBBBBBBBBBK.",  # 19
    "..KBBBBBBBBBBBPPPPBBBBBBBBBBBK..",  # 20
    "..KBBBBBBBBBBBBMMBBBBBBBBBBBBK..",  # 21
    "...KBBBBBBBBBMMKKMMBBBBBBBBBK...",  # 22
    "....KKBBBBBBBBBBBBBBBBBBBBKK....",  # 23
    "......KKKBBBBBBBBBBBBBBKKK......",  # 24
    ".........KKKRRrLLrRRKKK.........",  # 25
    "..........KRLRrRRrRLRK..........",  # 26
    "..........KRRrRRRRrRRK..........",  # 27
    "...........KKrR..RrKK...........",  # 28
    ".............KK..KK.............",  # 29
    "................................",  # 30
    "................................",  # 31
])


def generate_all() -> None:
    for variant, ribbon in [("cat", False), ("cat_ribbon", True)]:
        out = ASSETS_DIR / variant
        save_sheet(build_idle_frames(ribbon), out / "idle.png")
        save_sheet(build_walk_frames(ribbon), out / "walk.png")
        save_sheet(build_sleep_frames(ribbon), out / "sleep.png")
        save_sheet(build_drag_frames(ribbon), out / "drag.png")
        save_sheet(build_happy_frames(ribbon), out / "happy.png")
        save_sheet(build_eat_frames(ribbon), out / "eat.png")
        save_sheet(build_groom_frames(ribbon), out / "groom.png")

    icon_img = grid_to_image(ICON_PORTRAIT)
    icon_256 = icon_img.resize((256, 256), Image.Resampling.NEAREST)
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    icon_256.save(ASSETS_DIR / "icon.png")
    icon_256.save(
        ASSETS_DIR / "icon.ico",
        format="ICO",
        sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )

    # Also build a 4x upscaled preview contact sheet so we can visually inspect every frame
    preview_rows = ["idle", "walk", "sleep", "drag", "happy", "eat", "groom"]
    max_cols = 6
    cell = 128
    preview = Image.new("RGBA", (max_cols * cell, len(preview_rows) * cell), (242, 240, 248, 255))
    for r_idx, name in enumerate(preview_rows):
        sheet = Image.open(ASSETS_DIR / "cat_ribbon" / f"{name}.png")
        n_frames = sheet.width // 32
        for c_idx in range(n_frames):
            frame = sheet.crop((c_idx * 32, 0, (c_idx + 1) * 32, 32))
            up = frame.resize((cell, cell), Image.Resampling.NEAREST)
            preview.alpha_composite(up, (c_idx * cell, r_idx * cell))
    preview.save(ROOT / "tools" / "preview_sheet.png")
    print("Generated all sprites, icon.ico, and tools/preview_sheet.png")


if __name__ == "__main__":
    generate_all()
