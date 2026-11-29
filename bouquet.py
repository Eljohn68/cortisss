#!/usr/bin/env python3
"""
~ A Digital Bouquet ~
An animated, colourful ASCII-art flower bouquet for your terminal.

Features
  * roses, tulips, daisies, lavender and little blossoms that GROW and then sway
  * a wrapped bouquet with a ribbon and a bow with swinging tails
  * floating hearts, twinkling sparkles and falling petals
  * a glowing typewriter message
  * pure Python standard library (time, os, sys, math, random, shutil)

Run:      python bouquet.py
Options:  python bouquet.py --ascii     (use plain ASCII only, for very old consoles)
Quit:     press Ctrl+C
"""

import math
import os
import random
import shutil
import sys
import time

# --------------------------------------------------------------------------
#  Basic setup
# --------------------------------------------------------------------------

# Make sure we can print Unicode hearts etc. (matters mostly on Windows).
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# "--ascii" switches off fancy Unicode characters.
UNICODE = "--ascii" not in sys.argv

# Size of the drawing canvas in terminal cells (columns x rows).
W, H = 72, 28
CX = W // 2          # horizontal centre of the canvas
RIM = 16             # row where the wrapping paper starts
FPS = 24             # target frames per second

MESSAGE = ("testing♡"
           if UNICODE else
           "yandelll")
TYPE_START = 4.2     # seconds before the typewriter begins
TYPE_SPEED = 13.0    # characters per second

# ANSI escape sequences ----------------------------------------------------
ESC = "\x1b"
ENTER = f"{ESC}[?1049h{ESC}[?25l{ESC}[0;40m{ESC}[2J"   # alt screen, hide cursor, black bg
EXIT = f"{ESC}[0m{ESC}[?25h{ESC}[?1049l"                # restore everything
CLEAR = f"{ESC}[0;40m{ESC}[2J"


def enable_ansi():
    """Windows 10+ needs this tiny trick to switch on ANSI colour support."""
    if os.name == "nt":
        os.system("")


# --------------------------------------------------------------------------
#  Colours  (256-colour ANSI codes).  Each name -> (normal, bright/glow)
# --------------------------------------------------------------------------
PAL = {
    "pink":   (205, 218),
    "hot":    (198, 212),
    "red":    (196, 210),
    "purple": (135, 183),
    "lilac":  (141, 189),
    "yellow": (220, 229),
    "orange": (214, 222),
    "white":  (254, 231),
    "green":  (34, 77),
    "dgreen": (28, 71),
}

# --------------------------------------------------------------------------
#  Flower sprites.  Each is (rows, accent_characters).
#  Characters in `accent_characters` use the flower's accent colour,
#  everything else uses its main colour.
# --------------------------------------------------------------------------
SPRITES = {
    "rose":     ([" .@@@. ",
                  "(@(@)@)",
                  " `@@@' "], "()"),
    "tulip":    ([r" /\|/\ ",
                  r"|@@@@@|",
                  r"\@@@@@/",
                  r" `---' "], "@"),
    "daisy":    ([r" \ | / ",
                  r"--(O)--",
                  r" / | \ "], "O"),
    "lavender": (["  o  ",
                  " *o* ",
                  " o*o ",
                  "  *  "], "o"),
    "blossom":  (["(@)"], "@"),
    "fern":     ([r"\ | /",
                  r" \|/ "], "|"),
}

# Flowers: kind, head x, head y, grow-delay (s), main colour, accent colour, leaves?
FLOWER_SPECS = [
    # --- ferns / greenery at the back --------------------------------------
    ("fern",     12, 13, 0.0, "green",  "dgreen", False),
    ("fern",     60, 13, 0.1, "green",  "dgreen", False),
    ("fern",     17, 15, 0.1, "dgreen", "green",  False),
    ("fern",     55, 15, 0.2, "dgreen", "green",  False),
    # --- the flowers ---------------------------------------------------------
    ("lavender", 36,  3, 0.4, "purple", "lilac",  True),
    ("tulip",    27,  5, 0.7, "pink",   "hot",    True),
    ("tulip",    45,  5, 1.0, "yellow", "orange", True),
    ("lavender", 19,  8, 0.6, "purple", "lilac",  False),
    ("lavender", 53,  8, 0.9, "lilac",  "purple", False),
    ("rose",     36,  8, 1.3, "red",    "pink",   True),
    ("rose",     27, 10, 1.5, "pink",   "white",  True),
    ("rose",     45, 10, 1.7, "white",  "pink",   True),
    ("daisy",    20, 13, 1.1, "white",  "yellow", False),
    ("daisy",    52, 13, 1.4, "white",  "yellow", False),
    ("rose",     36, 13, 1.9, "purple", "lilac",  False),
    ("blossom",  14, 11, 1.6, "pink",   "white",  False),
    ("blossom",  58, 11, 1.8, "yellow", "white",  False),
    ("blossom",  28, 15, 2.0, "yellow", "white",  False),
    ("blossom",  44, 15, 2.1, "pink",   "white",  False),
]

GROW_TIME = 1.0   

random.seed(7)
FLOWERS = []
for kind, x, y, delay, main, accent, leaves in FLOWER_SPECS:
    FLOWERS.append({
        "kind": kind, "x": x, "y": y, "delay": delay,
        "main": main, "accent": accent, "leaves": leaves,
        "amp": random.uniform(0.7, 1.3),          
        "speed": random.uniform(1.1, 1.7),     
        "phase": random.uniform(0, 6.28),     
    })
random.seed() 


BLANK = (" ", -1, False)


def clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


def ease_out(x):
    """Smooth slow-down curve used for growing stems."""
    return 1 - (1 - x) ** 3


def new_grid():
    return [[BLANK] * W for _ in range(H)]


def put(g, x, y, ch, col, bold=False):
    """Safely put one character on the canvas."""
    if 0 <= x < W and 0 <= y < H and ch != " ":
        g[y][x] = (ch, col, bold)


def put_text(g, x, y, text, col, bold=False):
    for i, ch in enumerate(text):
        put(g, x + i, y, ch, col, bold)


sparkles = []   
hearts = []    
petals = []    
_acc = {"spark": 0.0, "heart": 0.0, "petal": 0.0}
_bloomed = set()  

SPARK_COLS = [231, 229, 225, 219, 195, 223]
HEART_COLS = [205, 196, 213, 177, 218, 211]
PETAL_COLS = [218, 211, 225, 183, 229, 217]
HEART_CHARS = ["♥", "♥", "♡"] if UNICODE else ["v", "v", "o"]
SPARK_SEQ = [".", "+", "*", "+", "."]
PETAL_SEQ = ["(", "~", ")", "~"]       


def spawn_spark(t, x=None, y=None):
    if x is None:
        if random.random() < 0.65:
            x, y = random.uniform(10, 62), random.uniform(0, 17)
        else:
            x, y = random.uniform(1, W - 2), random.uniform(0, H - 1)
    sparkles.append([x, y, t, random.uniform(0.7, 1.6), random.choice(SPARK_COLS)])


def update_particles(t, dt):
    """Spawn new particles and delete old ones."""
    _acc["spark"] += 15 * dt
    _acc["heart"] += 1.5 * dt
    _acc["petal"] += 2.6 * dt
    while _acc["spark"] >= 1:
        _acc["spark"] -= 1
        spawn_spark(t)
    while _acc["heart"] >= 1:
        _acc["heart"] -= 1
        hearts.append([CX + random.uniform(-24, 24), H - 6 + random.uniform(-2, 2), t,
                       random.uniform(2.4, 4.4), random.uniform(1.0, 2.4),
                       random.uniform(0, 6.28), random.choice(HEART_CHARS),
                       random.choice(HEART_COLS)])
    while _acc["petal"] >= 1:
        _acc["petal"] -= 1
        petals.append([random.uniform(2, W - 3), -1, t, random.uniform(2.0, 3.6),
                       random.uniform(1.5, 3.0), random.uniform(0, 6.28),
                       random.choice(PETAL_COLS)])
    sparkles[:] = [s for s in sparkles if t - s[2] < s[3]]
    hearts[:] = [h for h in hearts if h[1] - h[3] * (t - h[2]) > -2]
    petals[:] = [p for p in petals if p[1] + p[3] * (t - p[2]) < H + 1]


def draw_particles(g, t):
    def free(x, y):
        return 0 <= x < W and 0 <= y < H and g[y][x][0] == " "

    for p in petals:
        age = t - p[2]
        y = int(p[1] + p[3] * age)
        x = int(round(p[0] + p[4] * math.sin(age * 1.4 + p[5])))
        if free(x, y):
            ch = PETAL_SEQ[int(age * 4 + p[5]) % 4]
            g[y][x] = (ch, p[6], False)
    for h in hearts:
        age = t - h[2]
        y = int(round(h[1] - h[3] * age))
        x = int(round(h[0] + h[4] * math.sin(age * 1.6 + h[5])))
        if free(x, y):
            g[y][x] = (h[6], h[7], True)
    for s in sparkles:
        frac = (t - s[2]) / s[3]
        ch = SPARK_SEQ[min(int(frac * len(SPARK_SEQ)), len(SPARK_SEQ) - 1)]
        x, y = int(s[0]), int(s[1])
        if free(x, y):
            g[y][x] = (ch, s[4], True)


def flower_pose(f, t):
    ax = CX + (f["x"] - CX) * 0.12       
    ay = RIM + 1
    b = clamp((t - f["delay"]) / GROW_TIME)  
    e = ease_out(b)
    height_factor = (ay - f["y"]) / 12.0    
    wind = 0.6 * math.sin(t * 0.7) + f["amp"] * math.sin(t * f["speed"] + f["phase"])
    hx = ax + (f["x"] - ax) * e + wind * height_factor * e
    hy = ay + (f["y"] - ay) * e + 0.35 * e * math.sin(t * f["speed"] * 0.9 + f["phase"])
    return ax, ay, hx, hy, b


def draw_stem(g, hx, hy, ax, ay, y_start, colour):
    """Draw a stem from the flower head down to the wrapping paper."""
    if abs(ay - hy) < 0.5:
        return
    for y in range(y_start, RIM):
        x1 = hx + (ax - hx) * (y - hy) / (ay - hy)
        x2 = hx + (ax - hx) * (y + 1 - hy) / (ay - hy)
        xi, xj = int(round(x1)), int(round(x2))
        ch = "\\" if xj > xi else "/" if xj < xi else "|"
        put(g, xi, y, ch, colour)


def draw_leaves(g, hx, hy, ax, ay, y_start, t):
    """Little leaves along the stem."""
    length = RIM - y_start
    if length < 4:
        return
    green = PAL["green"][0]
    for frac, side in ((0.45, -1), (0.75, 1)):
        y = int(y_start + length * frac)
        x = int(round(hx + (ax - hx) * (y - hy) / (ay - hy)))
        flutter = 1 if math.sin(t * 1.5 + y) > 0.6 else 0  
        if side < 0:
            put_text(g, x - 2 - flutter, y, "(~", green)
        else:
            put_text(g, x + 1 + flutter, y, "~)", green)


def draw_flowers(g, t):
    """Draw all stems first, then all heads (so heads overlap stems)."""
    poses = []
    for i, f in enumerate(FLOWERS):
        ax, ay, hx, hy, b = flower_pose(f, t)
        poses.append((f, ax, ay, hx, hy, b))

    for f, ax, ay, hx, hy, b in poses:
        if b <= 0:
            continue
        rows, _ = SPRITES[f["kind"]]
        h = len(rows) if b >= 1 else 1
        y_start = int(round(hy)) - h // 2 + h
        col = PAL["dgreen"][0] if f["kind"] == "fern" else PAL["green"][0]
        draw_stem(g, hx, hy, ax, ay, y_start, col)
        if f["leaves"] and b >= 1:
            draw_leaves(g, hx, hy, ax, ay, y_start, t)

    for idx, (f, ax, ay, hx, hy, b) in enumerate(poses):
        if b <= 0:
            continue
        cx, cy = int(round(hx)), int(round(hy))
        if b < 1:             
            put(g, cx, cy, "o", PAL[f["main"]][0], True)
            continue
        if idx not in _bloomed:              
            _bloomed.add(idx)
            for _ in range(7):
                spawn_spark(t, cx + random.uniform(-4, 4), cy + random.uniform(-2, 2))
        rows, accent_chars = SPRITES[f["kind"]]
        top = cy - len(rows) // 2
        left = cx - len(rows[0]) // 2
        pulse = math.sin(t * 1.6 + f["phase"]) > 0.2 
        for j, row in enumerate(rows):
            for i, ch in enumerate(row):
                if ch == " ":
                    continue
                x, y = left + i, top + j
                name = f["accent"] if ch in accent_chars else f["main"]
                base, bright = PAL[name]
             
                if f["kind"] != "fern" and math.sin(t * 2.2 - (x + y * 2) * 0.30) > 0.86:
                    put(g, x, y, ch, bright, True)
                else:
                    put(g, x, y, ch, base, pulse and f["kind"] != "fern")


def draw_wrap(g, t):
    paper_a = "▒" if UNICODE else ":"
    paper_b = "░" if UNICODE else "."
    for r in range(8):                    
        y = RIM + r
        hw = 17 - 2 * r
        for x in range(CX - hw, CX + hw + 1):
            if x == CX - hw:
                put(g, x, y, "\\", PAL["hot"][0], True)
            elif x == CX + hw:
                put(g, x, y, "/", PAL["hot"][0], True)
            elif r == 0:                 
                put(g, x, y, "~", PAL["hot"][1], True)
            elif r == 3:             
                put(g, x, y, "=", PAL["red"][0], True)
            else:                      
                band = ((x - CX + 40) // 4) % 2
                put(g, x, y, paper_a if band == 0 else paper_b,
                    218 if band == 0 else 225)

    # little hearts printed on the paper (they twinkle)
    heart = "♥" if UNICODE else "v"
    c = PAL["red"][1] if math.sin(t * 3) > 0 else PAL["red"][0]
    put(g, CX - 5, RIM + 5, heart, c, True)
    put(g, CX + 5, RIM + 5, heart, c, True)

    # --- bow ---------------------------------------------------------------------
    glow = PAL["hot"][1] if math.sin(t * 2.0) > 0.3 else PAL["hot"][0]
    bow = [r" .--.   .--. ",
           r"(    \O/    )",
           r" `--' | `--' "]
    for j, row in enumerate(bow):
        for i, ch in enumerate(row):
            x, y = CX - 6 + i, RIM + 2 + j
            if ch == "O":
                put(g, x, y, ch, PAL["red"][0], True)
            elif ch == "|":
                put(g, x, y, ch, 211, True)
            else:
                put(g, x, y, ch, glow, True)

    # ribbon tails swing gently
    sw = int(round(math.sin(t * 1.3)))
    put(g, CX - 2 + sw, RIM + 5, "/", glow, True)
    put(g, CX - 3 + 2 * sw, RIM + 6, "/", glow, True)
    put(g, CX + 2 + sw, RIM + 5, "\\", glow, True)
    put(g, CX + 3 + 2 * sw, RIM + 6, "\\", glow, True)


# --------------------------------------------------------------------------
#  Typewriter message
# --------------------------------------------------------------------------
MSG_PAL = [218, 217, 211, 213, 219, 225, 231, 225, 219, 213, 211, 217]


def draw_message(g, t):
    shown = int(max(0.0, t - TYPE_START) * TYPE_SPEED)
    done = shown >= len(MESSAGE)
    shown = min(shown, len(MESSAGE))
    y = H - 3
    x0 = CX - len(MESSAGE) // 2
    wave = int(t * 6)                       # colours ripple through the text
    for i in range(shown):
        ch = MESSAGE[i]
        if ch in "♡<3" and i >= len(MESSAGE) - 2:
            col = 196 if math.sin(t * 4) > 0 else 205      # beating heart
            put(g, x0 + i, y, ch, col, True)
        else:
            put(g, x0 + i, y, ch, MSG_PAL[(i + wave) % len(MSG_PAL)], True)
    # blinking cursor while typing (and a little after)
    if t >= TYPE_START and (not done or int(t * 2) % 2 == 0):
        if shown < len(MESSAGE) or int(t * 2) % 2 == 0:
            put(g, x0 + shown, y, "_", 231, True)
    # a dainty divider appears when the message is complete
    if done:
        div = "- - - ♥ - - -" if UNICODE else "- - - v - - -"
        put_text(g, CX - len(div) // 2, y + 1, div, 176)


# --------------------------------------------------------------------------
#  Frame assembly + output
# --------------------------------------------------------------------------
def render(t, dt):
    """Build one complete frame as a grid of (char, colour, bold)."""
    g = new_grid()
    update_particles(t, dt)
    draw_flowers(g, t)
    draw_wrap(g, t)
    draw_message(g, t)
    draw_particles(g, t)
    return g


def to_ansi(g, left, top):
    """Convert the grid into one string of ANSI escape codes (fast, flicker-free)."""
    parts = []
    for y, row in enumerate(g):
        parts.append(f"{ESC}[{top + y + 1};{left + 1}H")   # move cursor to row start
        cur = None
        for ch, col, bold in row:
            key = (col, bold)
            if key != cur:
                cur = key
                if col < 0:
                    parts.append(f"{ESC}[0;40m")
                else:
                    parts.append(f"{ESC}[0;{'1;' if bold else ''}40;38;5;{col}m")
            parts.append(ch)
        parts.append(f"{ESC}[0m")
    return "".join(parts)


def main():
    enable_ansi()
    out = sys.stdout
    out.write(ENTER)
    out.flush()
    try:
        start = last = time.perf_counter()
        last_size = None
        frame_time = 1.0 / FPS
        while True:
            now = time.perf_counter()
            t, dt = now - start, min(now - last, 0.1)
            last = now

            cols, rows = shutil.get_terminal_size((80, 24))
            if (cols, rows) != last_size:                  # window resized -> wipe screen
                out.write(CLEAR)
                last_size = (cols, rows)

            if cols < W or rows < H:
                msg = f"Please enlarge the window to {W}x{H} (now {cols}x{rows})"
                out.write(f"{ESC}[{max(1, rows // 2)};1H{ESC}[0;40;38;5;218m{msg[:cols]:<{cols}}")
            else:
                left, top = (cols - W) // 2, (rows - H) // 2
                out.write(to_ansi(render(t, dt), left, top))
            out.flush()

            # sleep just long enough to hold a steady frame rate
            spare = frame_time - (time.perf_counter() - now)
            if spare > 0:
                time.sleep(spare)
    except KeyboardInterrupt:
        pass
    finally:
        out.write(EXIT)
        out.flush()
        print("Take care! ♡" if UNICODE else "Take care! <3")


if __name__ == "__main__":
    main()