#!/usr/bin/env python3
"""
Spectral palette generator.

Single source of truth for the colorscheme. Edit the PALETTES dict below in
OKLCH (perceptually uniform), then run this script to regenerate every
downstream file:

  colors/spectral-dark.vim
  colors/spectral-light.vim
  ghostty/spectral-dark
  ghostty/spectral-light
  herdr/spectral.toml
  herdr-app/spectral-dark.json
  herdr-app/spectral-light.json
  herdr-app/icon.svg
  iterm2/Spectral Dark.itermcolors
  iterm2/Spectral Light.itermcolors
  mattermost/spectral-dark.json
  mattermost/spectral-light.json
  vscode/themes/spectral-dark.json
  vscode/themes/spectral-light.json
  vscode/icon.png
  tuicr/spectral-dark.toml, tuicr/spectral-dark.tmTheme
  tuicr/spectral-light.toml, tuicr/spectral-light.tmTheme
  screenshots/palette-dark.svg
  screenshots/palette-light.svg
  zed/themes/spectral.json
  autoload/lightline/colorscheme/spectral.vim

After regenerating, run iterm2/sync.py to push the iTerm2 presets to a
target plist.

Invariants for the generated output live in tools/test_palette.py:
  python3 -m unittest discover -s tools

OKLCH triples are (L, C, H):
  L  lightness, 0=black 1=white. Perceptually uniform.
  C  chroma, 0=gray; the sRGB gamut peaks around 0.3 in mid lightness, less
     near black or white. Out-of-gamut chroma is reduced by bisection (L and
     H are preserved; the color stays the same hue but desaturates as needed).
  H  hue in degrees: 0=pink/red, 30=orange, 90=yellow-green, 150=green,
     210=cyan, 270=blue, 330=magenta.
"""
from __future__ import annotations

import json
import math
import plistlib
import struct
import zlib
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

# Warm-tinted neutrals — yellow-orange hue at very low chroma so the bg/fg
# ramp echoes the amber signature without looking colored.
NEUTRAL_HUE = 85.0

PALETTES: dict[str, dict[str, tuple[float, float, float]]] = {
    "dark": {
        # Backgrounds — warm dark. Chroma stays low: real amber CRTs have
        # near-black off-pixels, the warmth comes from the lit phosphor, not
        # the field. Just enough tint to keep the neutrals from reading cool.
        "bg_chrome":    (0.10, 0.005, NEUTRAL_HUE),
        "bg":           (0.17, 0.006, NEUTRAL_HUE),
        "bg_highlight": (0.27, 0.008, NEUTRAL_HUE),
        "bg_selected":  (0.36, 0.012, NEUTRAL_HUE),
        # Foregrounds
        "fg_faint":     (0.46, 0.022, NEUTRAL_HUE),
        "fg_subtle":    (0.56, 0.026, NEUTRAL_HUE),
        "fg_muted":     (0.68, 0.030, NEUTRAL_HUE),
        "fg":           (0.86, 0.038, NEUTRAL_HUE),
        "fg_strong":    (0.93, 0.040, NEUTRAL_HUE),
        # Accents — a similar-lightness band centered ~0.78 so the wheel looks balanced.
        # Yellow/green sit slightly higher because the eye reads them dimmer
        # at equal L; pulling them down would make them feel muddy.
        "red":          (0.68, 0.22, 27),
        "orange":       (0.74, 0.20, 50),
        "yellow":       (0.88, 0.20, 98),
        "green":        (0.86, 0.22, 135),
        "cyan":         (0.80, 0.13, 195),
        "blue":         (0.72, 0.18, 255),
        "purple":       (0.70, 0.17, 320),
        # Constants
        "white":        (1.00, 0.00, 0),
        "black":        (0.00, 0.00, 0),
        # Signature — overrides Directory/netrwDir/rubySymbol
        "amber":        (0.80, 0.16, 75),
    },
    "light": {
        "bg_chrome":    (0.995, 0.010, NEUTRAL_HUE),
        "bg":           (0.985, 0.020, NEUTRAL_HUE),
        "bg_highlight": (0.94, 0.035, NEUTRAL_HUE),
        "bg_selected":  (0.89, 0.040, NEUTRAL_HUE),
        "fg_faint":     (0.50, 0.040, NEUTRAL_HUE),
        "fg_subtle":    (0.44, 0.040, NEUTRAL_HUE),
        "fg_muted":     (0.36, 0.035, NEUTRAL_HUE),
        "fg":           (0.26, 0.030, NEUTRAL_HUE),
        "fg_strong":    (0.18, 0.025, NEUTRAL_HUE),
        # Accents — a similar-lightness band ~0.53, each hue sitting at (or just under) its
        # sRGB chroma ceiling. Warm hues peak in chroma at high lightness, so
        # a dark orange has nowhere to go but brown; the band is lifted as far
        # as the contrast budget on cream paper allows, and no further.
        #
        # Orange sits at 38° rather than 50°: only 20° from amber, the two
        # collapsed into the same brown down here, where there is not enough
        # chroma to separate them by saturation alone.
        "red":          (0.50, 0.200, 27),
        "orange":       (0.56, 0.183, 38),
        # Yellow is the one hue a light theme cannot win. Its chroma peak sits
        # near L=0.85, where contrast on cream falls to ~1.5:1, so it stays a
        # dark gold. 88° rather than 95° reads gold instead of olive.
        "yellow":       (0.64, 0.131, 88),
        "green":        (0.52, 0.166, 142),
        "cyan":         (0.53, 0.091, 205),
        "blue":         (0.45, 0.148, 255),
        "purple":       (0.48, 0.233, 302),
        "white":        (1.00, 0.00, 0),
        "black":        (0.00, 0.00, 0),
        "amber":        (0.58, 0.124, 72),
    },
}


# Shared by the palette cards and the Vim screenshots.
#
# Designer fonts first — someone who installed one chose it deliberately — then
# the per-OS defaults, then the generic. Everything here is ~0.6em advance
# except Iosevka (0.5) and Consolas (0.55), which leave a little slack on the
# right rather than overflowing; layout uses the renderer's own metrics, so a
# substitution changes the typeface without breaking alignment.
MONO_STACK = (
    "'JetBrains Mono', 'JetBrainsMono Nerd Font', 'Fira Code', 'Cascadia Code', "
    "'IBM Plex Mono', 'Source Code Pro', 'Hack', 'Iosevka', ui-monospace, "
    "'SF Mono', SFMono-Regular, Menlo, Consolas, 'DejaVu Sans Mono', "
    "'Liberation Mono', monospace"
)


# --------------------------------------------------------------------------
# OKLCH → sRGB (Björn Ottosson, https://bottosson.github.io/posts/oklab/)
# --------------------------------------------------------------------------

def oklab_to_linear_srgb(L: float, a: float, b: float) -> tuple[float, float, float]:
    l_ = L + 0.3963377774 * a + 0.2158037573 * b
    m_ = L - 0.1055613458 * a - 0.0638541728 * b
    s_ = L - 0.0894841775 * a - 1.2914855480 * b
    l, m, s = l_ ** 3, m_ ** 3, s_ ** 3
    return (
        +4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
        -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
        -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s,
    )


def linear_to_srgb(c: float) -> float:
    return 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1 / 2.4)) - 0.055


def in_gamut(rgb_linear: tuple[float, float, float]) -> bool:
    return all(-1e-6 <= c <= 1 + 1e-6 for c in rgb_linear)


def oklch_to_rgb(L: float, C: float, H: float) -> tuple[int, int, int]:
    """OKLCH → 8-bit sRGB. Reduces chroma by bisection if out of gamut."""
    h_rad = math.radians(H)

    def at(c: float) -> tuple[float, float, float]:
        return oklab_to_linear_srgb(L, c * math.cos(h_rad), c * math.sin(h_rad))

    chroma = C
    if not in_gamut(at(chroma)):
        lo, hi = 0.0, C
        for _ in range(24):
            mid = (lo + hi) / 2
            if in_gamut(at(mid)):
                lo = mid
            else:
                hi = mid
        chroma = lo

    r, g, b = (max(0.0, min(1.0, c)) for c in at(chroma))
    return (
        round(linear_to_srgb(r) * 255),
        round(linear_to_srgb(g) * 255),
        round(linear_to_srgb(b) * 255),
    )


# --------------------------------------------------------------------------
# 256-color (xterm) cterm fallback — nearest neighbor in RGB
# --------------------------------------------------------------------------

def _xterm256_table() -> list[tuple[int, tuple[int, int, int]]]:
    table = []
    levels = [0, 95, 135, 175, 215, 255]
    for r in range(6):
        for g in range(6):
            for b in range(6):
                table.append((16 + 36 * r + 6 * g + b, (levels[r], levels[g], levels[b])))
    for i in range(24):
        v = 8 + 10 * i
        table.append((232 + i, (v, v, v)))
    return table


_XTERM256 = _xterm256_table()


def cterm_for(rgb: tuple[int, int, int]) -> int:
    r, g, b = rgb
    chroma = max(rgb) - min(rgb)
    # For saturated inputs, exclude the grayscale ramp — it often beats the
    # cube on naive RGB distance for darker hues but reads as gray in the
    # terminal, which is worse than any color match.
    pool = [e for e in _XTERM256 if e[0] < 232] if chroma > 25 else _XTERM256
    return min(pool, key=lambda e: (e[1][0]-r)**2 + (e[1][1]-g)**2 + (e[1][2]-b)**2)[0]


# --------------------------------------------------------------------------
# Resolve OKLCH spec → {slot: {gui: hex, cterm: int, rgb: (r,g,b)}}
# --------------------------------------------------------------------------

def _slot(rgb: tuple[int, int, int]) -> dict:
    return {
        "gui": f"{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}",
        "cterm": cterm_for(rgb),
        "rgb": rgb,
    }


def resolve(spec: dict) -> dict:
    out = {}
    for name, (L, C, H) in spec.items():
        out[name] = _slot(oklch_to_rgb(L, C, H))
    # The field behind the H1 block: an amber wash over the background, the
    # same recipe Mattermost uses for its tinted buttons, at a strength that
    # stays clear of the cursor line.
    out["amber_bg"] = _slot(_mix(out["bg"]["rgb"], out["amber"]["rgb"], 0.15))
    return out


# --------------------------------------------------------------------------
# Vim emitter
# --------------------------------------------------------------------------

VIM_PALETTE_KEYS = [
    "bg_chrome", "bg", "bg_highlight", "bg_selected",
    "fg_faint", "fg_subtle", "fg_muted", "fg_strong", "fg",
    "white",
    "red", "orange", "yellow", "green", "cyan", "blue", "purple",
    "black", "amber", "amber_bg",
]

VIM_DESC = {
    "dark":  "Amber CRT phosphor on near-black, with cool accents for balance.",
    "light": "Warm paper with burnt-amber signature and balanced accents.",
}


def emit_vim(variant: str, palette: dict) -> str:
    title = "Spectral " + ("Dark" if variant == "dark" else "Light")
    lines = [
        '" ===============================================================',
        f'" {title}',
        f'" {VIM_DESC[variant]}',
        '" Maintainer:   iain',
        '" License:      MIT',
        '" GENERATED FILE — edit tools/palette.py and regenerate.',
        '" ===============================================================',
        '',
        'hi clear',
        "if exists('syntax_on')",
        '  syntax reset',
        'endif',
        '',
        f'set background={variant}',
        f"let g:colors_name = 'spectral-{variant}'",
        '',
        f"let s:amber = {{'gui': '#{palette['amber']['gui']}', 'cterm': '{palette['amber']['cterm']}'}}",
        '',
        'call spectral#apply({',
    ]
    for k in VIM_PALETTE_KEYS:
        s = palette[k]
        key = f"'{k}':"
        lines.append(f"  \\ {key:<16}{{'gui': '#{s['gui']}', 'cterm': '{s['cterm']}'}},")
    lines.append('  \\ })')
    lines.append('')
    lines.append('" Amber accents: anchor the palette on a few high-frequency elements so')
    lines.append('" the signature color keeps its presence without dominating body text.')
    lines.append("let s:fg = 'guifg=' . s:amber.gui . ' ctermfg=' . s:amber.cterm")
    for group in ("Directory", "netrwDir", "netrwDirSlash", "netrwClassify", "rubySymbol"):
        lines.append(f"exe 'hi {group:<13} ' . s:fg")
    lines.append('')
    lines.append('" vim: set sw=2 ts=2 sts=2 et tw=80 ft=vim:')
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------
# lightline.vim emitter
# --------------------------------------------------------------------------

# Statusline palette, mapped to colorscheme slots. Each cell is [fg, bg];
# lightline#colorscheme#flatten() merges the [gui, cterm] primitives into the
# [guifg, guibg, ctermfg, ctermbg] form lightline expects. The mode block (the
# first cell of every *.left) carries the signature accent — amber in normal,
# the conventional green/red/purple for insert/replace/visual. Subkeys mirror
# the set lightline's bundled themes define; missing modes fall back to normal.
LIGHTLINE_SECTIONS: list[tuple[str, str, list[list[str]]]] = [
    ("normal",   "left",    [["bg", "amber"], ["fg_strong", "bg_selected"]]),
    ("normal",   "right",   [["fg_strong", "bg_selected"], ["fg_muted", "bg_highlight"]]),
    ("normal",   "middle",  [["fg_subtle", "bg_highlight"]]),
    ("normal",   "error",   [["bg", "red"]]),
    ("normal",   "warning", [["bg", "yellow"]]),
    ("inactive", "left",    [["fg_faint", "bg_highlight"], ["fg_faint", "bg"]]),
    ("inactive", "right",   [["fg_faint", "bg_highlight"], ["fg_faint", "bg"]]),
    ("inactive", "middle",  [["fg_faint", "bg"]]),
    ("insert",   "left",    [["bg", "green"], ["fg_strong", "bg_selected"]]),
    ("replace",  "left",    [["bg", "red"], ["fg_strong", "bg_selected"]]),
    ("visual",   "left",    [["bg", "purple"], ["fg_strong", "bg_selected"]]),
    ("tabline",  "left",    [["fg_muted", "bg_chrome"]]),
    ("tabline",  "tabsel",  [["fg_strong", "bg"]]),
    ("tabline",  "middle",  [["fg_faint", "bg_chrome"]]),
    ("tabline",  "right",   [["fg_muted", "bg_chrome"]]),
]


def emit_lightline(palettes: dict[str, dict]) -> str:
    # Slots referenced by the sections, in first-seen order.
    slots: list[str] = []
    for _, _, cells in LIGHTLINE_SECTIONS:
        for cell in cells:
            for slot in cell:
                if slot not in slots:
                    slots.append(slot)

    def primitives(variant: str) -> list[str]:
        return [
            f"  let s:{slot} = ['#{palettes[variant][slot]['gui']}', "
            f"{palettes[variant][slot]['cterm']}]"
            for slot in slots
        ]

    lines = [
        '" ===============================================================',
        '" Spectral — lightline.vim theme',
        '" Statusline palette matching the editor colorscheme. Branches on',
        '" &background, so `let g:lightline.colorscheme = \'spectral\'` tracks',
        '" whichever variant is active.',
        '" Maintainer:   iain',
        '" License:      MIT',
        '" GENERATED FILE — edit tools/palette.py and regenerate.',
        '" ===============================================================',
        '',
        "let s:p = {'normal': {}, 'inactive': {}, 'insert': {}, "
        "'replace': {}, 'visual': {}, 'tabline': {}}",
        '',
        "if &background ==# 'light'",
        *primitives("light"),
        'else',
        *primitives("dark"),
        'endif',
        '',
    ]
    for mode, sub, cells in LIGHTLINE_SECTIONS:
        rendered = ", ".join(
            "[" + ", ".join(f"s:{slot}" for slot in cell) + "]" for cell in cells
        )
        lines.append(f"let s:p.{mode}.{sub} = [ {rendered} ]")
    lines.append('')
    lines.append(
        "let g:lightline#colorscheme#spectral#palette = "
        "lightline#colorscheme#flatten(s:p)"
    )
    lines.append('')
    lines.append('" vim: set sw=2 ts=2 sts=2 et tw=80 ft=vim:')
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------
# Ghostty emitter
# --------------------------------------------------------------------------

# ANSI palette mapping for the terminal: indexes 0-7 standard, 8-15 bright.
# Terminal ANSI doesn't have a clean 1:1 with the colorscheme palette — it
# needs a blue (which the editor palette doesn't carry). Map deliberately:
GHOSTTY_ANSI = {
    "dark": {
        0: "bg_highlight", 1: "red",     2: "green",   3: "yellow",
        4: "blue",    5: "purple",  6: "cyan",    7: "fg",
        # Brights are the same hues, slightly lifted (we use the palette's
        # naturally lighter slots where possible; otherwise reuse the base).
        8: "fg_faint",
    },
    "light": {
        0: "fg_muted", 1: "red",     2: "green",   3: "yellow",
        4: "blue",    5: "purple",  6: "cyan",    7: "bg_selected",
        8: "fg_faint",
    },
}


def _bright(palette_oklch: dict, slot: str, variant: str) -> tuple[float, float, float]:
    """Derive a 'bright' version of an accent.

    On dark variants 'bright' means closer to white; on light variants it
    means closer to black (more emphatic on a light bg). Hue and chroma are
    preserved — only L moves.
    """
    L, C, H = palette_oklch[slot]
    delta = +0.07 if variant == "dark" else -0.10
    return max(0.0, min(1.0, L + delta)), C, H


def emit_ghostty(variant: str, palette: dict, palette_oklch: dict) -> str:
    title = "Spectral " + ("Dark" if variant == "dark" else "Light")
    cursor_text = palette["bg"]["gui"]
    lines = [
        f"# {title} — generated from tools/palette.py",
        "",
        f"background = {palette['bg']['gui']}",
        f"foreground = {palette['fg']['gui']}",
        "",
        f"cursor-color = {palette['amber']['gui']}",
        f"cursor-text = {cursor_text}",
        "",
        f"selection-background = {palette['bg_selected']['gui']}",
        f"selection-foreground = {palette['fg']['gui']}",
        "",
        "# ANSI palette",
    ]
    base_map = GHOSTTY_ANSI[variant]
    for i in range(8):
        slot = base_map[i]
        lines.append(f"palette = {i}=#{palette[slot]['gui']}")
    lines.append("")
    lines.append("# Bright")
    for i in range(8, 16):
        slot = base_map.get(i, base_map[i - 8])
        # Derive bright variant via _bright() on the OKLCH spec
        if i == 8:
            bright_rgb = oklch_to_rgb(*palette_oklch[slot])
        elif i == 15:
            bright_rgb = oklch_to_rgb(*palette_oklch["white"])
        else:
            bright_rgb = oklch_to_rgb(*_bright(palette_oklch, base_map[i - 8], variant))
        lines.append(f"palette = {i}=#{bright_rgb[0]:02X}{bright_rgb[1]:02X}{bright_rgb[2]:02X}")
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------
# iTerm2 .itermcolors emitter
# --------------------------------------------------------------------------

def _color_dict(rgb: tuple[int, int, int]) -> dict:
    return {
        "Alpha Component": 1.0,
        "Color Space": "sRGB",
        "Red Component":   rgb[0] / 255.0,
        "Green Component": rgb[1] / 255.0,
        "Blue Component":  rgb[2] / 255.0,
    }


def emit_itermcolors(variant: str, palette: dict, palette_oklch: dict) -> dict:
    base_map = GHOSTTY_ANSI[variant]
    out = {}
    for i in range(8):
        out[f"Ansi {i} Color"] = _color_dict(palette[base_map[i]]["rgb"])
    for i in range(8, 16):
        if i == 8:
            rgb = palette[base_map[8]]["rgb"]
        elif i == 15:
            rgb = palette["white"]["rgb"]
        else:
            rgb = oklch_to_rgb(*_bright(palette_oklch, base_map[i - 8], variant))
        out[f"Ansi {i} Color"] = _color_dict(rgb)

    out["Background Color"]    = _color_dict(palette["bg"]["rgb"])
    out["Foreground Color"]    = _color_dict(palette["fg"]["rgb"])
    out["Bold Color"]          = _color_dict(palette["fg_strong"]["rgb"])
    out["Link Color"]          = _color_dict(palette["cyan"]["rgb"])
    out["Selection Color"]     = _color_dict(palette["bg_selected"]["rgb"])
    out["Selected Text Color"] = _color_dict(palette["fg"]["rgb"])
    out["Cursor Color"]        = _color_dict(palette["amber"]["rgb"])
    out["Cursor Text Color"]   = _color_dict(palette["bg"]["rgb"])
    out["Cursor Guide Color"]  = _color_dict(palette["bg_highlight"]["rgb"])
    out["Badge Color"]         = _color_dict(palette["red"]["rgb"])
    return out


# --------------------------------------------------------------------------
# Mattermost custom theme emitter
# --------------------------------------------------------------------------

# Map Mattermost theme keys to palette slots. Order matches Mattermost's
# documented theme element order so the generated JSON is legible top-to-bottom.
MATTERMOST_KEYS: dict[str, dict[str, str]] = {
    "dark": {
        "sidebarBg":               "bg_chrome",
        "sidebarText":             "fg_muted",
        "sidebarUnreadText":       "fg_strong",
        "sidebarTextHoverBg":      "bg_highlight",
        "sidebarTextActiveBorder": "amber",
        "sidebarTextActiveColor":  "fg_strong",
        "sidebarHeaderBg":         "bg_chrome",
        "sidebarHeaderTextColor":  "amber",
        "sidebarTeamBarBg":        "bg_chrome",
        "onlineIndicator":         "green",
        "awayIndicator":           "yellow",
        "dndIndicator":            "red",
        "mentionBg":               "amber",
        "mentionColor":            "bg",
        "centerChannelBg":         "bg",
        "centerChannelColor":      "fg",
        "newMessageSeparator":     "red",
        "errorTextColor":          "red",
        "mentionHighlightLink":    "cyan",
        "linkColor":               "cyan",
        "buttonBg":                "amber",
        "buttonColor":             "bg",
    },
    "light": {
        "sidebarBg":               "bg_selected",
        "sidebarText":             "fg_muted",
        "sidebarUnreadText":       "fg_strong",
        "sidebarTextHoverBg":      "bg_highlight",
        "sidebarTextActiveBorder": "amber",
        "sidebarTextActiveColor":  "fg_strong",
        "sidebarHeaderBg":         "bg_selected",
        "sidebarHeaderTextColor":  "amber",
        "sidebarTeamBarBg":        "bg_selected",
        "onlineIndicator":         "green",
        "awayIndicator":           "yellow",
        "dndIndicator":            "red",
        "mentionBg":               "amber",
        "mentionColor":            "bg",
        "centerChannelBg":         "bg",
        "centerChannelColor":      "fg",
        "newMessageSeparator":     "red",
        "errorTextColor":          "red",
        "mentionHighlightLink":    "cyan",
        "linkColor":               "cyan",
        "buttonBg":                "amber",
        "buttonColor":             "bg",
    },
}

MATTERMOST_CODE_THEME = {"dark": "monokai", "light": "github"}


def _mix(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    """Linear mix in sRGB. t=0 returns a, t=1 returns b."""
    return tuple(round(a[i] * (1 - t) + b[i] * t) for i in range(3))  # type: ignore[return-value]


def emit_mattermost(variant: str, palette: dict) -> str:
    # mentionHighlightBg is a faint amber wash over the channel background —
    # subtle enough that quoted/highlighted text stays readable.
    highlight_rgb = _mix(palette["bg"]["rgb"], palette["amber"]["rgb"], 0.28)
    highlight_hex = f"#{highlight_rgb[0]:02X}{highlight_rgb[1]:02X}{highlight_rgb[2]:02X}"

    out: dict[str, str] = {"type": "custom"}
    for key, slot in MATTERMOST_KEYS[variant].items():
        out[key] = f"#{palette[slot]['gui']}"
        if key == "errorTextColor":
            out["mentionHighlightBg"] = highlight_hex
    out["codeTheme"] = MATTERMOST_CODE_THEME[variant]
    return json.dumps(out, indent=2) + "\n"


# --------------------------------------------------------------------------
# herdr emitter
# --------------------------------------------------------------------------

# herdr has no theme files, only color overrides in its config.toml, so this
# emits a [theme] block to paste in. The token names are Catppuccin's, which
# is where herdr's default theme comes from; the comments say what herdr
# paints with each. The neutral ramp reads the same way in both variants —
# fg_faint is the dimmest text on either — so one map serves both. Values take
# the same forms as the VS Code maps below.
HERDR_KEYS: dict[str, object] = {
    "accent":        "amber",      # active borders, mode badge, key hints
    "panel_bg":      "bg_chrome",  # tab bar, mode bar, overlays
    "sidebar_bg":    "reset",      # the terminal's own background
    "active_row_bg": "bg_chrome",  # active space, focused agent
    "selection_bg":  "bg_selected", # navigate-mode cursor row
    "surface0":      "bg_highlight", # tabs, code in release notes
    "surface1":      "bg_selected", # hover
    "surface_dim":   "bg_selected", # separators, scrollbar track
    # herdr writes agent titles and "· machine" in overlay0 on every row, so it
    # has to hold 3:1 on the focused row and the navigate cursor too, which
    # fg_subtle misses in the dark variant.
    "overlay0":      ("mix", "fg_subtle", "fg_muted", 0.55),  # muted text
    "overlay1":      "fg_muted",   # settings labels
    "subtext0":      "fg_muted",   # unfocused agent names
    "text":          "fg",
    "mauve":         "purple",     # branch names, resize mode
    "green":         "green",      # idle
    "yellow":        "yellow",     # working
    "red":           "red",        # blocked
    "blue":          "blue",       # finished notification
    "teal":          "cyan",       # done
    "peach":         "orange",     # interrupted
}

# herdr draws session titles in muted overlay0 on every row, focused or not, so
# the dark active row is bg_chrome, where they have the most contrast. Light has
# contrast to spare and takes an amber wash; herdr's light panel is nearly the
# cream of the 15% wash, so it takes more amber to stand off it.
HERDR_LIGHT_ACTIVE_ROW_MIX = 0.30


def emit_herdr(resolved: dict[str, dict]) -> str:
    lines = [
        "# Spectral for herdr, generated by tools/palette.py.",
        "# Paste into herdr's config.toml, replacing any [theme] section.",
        "",
        "[theme]",
        "auto_switch = true",
    ]
    for variant in ("dark", "light"):
        lines += ["", f"[theme.custom.{variant}]"]
        for key, slot in HERDR_KEYS.items():
            pal = resolved[variant]
            if slot == "reset":
                value = "reset"
            elif key == "active_row_bg" and variant == "light":
                value = f"#{_slot(_mix(pal['bg']['rgb'], pal['amber']['rgb'], HERDR_LIGHT_ACTIVE_ROW_MIX))['gui']}"
            else:
                value = _vsc(pal, slot)
            lines.append(f'{key} = "{value}"')
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------
# herdr desktop app emitter
# --------------------------------------------------------------------------

# The app's panel colors. It derives any that are left out from the terminal
# colors, but in neutral grays. Hover and selection are washes, as they're
# drawn on every kind of panel. Values take the same forms as the VS Code maps
# below.
HERDR_APP_COLORS: dict[str, object] = {
    "foreground":         "fg",
    "muted":              "fg_muted",
    "dim":                ("mix", "fg_subtle", "fg_muted", 0.55),
    "chrome":             "bg_chrome",     # sidebars, bars
    "canvas":             "bg_chrome",     # behind cards
    "surface":            "bg",
    "popover":            ("mix", "bg", "bg_highlight", 0.50),
    "raised":             "bg_highlight",
    "hover":              ("alpha", "fg", 0.06),
    "selected":           ("alpha", "fg", 0.12),
    "border":             ("alpha", "fg", 0.12),
    "input":              ("alpha", "fg", 0.20),  # a stronger border
    "ring":               "amber",         # keyboard focus
    "accent":             "amber",
    "accent_foreground":  "bg",
    "solid":              "amber",         # primary buttons
    "solid_foreground":   "bg",
    "working":            "yellow",
    "blocked":            "red",
    "done":               "cyan",
    "idle":               "fg_faint",
    "unknown":            "fg_faint",
}


def emit_herdr_app(variant: str, palette: dict, palette_oklch: dict) -> str:
    base_map = GHOSTTY_ANSI[variant]
    ansi = [_vsc(palette, base_map[i]) for i in range(9)]
    for i in range(1, 7):
        rgb = oklch_to_rgb(*_bright(palette_oklch, base_map[i], variant))
        ansi.append(f"#{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}")
    ansi.append(_vsc(palette, "white"))

    theme = {
        "background": _vsc(palette, "bg"),
        "foreground": _vsc(palette, "fg"),
        "selection": _vsc(palette, "bg_selected"),
        "cursor": _vsc(palette, "amber"),
        "ansi": ansi,
        "colors": {key: _vsc(palette, value) for key, value in HERDR_APP_COLORS.items()},
    }
    return json.dumps(theme, indent=2) + "\n"


# herdr's ram, from https://github.com/herdrdev/herdr/blob/master/assets/logo.svg
# (Apache-2.0).
HERDR_RAM = (
    "M2794 3710 c-129 -33 -299 -135 -359 -214 -21 -28 -26 -42 -21 -63 9 -38 154 -178 199 -192 "
    "32 -11 41 -9 104 23 171 86 354 70 475 -43 150 -138 150 -379 0 -511 -107 -95 -278 -94 -386 "
    "2 l-46 40 -11 -29 c-16 -40 -14 -122 4 -164 60 -144 264 -222 452 -174 360 92 559 494 430 "
    "868 -36 103 -81 173 -175 267 -71 72 -100 93 -180 132 -52 26 -127 54 -167 62 -96 21 -230 20 "
    "-319 -4z M2183 3695 c-116 -32 -221 -108 -273 -199 -17 -28 -30 -54 -30 -58 0 -4 20 1 45 12 "
    "66 28 220 68 294 76 64 7 65 7 137 83 40 41 71 77 69 79 -2 2 -21 8 -42 13 -55 12 -140 10 "
    "-200 -6z M2212 3388 c-159 -22 -390 -122 -559 -241 -299 -210 -585 -600 -609 -828 -12 -118 "
    "40 -251 125 -318 96 -76 178 -98 426 -116 110 -8 224 -21 254 -29 125 -34 230 -115 272 -211 "
    "11 -24 24 -81 30 -127 20 -170 65 -271 166 -374 34 -35 63 -65 63 -67 0 -1 -10 -27 -22 -57 "
    "-29 -76 -37 -259 -14 -350 42 -170 158 -318 311 -397 44 -23 98 -46 120 -52 22 -6 45 -14 51 "
    "-18 5 -5 15 -48 22 -96 6 -48 14 -92 17 -97 4 -6 415 -10 1131 -10 l1124 0 0 1584 0 1585 -55 "
    "-19 c-84 -29 -143 -68 -232 -154 l-83 -78 -54 49 c-111 102 -233 151 -391 160 -113 6 -199 "
    "-10 -298 -54 l-60 -27 -26 34 c-37 51 -120 134 -127 128 -3 -4 0 -34 7 -67 17 -89 7 -268 -21 "
    "-356 -103 -328 -377 -545 -688 -545 -161 0 -273 41 -373 137 -37 35 -66 75 -85 116 -79 173 "
    "-8 407 124 407 44 0 68 -14 117 -66 74 -78 167 -82 238 -9 60 62 72 147 33 231 -42 90 -120 "
    "130 -238 122 -50 -4 -85 -14 -131 -37 -89 -45 -122 -52 -176 -40 -92 20 -262 163 -302 253 "
    "-11 25 -21 45 -22 45 -1 -1 -30 -6 -65 -11z m-256 -505 c115 -88 129 -102 132 -131 2 -18 -2 "
    "-40 -9 -49 -7 -8 -69 -55 -138 -105 -103 -73 -130 -88 -151 -83 -35 8 -51 34 -48 74 3 31 12 "
    "42 83 92 44 31 80 61 82 66 1 4 -30 31 -69 58 -39 28 -77 56 -85 63 -18 19 -16 72 4 94 32 35 "
    "63 23 199 -79z m528 -88 c23 -24 28 -52 14 -82 l-13 -28 -141 -3 c-130 -2 -142 -1 -158 17 "
    "-23 26 -24 66 -1 91 16 18 32 20 151 20 105 0 136 -3 148 -15z "
).strip()


def emit_herdr_app_icon(palette: dict) -> str:
    # The tile fills 824 of the 1024 pixels, the margin macOS icons have. Like
    # macOS's own icons it's lit from above: gradients that end in the palette's
    # colors, and a thin light rim that is brightest along the top.
    tile_top = _vsc(palette, "bg_highlight")
    ram_top = _vsc(palette, ("mix", "amber", "fg_strong", 0.25))
    rim = _vsc(palette, "white")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" viewBox="0 0 1024 1024">
  <metadata>GENERATED FILE from tools/palette.py. The ram is herdr's logo, https://github.com/herdrdev/herdr, Apache-2.0, recolored.</metadata>
  <defs>
    <clipPath id="shape"><rect x="100" y="100" width="824" height="824" rx="215"/></clipPath>
    <linearGradient id="tile" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="{tile_top}"/>
      <stop offset="1" stop-color="{_vsc(palette, 'bg')}"/>
    </linearGradient>
    <linearGradient id="ram" gradientUnits="userSpaceOnUse" x1="0" y1="3700" x2="0" y2="1500">
      <stop offset="0" stop-color="{ram_top}"/>
      <stop offset="1" stop-color="{_vsc(palette, 'amber')}"/>
    </linearGradient>
    <linearGradient id="rim" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="{rim}" stop-opacity="0.38"/>
      <stop offset="0.35" stop-color="{rim}" stop-opacity="0.08"/>
      <stop offset="0.75" stop-color="{rim}" stop-opacity="0.08"/>
      <stop offset="1" stop-color="{rim}" stop-opacity="0.2"/>
    </linearGradient>
  </defs>
  <g clip-path="url(#shape)">
    <rect x="100" y="100" width="824" height="824" fill="url(#tile)"/>
    <g transform="translate(100 100) scale(0.8046875)">
      <path transform="translate(-164.5714 1032) scale(.2514286 -.2514286)" fill="url(#ram)" d="{HERDR_RAM}"/>
    </g>
  </g>
  <rect x="103.5" y="103.5" width="817" height="817" rx="211.5" fill="none" stroke="url(#rim)" stroke-width="7"/>
</svg>
"""


# --------------------------------------------------------------------------
# VS Code emitter
# --------------------------------------------------------------------------

# Values in the maps below are one of:
#   "slot"                     — the palette slot, opaque
#   ("alpha", "slot", a)       — the slot at alpha a (VS Code takes #RRGGBBAA)
#   ("mix", "a", "b", t)       — a blended t of the way toward b, opaque
#
# Blends exist because VS Code paints some states as a background wash over
# live text (find matches, diff lines) where a solid accent would swallow it.

def _vsc(palette: dict, value) -> str:
    if isinstance(value, str):
        return f"#{palette[value]['gui']}"
    kind = value[0]
    if kind == "alpha":
        _, slot, a = value
        return f"#{palette[slot]['gui']}{round(a * 255):02X}"
    if kind == "mix":
        _, a_slot, b_slot, t = value
        rgb = _mix(palette[a_slot]["rgb"], palette[b_slot]["rgb"], t)
        return f"#{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}"
    raise ValueError(f"unknown color spec: {value!r}")


# Workbench colors. Slots are semantic (bg is "the editor field", fg is "body
# text"), so one map serves both variants — the palette flips underneath it.
#
# The amber signature is placed the way it is in the vim theme and Mattermost:
# on the things the eye returns to constantly rather than on body text — the
# cursor, badges, the active tab's top edge, the breadcrumb leaf, and buttons.
VSCODE_UI: dict[str, object] = {
    # Base
    "focusBorder":                        "cyan",
    "foreground":                         "fg",
    "disabledForeground":                 "fg_faint",
    "descriptionForeground":              "fg_subtle",
    "errorForeground":                    "red",
    "widget.border":                      "bg_selected",
    "widget.shadow":                      ("alpha", "bg_chrome", 0.50),
    "selection.background":               "bg_selected",
    "icon.foreground":                    "fg_muted",
    "sash.hoverBorder":                   "amber",

    # Text (rendered markdown in hovers, walkthroughs, release notes)
    "textLink.foreground":                "blue",
    "textLink.activeForeground":          "amber",
    "textBlockQuote.background":          "bg_highlight",
    "textBlockQuote.border":              "fg_faint",
    "textCodeBlock.background":           "bg_highlight",
    "textPreformat.foreground":           "green",
    "textSeparator.foreground":           "fg_faint",

    # Buttons
    "button.background":                  "amber",
    "button.foreground":                  "bg",
    "button.hoverBackground":             ("mix", "amber", "fg_strong", 0.20),
    "button.secondaryBackground":         "bg_selected",
    "button.secondaryForeground":         "fg",
    "button.secondaryHoverBackground":    "fg_faint",
    "badge.background":                   "amber",
    "badge.foreground":                   "bg",
    "progressBar.background":             "amber",

    # Lists and trees
    "list.activeSelectionBackground":     "bg_selected",
    "list.activeSelectionForeground":     "fg_strong",
    "list.inactiveSelectionBackground":   "bg_highlight",
    "list.inactiveSelectionForeground":   "fg",
    "list.hoverBackground":               "bg_highlight",
    "list.hoverForeground":               "fg_strong",
    "list.focusBackground":               "bg_selected",
    "list.focusForeground":               "fg_strong",
    # Fuzzy-match highlight — the vim theme's amber lands on Directory, which
    # has no VS Code equivalent; the quick-open match is where a file list
    # picks up the signature instead.
    "list.highlightForeground":           "amber",
    "list.focusHighlightForeground":      "amber",
    "list.errorForeground":               "red",
    "list.warningForeground":             "yellow",
    "list.dropBackground":                "bg_selected",
    "listFilterWidget.background":        "bg_highlight",
    "listFilterWidget.outline":           "amber",
    "listFilterWidget.noMatchesOutline":  "red",
    "tree.indentGuidesStroke":            "fg_faint",
    "tree.inactiveIndentGuidesStroke":    "bg_selected",

    # Activity bar — the darkest neutral, so the leftmost rail anchors the
    # window (same reasoning as the Mattermost team rail).
    "activityBar.background":             "bg_chrome",
    "activityBar.foreground":             "fg_strong",
    # A step up from fg_faint: these icons are click targets, not chrome.
    "activityBar.inactiveForeground":     "fg_subtle",
    "activityBar.border":                 "bg_highlight",
    "activityBar.activeBorder":           "amber",
    "activityBarBadge.background":        "amber",
    "activityBarBadge.foreground":        "bg",

    # Side bar
    "sideBar.background":                 "bg_highlight",
    "sideBar.foreground":                 "fg_muted",
    "sideBar.border":                     "bg_selected",
    "sideBarTitle.foreground":            "fg_subtle",
    "sideBarSectionHeader.background":    "bg_selected",
    "sideBarSectionHeader.foreground":    "fg",
    "sideBarSectionHeader.border":        "bg_selected",

    # Editor groups and tabs
    "editorGroup.border":                 "bg_selected",
    "editorGroup.dropBackground":         ("alpha", "bg_selected", 0.60),
    "editorGroupHeader.tabsBackground":   "bg_chrome",
    "editorGroupHeader.tabsBorder":       "bg_highlight",
    "editorGroupHeader.noTabsBackground": "bg_chrome",
    "tab.activeBackground":               "bg",
    "tab.activeForeground":               "fg_strong",
    "tab.activeBorderTop":                "amber",
    "tab.inactiveBackground":             "bg_chrome",
    "tab.inactiveForeground":             "fg_muted",
    "tab.hoverBackground":                "bg_highlight",
    "tab.hoverForeground":                "fg",
    "tab.border":                         "bg_chrome",
    "tab.unfocusedActiveForeground":      "fg_muted",
    "tab.unfocusedInactiveForeground":    "fg_faint",
    "tab.lastPinnedBorder":               "bg_selected",

    # Editor
    "editor.background":                  "bg",
    "editor.foreground":                  "fg",
    "editorLineNumber.foreground":        "fg_faint",
    "editorLineNumber.activeForeground":  "fg_strong",
    "editorCursor.foreground":            "amber",
    "editorCursor.background":            "bg",
    "editor.selectionBackground":         "bg_selected",
    "editor.selectionHighlightBackground": ("alpha", "bg_selected", 0.60),
    "editor.inactiveSelectionBackground": "bg_highlight",
    "editor.wordHighlightBackground":     ("alpha", "bg_selected", 0.70),
    "editor.wordHighlightStrongBackground": "bg_selected",
    "editor.lineHighlightBackground":     "bg_highlight",
    "editor.rangeHighlightBackground":    "bg_highlight",
    "editor.hoverHighlightBackground":    "bg_selected",
    # Search: yellow for the field of matches, orange for the one you are on —
    # mirrors Search/IncSearch in the vim theme, washed so text stays legible.
    "editor.findMatchBackground":         ("mix", "bg", "orange", 0.42),
    "editor.findMatchHighlightBackground": ("mix", "bg", "yellow", 0.22),
    "editor.findRangeHighlightBackground": "bg_highlight",
    "editorLink.activeForeground":        "blue",
    "editorWhitespace.foreground":        "fg_faint",
    "editorIndentGuide.background1":      "bg_selected",
    "editorIndentGuide.activeBackground1": "fg_faint",
    "editorRuler.foreground":             "bg_selected",
    "editorCodeLens.foreground":          "fg_faint",
    "editorInlayHint.foreground":         "fg_faint",
    "editorInlayHint.background":         "bg_highlight",
    "editorBracketMatch.background":      "bg_selected",
    "editorBracketMatch.border":          "yellow",
    "editorBracketHighlight.foreground1": "fg_muted",
    "editorBracketHighlight.foreground2": "purple",
    "editorBracketHighlight.foreground3": "cyan",
    "editorBracketHighlight.foreground4": "green",
    "editorBracketHighlight.foreground5": "orange",
    "editorBracketHighlight.foreground6": "amber",
    "editorBracketHighlight.unexpectedBracket.foreground": "red",

    # Diagnostics
    "editorError.foreground":             "red",
    "editorWarning.foreground":           "yellow",
    "editorInfo.foreground":              "cyan",
    "editorHint.foreground":              "purple",
    "problemsErrorIcon.foreground":       "red",
    "problemsWarningIcon.foreground":     "yellow",
    "problemsInfoIcon.foreground":        "cyan",

    # Gutter
    "editorGutter.background":            "bg",
    "editorGutter.addedBackground":       "green",
    "editorGutter.modifiedBackground":    "yellow",
    "editorGutter.deletedBackground":     "red",

    # Overview ruler
    "editorOverviewRuler.border":         "bg_highlight",
    "editorOverviewRuler.findMatchForeground":  "yellow",
    "editorOverviewRuler.errorForeground":      "red",
    "editorOverviewRuler.warningForeground":    "yellow",
    "editorOverviewRuler.infoForeground":       "cyan",
    "editorOverviewRuler.addedForeground":      "green",
    "editorOverviewRuler.modifiedForeground":   "yellow",
    "editorOverviewRuler.deletedForeground":    "red",
    "editorOverviewRuler.selectionHighlightForeground": "fg_faint",
    "editorOverviewRuler.wordHighlightForeground":      "fg_subtle",

    # Diff
    "diffEditor.insertedTextBackground":  ("mix", "bg", "green", 0.16),
    "diffEditor.removedTextBackground":   ("mix", "bg", "red", 0.16),
    "diffEditor.insertedLineBackground":  ("mix", "bg", "green", 0.10),
    "diffEditor.removedLineBackground":   ("mix", "bg", "red", 0.10),
    "diffEditor.border":                  "bg_selected",

    # Widgets
    "editorWidget.background":            "bg_highlight",
    "editorWidget.foreground":            "fg",
    "editorWidget.border":                "bg_selected",
    "editorWidget.resizeBorder":          "amber",
    "editorSuggestWidget.background":     "bg_highlight",
    "editorSuggestWidget.border":         "bg_selected",
    "editorSuggestWidget.foreground":     "fg",
    "editorSuggestWidget.highlightForeground":      "cyan",
    "editorSuggestWidget.focusHighlightForeground": "cyan",
    "editorSuggestWidget.selectedBackground":       "bg_selected",
    "editorSuggestWidget.selectedForeground":       "fg_strong",
    "editorHoverWidget.background":       "bg_highlight",
    "editorHoverWidget.foreground":       "fg",
    "editorHoverWidget.border":           "bg_selected",
    "editorGhostText.foreground":         "fg_faint",

    # Peek view
    "peekView.border":                    "cyan",
    "peekViewEditor.background":          "bg_highlight",
    "peekViewEditor.matchHighlightBackground": ("mix", "bg_highlight", "yellow", 0.28),
    "peekViewResult.background":          "bg_highlight",
    "peekViewResult.selectionBackground": "bg_selected",
    "peekViewResult.selectionForeground": "fg_strong",
    "peekViewResult.lineForeground":      "fg",
    "peekViewResult.fileForeground":      "fg_strong",
    "peekViewResult.matchHighlightBackground": ("mix", "bg_highlight", "yellow", 0.28),
    "peekViewTitle.background":           "bg_selected",
    "peekViewTitleLabel.foreground":      "fg_strong",
    "peekViewTitleDescription.foreground": "fg_subtle",

    # Panel and terminal
    "panel.background":                   "bg",
    "panel.border":                       "bg_selected",
    "panelTitle.activeForeground":        "fg_strong",
    "panelTitle.activeBorder":            "amber",
    "panelTitle.inactiveForeground":      "fg_faint",
    "panelSection.border":                "bg_selected",
    "terminal.background":                "bg",
    "terminal.foreground":                "fg",
    "terminal.selectionBackground":       "bg_selected",
    "terminalCursor.foreground":          "amber",
    "terminalCursor.background":          "bg",

    # Status bar
    "statusBar.background":               "bg_chrome",
    "statusBar.foreground":               "fg_subtle",
    "statusBar.border":                   "bg_highlight",
    "statusBar.noFolderBackground":       "bg_chrome",
    "statusBar.noFolderForeground":       "fg_faint",
    "statusBar.debuggingBackground":      "orange",
    "statusBar.debuggingForeground":      "bg",
    "statusBarItem.hoverBackground":      "bg_selected",
    "statusBarItem.activeBackground":     "bg_selected",
    "statusBarItem.remoteBackground":     "amber",
    "statusBarItem.remoteForeground":     "bg",
    "statusBarItem.errorBackground":      "red",
    "statusBarItem.errorForeground":      "bg",
    "statusBarItem.warningBackground":    "yellow",
    "statusBarItem.warningForeground":    "bg",
    "statusBarItem.prominentBackground":  "bg_selected",
    "statusBarItem.prominentForeground":  "fg_strong",

    # Title bar
    "titleBar.activeBackground":          "bg_chrome",
    "titleBar.activeForeground":          "fg_muted",
    "titleBar.inactiveBackground":        "bg_chrome",
    "titleBar.inactiveForeground":        "fg_faint",
    "titleBar.border":                    "bg_highlight",

    # Menus
    "menu.background":                    "bg_highlight",
    "menu.foreground":                    "fg",
    "menu.selectionBackground":           "bg_selected",
    "menu.selectionForeground":           "fg_strong",
    "menu.separatorBackground":           "bg_selected",
    "menu.border":                        "bg_selected",
    "menubar.selectionBackground":        "bg_selected",
    "menubar.selectionForeground":        "fg_strong",

    # Inputs
    "input.background":                   "bg_highlight",
    "input.foreground":                   "fg",
    "input.border":                       "bg_selected",
    "input.placeholderForeground":        "fg_subtle",
    "inputOption.activeBorder":           "amber",
    "inputOption.activeForeground":       "fg_strong",
    "inputOption.activeBackground":       ("alpha", "amber", 0.20),
    "inputValidation.errorBackground":    "bg_highlight",
    "inputValidation.errorForeground":    "red",
    "inputValidation.errorBorder":        "red",
    "inputValidation.warningBackground":  "bg_highlight",
    "inputValidation.warningForeground":  "yellow",
    "inputValidation.warningBorder":      "yellow",
    "inputValidation.infoBackground":     "bg_highlight",
    "inputValidation.infoForeground":     "cyan",
    "inputValidation.infoBorder":         "cyan",
    "dropdown.background":                "bg_highlight",
    "dropdown.listBackground":            "bg_highlight",
    "dropdown.foreground":                "fg",
    "dropdown.border":                    "bg_selected",

    # Scrollbars — translucent, they sit over live text.
    "scrollbar.shadow":                   ("alpha", "bg_chrome", 0.60),
    "scrollbarSlider.background":         ("alpha", "bg_selected", 0.60),
    "scrollbarSlider.hoverBackground":    ("alpha", "fg_faint", 0.60),
    "scrollbarSlider.activeBackground":   ("alpha", "fg_subtle", 0.70),
    "minimapSlider.background":           ("alpha", "bg_selected", 0.40),
    "minimapSlider.hoverBackground":      ("alpha", "bg_selected", 0.60),
    "minimapSlider.activeBackground":     ("alpha", "fg_faint", 0.60),
    "minimap.findMatchHighlight":         "yellow",
    "minimap.errorHighlight":             "red",
    "minimap.warningHighlight":           "yellow",

    # Git decorations
    "gitDecoration.addedResourceForeground":       "green",
    "gitDecoration.modifiedResourceForeground":    "yellow",
    "gitDecoration.deletedResourceForeground":     "red",
    "gitDecoration.untrackedResourceForeground":   "cyan",
    "gitDecoration.ignoredResourceForeground":     "fg_faint",
    "gitDecoration.conflictingResourceForeground": "orange",
    "gitDecoration.stageModifiedResourceForeground": "yellow",
    "gitDecoration.stageDeletedResourceForeground":  "red",
    "gitDecoration.submoduleResourceForeground":   "purple",

    # Notifications
    "notifications.background":           "bg_highlight",
    "notifications.foreground":           "fg",
    "notifications.border":               "bg_selected",
    "notificationCenterHeader.background": "bg_selected",
    "notificationCenterHeader.foreground": "fg_muted",
    "notificationLink.foreground":        "blue",
    "notificationsErrorIcon.foreground":  "red",
    "notificationsWarningIcon.foreground": "yellow",
    "notificationsInfoIcon.foreground":   "cyan",

    # Breadcrumbs — the leaf segment is the closest analogue to the vim
    # theme's amber Directory.
    "breadcrumb.background":              "bg",
    "breadcrumb.foreground":              "fg_faint",
    "breadcrumb.focusForeground":         "fg",
    "breadcrumb.activeSelectionForeground": "amber",
    "breadcrumbPicker.background":        "bg_highlight",

    # Quick input / command palette
    "quickInput.background":              "bg_highlight",
    "quickInput.foreground":              "fg",
    "quickInputTitle.background":         "bg_selected",
    "pickerGroup.border":                 "bg_selected",
    "pickerGroup.foreground":             "amber",
    "keybindingLabel.background":         "bg_selected",
    "keybindingLabel.foreground":         "fg",
    "keybindingLabel.border":             "bg_selected",
    "keybindingLabel.bottomBorder":       "bg_selected",

    # Debug
    "debugToolBar.background":            "bg_highlight",
    "debugToolBar.border":                "bg_selected",
    "debugIcon.breakpointForeground":     "red",
    "debugIcon.breakpointDisabledForeground": "fg_faint",
    "debugConsoleInputIcon.foreground":   "amber",
    "editor.stackFrameHighlightBackground":        ("mix", "bg", "yellow", 0.18),
    "editor.focusedStackFrameHighlightBackground": ("mix", "bg", "green", 0.18),

    # Testing
    "testing.iconFailed":                 "red",
    "testing.iconErrored":                "orange",
    "testing.iconPassed":                 "green",
    "testing.iconQueued":                 "yellow",
    "testing.iconSkipped":                "fg_faint",

    # Settings
    "settings.headerForeground":          "fg_strong",
    "settings.modifiedItemIndicator":     "amber",

    # Symbol icons (outline, suggest widget) — follow the syntax mapping so
    # the completion list reads the same way the buffer does.
    "symbolIcon.classForeground":            "cyan",
    "symbolIcon.interfaceForeground":        "cyan",
    "symbolIcon.structForeground":           "cyan",
    "symbolIcon.enumeratorForeground":       "cyan",
    "symbolIcon.moduleForeground":           "cyan",
    "symbolIcon.namespaceForeground":        "cyan",
    "symbolIcon.typeParameterForeground":    "cyan",
    "symbolIcon.functionForeground":         "green",
    "symbolIcon.methodForeground":           "green",
    "symbolIcon.constructorForeground":      "cyan",
    "symbolIcon.variableForeground":         "fg",
    "symbolIcon.propertyForeground":         "fg",
    "symbolIcon.fieldForeground":            "fg",
    "symbolIcon.constantForeground":         "purple",
    "symbolIcon.enumeratorMemberForeground": "purple",
    "symbolIcon.numberForeground":           "purple",
    "symbolIcon.booleanForeground":          "purple",
    "symbolIcon.keywordForeground":          "red",
    "symbolIcon.operatorForeground":         "red",
    "symbolIcon.stringForeground":           "yellow",
    "symbolIcon.snippetForeground":          "fg_muted",
}

# TextMate scopes, as (name, slot, font_style, [scopes]). Mirrors the group
# assignments in autoload/spectral.vim — the two must agree or a file looks
# different in vim and VS Code.
#
# One place where the vim theme is internally inconsistent and this map had to
# pick a side:
#   regexp — @string.regex is orange but the richer rubyRegexp* family paints
#     the body cyan with orange escapes and purple char classes. The Ruby
#     treatment wins because TextMate scopes are granular enough to express it.
VSCODE_TOKENS: list[tuple[str, str, str, list[str]]] = [
    ("Comment", "fg_faint", "italic", [
        "comment",
        "punctuation.definition.comment",
        "string.comment",
    ]),
    ("Keyword", "red", "", [
        "keyword",
        "keyword.control",
        "keyword.operator",
        "keyword.other",
        "storage",
        "storage.type",
        "storage.modifier",
        "meta.preprocessor",
        "punctuation.definition.keyword",
    ]),
    ("Tag", "red", "", [
        "entity.name.tag",
        "meta.tag.sgml",
    ]),
    ("String", "yellow", "", [
        "string",
        "string.quoted",
        "punctuation.definition.string",
        "meta.string",
    ]),
    # Ruby symbols carry the amber signature, as they do in the vim theme.
    ("Ruby symbol", "amber", "", [
        "constant.other.symbol",
    ]),
    ("Regular expression", "cyan", "", [
        "string.regexp",
        "punctuation.definition.string.regexp",
    ]),
    ("Regexp character class", "purple", "", [
        "constant.other.character-class.regexp",
        "constant.other.character-class.set.regexp",
    ]),
    ("Escape and special character", "orange", "", [
        "constant.character.escape",
        "constant.other.character-class.escape",
        "punctuation.definition.template-expression",
        "punctuation.section.embedded",
    ]),
    ("Function", "green", "", [
        "entity.name.function",
        "meta.function-call",
        "variable.function",
        "entity.name.method",
        "meta.function-call.generic",
    ]),
    ("Built-in function", "cyan", "", [
        "support.function",
        "support.macro",
    ]),
    ("Type", "cyan", "", [
        "entity.name.type",
        "entity.name.class",
        "entity.other.inherited-class",
        "support.type",
        "support.class",
        "storage.type.annotation",
    ]),
    # The container, not the type it holds — Billing:: against
    # InvoiceCalculator. Cyan was carrying both.
    ("Namespace", "blue", "", [
        "entity.name.namespace",
        "entity.name.scope-resolution",
    ]),
    ("Parameter", "orange", "", [
        "variable.parameter",
        "meta.parameter",
    ]),
    ("Built-in variable", "orange", "", [
        "variable.language",
        "variable.other.global",
        "variable.other.readwrite.instance",
        "variable.other.readwrite.class",
    ]),
    ("Decorator", "amber", "", [
        "meta.decorator",
        "entity.name.function.decorator",
        "punctuation.decorator",
    ]),
    ("Constant", "purple", "", [
        "constant",
        "constant.numeric",
        "constant.language",
        "constant.other",
        "support.constant",
        "variable.other.constant",
        "entity.name.constant",
    ]),
    ("Variable", "fg", "", [
        "variable",
        "variable.other",
        "meta.definition.variable",
    ]),
    ("Property", "fg", "", [
        "variable.other.property",
        "support.variable.property",
    ]),
    # The key in a key/value pair carries the amber signature, generalising
    # what Ruby symbols already did — they are hash keys most of the time.
    ("Key", "amber", "", [
        "support.type.property-name.json",
        "support.type.property-name.css",
        "entity.name.tag.yaml",
        "meta.object-literal.key",
    ]),
    # TOML keys are on nearly every line, so the table headers take the
    # signature instead.
    ("TOML key", "fg", "", [
        "support.type.property-name.toml",
    ]),
    ("TOML table", "amber", "", [
        "support.type.property-name.table.toml",
        "support.type.property-name.array.toml",
        "punctuation.definition.table.toml",
        "punctuation.definition.array.table.toml",
    ]),
    ("Attribute name", "green", "", [
        "entity.other.attribute-name",
    ]),
    ("CSS class", "cyan", "", [
        "entity.other.attribute-name.class.css",
        "entity.other.attribute-name.id.css",
    ]),
    ("Punctuation", "fg_muted", "", [
        "punctuation",
        "punctuation.separator",
        "punctuation.terminator",
        "punctuation.definition.tag",
        "meta.brace",
    ]),
    # Headings step down from the amber signature as they do in Vim. Token
    # colors cannot set a background, so H1 is underlined instead of inverted.
    ("Markdown heading 1", "amber", "bold underline", [
        "markup.heading.1",
        "markup.heading.setext.1",
    ]),
    ("Markdown heading 2", "amber", "bold", [
        "markup.heading.2",
        "markup.heading.setext.2",
    ]),
    ("Markdown heading 3", "amber",  "", ["markup.heading.3"]),
    ("Markdown heading 4", "orange", "", ["markup.heading.4"]),
    ("Markdown heading 5", "fg",     "bold", ["markup.heading.5"]),
    ("Markdown heading 6", "fg",     "bold", ["markup.heading.6"]),
    ("Markdown bold", "orange", "bold", ["markup.bold"]),
    ("Markdown italic", "purple", "italic", ["markup.italic"]),
    ("Markdown strikethrough", "fg_subtle", "strikethrough", [
        "markup.strikethrough",
    ]),
    ("Markdown code", "green", "", [
        "markup.inline.raw",
        "markup.fenced_code",
        "markup.raw",
    ]),
    # A link reads as it renders: the text is the link, and the address behind
    # it recedes with the brackets. An autolink is its own text, so the plain
    # markup.underline.link stays blue.
    ("Markdown link", "blue", "underline", [
        "markup.underline.link",
        "string.other.link",
    ]),
    ("Markdown link address", "fg_subtle", "", [
        "meta.link.inline markup.underline.link",
        "meta.link.reference.def markup.underline.link",
        "markup.underline.link.image",
        "constant.other.reference.link",
    ]),
    ("Markdown quote", "fg_faint", "italic", ["markup.quote"]),
    ("Markdown separator", "fg_subtle", "", [
        "meta.separator",
        "punctuation.definition.heading",
    ]),
    ("Diff inserted", "green", "", ["markup.inserted"]),
    ("Diff deleted", "red", "", ["markup.deleted"]),
    ("Diff changed", "yellow", "", ["markup.changed"]),
    ("Invalid", "red", "", ["invalid", "invalid.illegal"]),
    ("Deprecated", "fg_faint", "strikethrough", ["invalid.deprecated"]),
]

# LSP semantic tokens, mirroring the @lsp.type.* / @lsp.mod.* groups.
VSCODE_SEMANTIC: dict[str, tuple[str, str]] = {
    "class":                        ("cyan", ""),
    "interface":                    ("cyan", ""),
    "struct":                       ("cyan", ""),
    "enum":                         ("cyan", ""),
    "type":                         ("cyan", ""),
    "typeParameter":                ("cyan", ""),
    "namespace":                    ("blue", ""),
    "macro":                        ("cyan", ""),
    "decorator":                    ("amber", ""),
    "enumMember":                   ("purple", ""),
    "function":                     ("green", ""),
    "method":                       ("green", ""),
    "parameter":                    ("orange", ""),
    "property":                     ("fg", ""),
    "variable":                     ("fg", ""),
    "comment":                      ("fg_faint", "italic"),
    "keyword":                      ("red", ""),
    "operator":                     ("red", ""),
    "string":                       ("yellow", ""),
    "number":                       ("purple", ""),
    "*.readonly":                   ("purple", ""),
    "*.deprecated":                 ("fg_faint", "strikethrough"),
    "*.abstract":                   ("cyan", "italic"),
    "*.async":                      ("red", "italic"),
    "variable.defaultLibrary":      ("purple", ""),
    "function.defaultLibrary":      ("cyan", ""),
    "method.defaultLibrary":        ("cyan", ""),
    "variable.global":              ("orange", ""),
}

VSCODE_NAMES = {"dark": "Spectral Dark", "light": "Spectral Light"}


def _font_style(style: str) -> dict:
    # VS Code treats an absent fontStyle as "inherit" and "" as "reset to
    # plain"; emit "" so nothing leaks in from a base grammar.
    return {"fontStyle": style}


def emit_vscode(variant: str, palette: dict, palette_oklch: dict) -> str:
    colors = {key: _vsc(palette, value) for key, value in VSCODE_UI.items()}

    # Integrated terminal ANSI — same mapping and same "bright" derivation the
    # Ghostty and iTerm2 presets use, so a terminal inside VS Code matches one
    # outside it.
    ansi_names = [
        "Black", "Red", "Green", "Yellow", "Blue", "Magenta", "Cyan", "White",
    ]
    base_map = GHOSTTY_ANSI[variant]
    for i, name in enumerate(ansi_names):
        colors[f"terminal.ansi{name}"] = f"#{palette[base_map[i]]['gui']}"
    for i, name in enumerate(ansi_names):
        idx = i + 8
        if idx == 8:
            rgb = palette[base_map[8]]["rgb"]
        elif idx == 15:
            rgb = palette["white"]["rgb"]
        else:
            rgb = oklch_to_rgb(*_bright(palette_oklch, base_map[i], variant))
        colors[f"terminal.ansiBright{name}"] = f"#{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}"

    token_colors = [
        {
            "name": name,
            "scope": scopes,
            "settings": {
                "foreground": f"#{palette[slot]['gui']}",
                **_font_style(style),
            },
        }
        for name, slot, style, scopes in VSCODE_TOKENS
    ]

    semantic = {
        token: {
            "foreground": f"#{palette[slot]['gui']}",
            **_font_style(style),
        }
        for token, (slot, style) in VSCODE_SEMANTIC.items()
    }

    theme = {
        "$schema": "vscode://schemas/color-theme",
        "name": VSCODE_NAMES[variant],
        "type": variant,
        "semanticHighlighting": True,
        "colors": colors,
        "semanticTokenColors": semantic,
        "tokenColors": token_colors,
    }
    return json.dumps(theme, indent=2) + "\n"


# --------------------------------------------------------------------------
# tuicr emitter
# --------------------------------------------------------------------------

# tuicr's local theme keys, in the order its own example file lists them.
# Values use the VS Code specs, minus "alpha": tuicr takes #RRGGBB only. Amber
# sits where it does in VS Code and lightline — the focused border, cursor and
# mode block — plus "pending", the marker on files not yet reviewed, which
# tuicr also blends into the panel for search matches.
TUICR_UI: dict[str, object] = {
    "panel_bg":             "bg",
    "bg_highlight":         "bg_selected",
    "fg_primary":           "fg",
    "fg_secondary":         "fg_muted",
    "fg_dim":               "fg_faint",

    # The stronger of VS Code's two diff washes: in a terminal the line
    # background is most of what marks a changed line.
    "diff_add":             "green",
    "diff_add_bg":          ("mix", "bg", "green", 0.16),
    "diff_del":             "red",
    "diff_del_bg":          ("mix", "bg", "red", 0.16),
    "diff_context":         "fg",
    "diff_hunk_header":     "cyan",
    "expanded_context_fg":  "fg_faint",
    "syntax_add_bg":        ("mix", "bg", "green", 0.16),
    "syntax_del_bg":        ("mix", "bg", "red", 0.16),

    # Same meanings as VS Code's gutter.
    "file_added":           "green",
    "file_modified":        "yellow",
    "file_deleted":         "red",
    "file_renamed":         "purple",
    "reviewed":             "green",
    "pending":              "amber",

    "comment_note":         "cyan",
    "comment_suggestion":   "blue",
    "comment_issue":        "red",
    "comment_praise":       "green",

    "border_focused":       "amber",
    "border_unfocused":     "bg_selected",
    "status_bar_bg":        "bg_chrome",
    "cursor_color":         "amber",
    "cursor_line_bg":       "bg_highlight",
    "branch_name":          "purple",
    "help_indicator":       "fg_subtle",

    "message_info_fg":      "bg",
    "message_info_bg":      "cyan",
    "message_warning_fg":   "bg",
    "message_warning_bg":   "yellow",
    "message_error_fg":     "bg",
    "message_error_bg":     "red",
    "update_badge_fg":      "bg",
    "update_badge_bg":      "amber",
    "mode_fg":              "bg",
    "mode_bg":              "amber",
}


def emit_tuicr(variant: str, palette: dict) -> str:
    title = "Spectral " + ("Dark" if variant == "dark" else "Light")
    lines = [f"# {title} — generated from tools/palette.py", ""]
    for key, value in TUICR_UI.items():
        lines.append(f'{key} = "{_vsc(palette, value)}"')
    lines.append("")
    lines.append("# Resolved relative to this file.")
    lines.append(f'syntax_theme = "spectral-{variant}.tmTheme"')
    return "\n".join(lines) + "\n"


def emit_tmtheme(variant: str, palette: dict) -> bytes:
    """TextMate theme for tuicr's syntax highlighter (syntect).

    The token rules are VS Code's, scope for scope, so code in a tuicr diff is
    colored the way it is in the editor.
    """
    settings = [{
        "settings": {
            "background":    f"#{palette['bg']['gui']}",
            "foreground":    f"#{palette['fg']['gui']}",
            "caret":         f"#{palette['amber']['gui']}",
            "lineHighlight": f"#{palette['bg_highlight']['gui']}",
            "selection":     f"#{palette['bg_selected']['gui']}",
        },
    }]
    for name, slot, style, scopes in VSCODE_TOKENS:
        settings.append({
            "name": name,
            "scope": ", ".join(scopes),
            "settings": {"foreground": f"#{palette[slot]['gui']}", "fontStyle": style},
        })
    return plistlib.dumps({"name": VSCODE_NAMES[variant], "settings": settings})


# --------------------------------------------------------------------------
# Zed emitter
# --------------------------------------------------------------------------

# Zed writes every color as #RRGGBBAA, so the VS Code value specs carry over
# unchanged — plain slot, ("alpha", slot, a) or ("mix", a, b, t) — and only
# the opaque ones need the alpha spelled out.

def _zed(palette: dict, value) -> str:
    color = _vsc(palette, value)
    return color if len(color) == 9 else color + "FF"


# Workbench colors, in the order Zed's own themes list them. Slots are
# semantic, so one map serves both variants, and the placements follow the VS
# Code map wherever the two apps have the same surface.
#
# Keys Zed does not know are ignored, and keys the theme omits are derived
# from the ones it sets — so this covers the published v0.2.0 schema plus the
# version_control.* family that Zed's bundled themes have since added.
ZED_UI: dict[str, object] = {
    # Borders
    "border":                             "bg_selected",
    "border.variant":                     "bg_highlight",
    "border.focused":                     "cyan",
    "border.selected":                    ("mix", "bg", "cyan", 0.45),
    "border.transparent":                 ("alpha", "black", 0.0),
    "border.disabled":                    "bg_highlight",

    # Surfaces — the window frame is the darkest neutral, the way the activity
    # bar is in VS Code and the team rail is in Mattermost, so the editor sits
    # on it as the lightest field.
    "background":                         "bg_chrome",
    "elevated_surface.background":        "bg_highlight",
    "surface.background":                 "bg_highlight",

    # Elements — buttons, inputs, list rows
    "element.background":                 "bg_highlight",
    "element.hover":                      "bg_selected",
    "element.active":                     "bg_selected",
    "element.selected":                   "bg_selected",
    "element.disabled":                   "bg_highlight",
    "drop_target.background":             ("alpha", "bg_selected", 0.60),
    "ghost_element.background":           ("alpha", "black", 0.0),
    "ghost_element.hover":                "bg_highlight",
    "ghost_element.active":               "bg_selected",
    "ghost_element.selected":             "bg_selected",
    "ghost_element.disabled":             ("alpha", "black", 0.0),

    # Text and icons — the accent pair is the matched-character highlight in
    # the file finder and command palette, which is where VS Code's amber
    # lands too.
    "text":                               "fg",
    "text.muted":                         "fg_subtle",
    "text.placeholder":                   "fg_faint",
    "text.disabled":                      "fg_faint",
    "text.accent":                        "amber",
    "icon":                               "fg_muted",
    "icon.muted":                         "fg_subtle",
    "icon.disabled":                      "fg_faint",
    "icon.placeholder":                   "fg_faint",
    "icon.accent":                        "amber",

    # Chrome
    "status_bar.background":              "bg_chrome",
    "title_bar.background":               "bg_chrome",
    "title_bar.inactive_background":      "bg_chrome",
    "toolbar.background":                 "bg",
    "tab_bar.background":                 "bg_chrome",
    "tab.inactive_background":            "bg_chrome",
    "tab.active_background":              "bg",

    # Search — yellow for the field of matches, orange for the one you are on,
    # washed the way the vim theme's Search/IncSearch pair is.
    "search.match_background":            ("mix", "bg", "yellow", 0.22),
    "search.active_match_background":     ("mix", "bg", "orange", 0.42),

    # Panels and panes
    "panel.background":                   "bg_highlight",
    "panel.focused_border":               "cyan",
    "panel.indent_guide":                 "bg_selected",
    "panel.indent_guide_hover":           "fg_faint",
    "panel.indent_guide_active":          "fg_faint",
    "pane.focused_border":                "cyan",
    "pane_group.border":                  "bg_selected",

    # Scrollbar — translucent, it sits over live text.
    "scrollbar.thumb.background":         ("alpha", "bg_selected", 0.60),
    "scrollbar.thumb.hover_background":   ("alpha", "fg_faint", 0.60),
    "scrollbar.thumb.border":             ("alpha", "black", 0.0),
    "scrollbar.track.background":         ("alpha", "black", 0.0),
    "scrollbar.track.border":             "bg_highlight",

    # Editor
    "editor.foreground":                  "fg",
    "editor.background":                  "bg",
    "editor.gutter.background":           "bg",
    "editor.subheader.background":        "bg_highlight",
    "editor.active_line.background":      "bg_highlight",
    "editor.highlighted_line.background": "bg_selected",
    "editor.line_number":                 "fg_faint",
    "editor.active_line_number":          "fg_strong",
    "editor.hover_line_number":           "fg_subtle",
    "editor.invisible":                   "fg_faint",
    "editor.wrap_guide":                  "bg_selected",
    "editor.active_wrap_guide":           "fg_faint",
    "editor.indent_guide":                "bg_selected",
    "editor.indent_guide_active":         "fg_faint",
    "editor.document_highlight.read_background":    ("alpha", "bg_selected", 0.70),
    "editor.document_highlight.write_background":   "bg_selected",
    "editor.document_highlight.bracket_background": "bg_selected",

    # Terminal — the ANSI palette itself is derived below.
    "terminal.background":                "bg",
    "terminal.foreground":                "fg",
    "terminal.bright_foreground":         "fg_strong",
    "terminal.dim_foreground":            "fg_faint",
    "terminal.ansi.background":           "bg",

    # A hovered link is the active link, which is amber in VS Code too.
    "link_text.hover":                    "amber",

    # Version control — the git panel and the gutter.
    "version_control.added":              "green",
    "version_control.deleted":            "red",
    "version_control.modified":           "yellow",
    "version_control.renamed":            "blue",
    "version_control.conflict":           "orange",
    "version_control.ignored":            "fg_faint",
    "version_control.word_added":         ("mix", "bg", "green", 0.30),
    "version_control.word_deleted":       ("mix", "bg", "red", 0.30),
    "version_control.conflict_marker.ours":   ("mix", "bg", "green", 0.12),
    "version_control.conflict_marker.theirs": ("mix", "bg", "blue", 0.12),
}

# Status colors. Each one is a foreground plus a wash for the row it marks and
# a border for the block it outlines; spelling all three out per status would
# be forty lines of the same two blends.
ZED_STATUS: dict[str, str] = {
    "conflict":    "orange",
    "created":     "green",
    "deleted":     "red",
    "error":       "red",
    "hidden":      "fg_faint",
    "hint":        "purple",
    "ignored":     "fg_faint",
    "info":        "cyan",
    "modified":    "yellow",
    "predictive":  "fg_faint",
    "renamed":     "blue",
    "success":     "green",
    "unreachable": "fg_faint",
    "warning":     "yellow",
}

# Collaboration cursors. The first is your own — amber, as the cursor is in
# every other target — and its selection stays the neutral wash the vim theme
# uses for Visual rather than tinting live text amber.
ZED_PLAYERS = [
    "amber", "cyan", "green", "purple", "orange", "blue", "red", "yellow",
]

ZED_ACCENTS = [
    "amber", "red", "orange", "yellow", "green", "cyan", "blue", "purple",
]

# Syntax captures. Zed resolves a dotted capture against the longest prefix
# the theme defines, so @keyword.import lands on `keyword` and
# @punctuation.list_marker.markup on `punctuation.list_marker` without either
# being named here.
#
# Two places where this departs from the vim theme:
#   property — Zed's grammars use one capture for the key in a key/value pair
#     and for member access on an object, so it cannot be amber the way
#     Neovim 0.10's @property is without painting every obj.field amber too.
#     JSON keys have their own capture and keep the signature.
#   string.regex — cyan rather than orange, following the VS Code mapping;
#     Zed injects a regex grammar, so escapes stay orange inside the cyan body.
ZED_SYNTAX: dict[str, tuple[str, str]] = {
    "attribute":               ("amber",   ""),
    "boolean":                 ("purple",  ""),
    "comment":                 ("fg_faint", "italic"),
    "comment.doc":             ("fg_faint", "italic"),
    "constant":                ("purple",  ""),
    "constructor":             ("cyan",    ""),
    "diff.minus":              ("red",     ""),
    "diff.plus":               ("green",   ""),
    "embedded":                ("fg",      ""),
    "emphasis":                ("purple",  "italic"),
    "emphasis.strong":         ("orange",  "bold"),
    "enum":                    ("cyan",    ""),
    "function":                ("green",   ""),
    "function.builtin":        ("cyan",    ""),
    # Python's decorators, and the annotations and attributes that Rust, C#
    # and Java spell with the same sigil.
    "function.decorator":      ("amber",   ""),
    "hint":                    ("fg_faint", ""),
    "keyword":                 ("red",     ""),
    "label":                   ("red",     ""),
    # The link text is the link. Zed captures an autolink with the same
    # link_uri as the address behind a link, so autolinks recede with it.
    "link_text":               ("blue",    ""),
    "link_uri":                ("fg_subtle", ""),
    "namespace":               ("blue",    ""),
    "number":                  ("purple",  ""),
    "operator":                ("red",     ""),
    "predictive":              ("fg_faint", ""),
    "preproc":                 ("red",     ""),
    "primary":                 ("fg",      ""),
    "property":                ("fg",      ""),
    "property.json_key":       ("amber",   ""),
    "punctuation":             ("fg_muted", ""),
    "punctuation.bracket":     ("fg_muted", ""),
    "punctuation.delimiter":   ("fg_muted", ""),
    "punctuation.list_marker": ("fg_muted", ""),
    "punctuation.markup":      ("fg_faint", ""),
    "punctuation.special":     ("orange",  ""),
    "selector":                ("cyan",    ""),
    "selector.pseudo":         ("purple",  ""),
    "strikethrough":           ("fg_faint", ""),
    "string":                  ("yellow",  ""),
    "string.escape":           ("orange",  ""),
    "string.regex":            ("cyan",    ""),
    "string.special":          ("orange",  ""),
    # Ruby symbols, which are hash keys most of the time.
    "string.special.symbol":   ("amber",   ""),
    "tag":                     ("red",     ""),
    "text.literal":            ("green",   ""),
    # Zed has one capture for every heading level, so the vim theme's amber
    # steps collapse onto amber bold.
    "title":                   ("amber",   "bold"),
    "type":                    ("cyan",    ""),
    "variable":                ("fg",      ""),
    "variable.parameter":      ("orange",  ""),
    "variable.special":        ("orange",  ""),
    "variant":                 ("purple",  ""),
}

ZED_ANSI_NAMES = [
    "black", "red", "green", "yellow", "blue", "magenta", "cyan", "white",
]


def _zed_style(style: str) -> dict:
    # Zed carries weight and slant separately, and has no underline or
    # strikethrough — those groups make do with color alone.
    out: dict[str, object] = {}
    if "italic" in style:
        out["font_style"] = "italic"
    if "bold" in style:
        out["font_weight"] = 700
    return out


def emit_zed(resolved: dict[str, dict], specs: dict[str, dict]) -> str:
    themes = []
    for variant in ("dark", "light"):
        palette, spec = resolved[variant], specs[variant]
        style: dict[str, object] = {
            key: _zed(palette, value) for key, value in ZED_UI.items()
        }
        style["background.appearance"] = "opaque"

        for name, slot in ZED_STATUS.items():
            style[name] = _zed(palette, slot)
            style[f"{name}.background"] = _zed(palette, ("alpha", slot, 0.10))
            style[f"{name}.border"] = _zed(palette, ("mix", "bg", slot, 0.30))

        # ANSI — the same mapping and the same "bright" derivation the Ghostty
        # and iTerm2 presets use. Dim has no counterpart there: it is the base
        # color pulled toward the field, which is what dim means on a terminal
        # that has a field this warm.
        base_map = GHOSTTY_ANSI[variant]
        for i, name in enumerate(ZED_ANSI_NAMES):
            slot = base_map[i]
            style[f"terminal.ansi.{name}"] = _zed(palette, slot)
            if i == 0:
                bright = palette[base_map[8]]["rgb"]
            elif i == 7:
                bright = palette["white"]["rgb"]
            else:
                bright = oklch_to_rgb(*_bright(spec, slot, variant))
            style[f"terminal.ansi.bright_{name}"] = (
                f"#{bright[0]:02X}{bright[1]:02X}{bright[2]:02X}FF"
            )
            style[f"terminal.ansi.dim_{name}"] = _zed(
                palette, ("mix", slot, "bg", 0.40),
            )

        style["players"] = [
            {
                "cursor": _zed(palette, slot),
                "background": _zed(palette, slot),
                "selection": _zed(palette, "bg_selected" if i == 0
                                  else ("alpha", slot, 0.24)),
            }
            for i, slot in enumerate(ZED_PLAYERS)
        ]
        style["accents"] = [_zed(palette, slot) for slot in ZED_ACCENTS]
        style["syntax"] = {
            capture: {"color": _zed(palette, slot), **_zed_style(font_style)}
            for capture, (slot, font_style) in ZED_SYNTAX.items()
        }

        themes.append({
            "name": "Spectral " + ("Dark" if variant == "dark" else "Light"),
            "appearance": variant,
            "style": style,
        })

    family = {
        "$schema": "https://zed.dev/schema/themes/v0.2.0.json",
        "name": "Spectral",
        "author": "iain",
        "themes": themes,
    }
    return json.dumps(family, indent=2) + "\n"


# --------------------------------------------------------------------------
# Marketplace icon emitter
# --------------------------------------------------------------------------

# The icon is a miniature of the theme itself: chunky "code lines" in the
# accent colors with the amber block cursor closing the last line. Drawn from
# the dark palette, so changing a color here changes the listing artwork too.
#
# PNG is written by hand rather than via Pillow to keep the generator runnable
# with a bare python3 — the same reason CI can regenerate without installing
# anything.

ICON_SIZE = 256
ICON_CURSOR = "__cursor__"

# (indent, [(slot, width)]) in a 256-unit design space.
ICON_LINES: list[tuple[int, list[tuple[str, int]]]] = [
    (0,  [("red", 50), ("cyan", 64), ("fg_muted", 40)]),
    (26, [("green", 44), ("yellow", 58), ("purple", 26)]),
    (26, [("purple", 56), ("fg_muted", 34), ("green", 28)]),
    (0,  [("red", 46), ("yellow", 58), (ICON_CURSOR, 26)]),
]

ICON_PAD_L, ICON_TOP, ICON_LINE_H, ICON_BAR_H, ICON_GAP = 38, 62, 38, 15, 13


def _png(width: int, height: int, rows: list[bytearray]) -> bytes:
    """Minimal 8-bit RGBA PNG. Every scanline uses filter type 0."""
    def chunk(tag: bytes, data: bytes) -> bytes:
        body = tag + data
        return (struct.pack(">I", len(data)) + body
                + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + bytes(row) for row in rows)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )


def _rrect_sdf(px: float, py: float, x0: float, y0: float,
               x1: float, y1: float, r: float) -> float:
    """Signed distance to a rounded rectangle: negative inside, positive out."""
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    hw, hh = (x1 - x0) / 2, (y1 - y0) / 2
    qx, qy = abs(px - cx) - (hw - r), abs(py - cy) - (hh - r)
    return math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - r


def _coverage(distance: float) -> float:
    """One-pixel analytic antialiasing from a signed distance."""
    return min(1.0, max(0.0, 0.5 - distance))


def _over(dst: list[float], src: list[float], alpha: float) -> list[float]:
    return [dst[i] * (1 - alpha) + src[i] * alpha for i in range(3)]


def emit_icon(palette: dict, size: int = ICON_SIZE) -> bytes:
    unit = size / 256.0
    chan = lambda slot: [c / 255 for c in palette[slot]["rgb"]]
    bg, amber = chan("bg"), chan("amber")

    # Flatten the line layout into drawable bars, in design units.
    bars: list[tuple[list[float], float, float, float, float, float, bool]] = []
    for i, (indent, segments) in enumerate(ICON_LINES):
        x = ICON_PAD_L + indent
        y = ICON_TOP + i * ICON_LINE_H
        for slot, width in segments:
            if slot == ICON_CURSOR:
                # Taller than the text bars and squarer, so it reads as a
                # cursor rather than one more token.
                bars.append((amber, x, y - 6, x + width, y + ICON_BAR_H + 6, 4, True))
            else:
                bars.append((chan(slot), x, y, x + width, y + ICON_BAR_H, 5, False))
            x += width + ICON_GAP

    rows: list[bytearray] = []
    for py in range(size):
        row = bytearray()
        for px in range(size):
            fx, fy = px + 0.5, py + 0.5
            tile = _coverage(_rrect_sdf(
                fx, fy, 3 * unit, 3 * unit,
                size - 3 * unit, size - 3 * unit, 52 * unit,
            ))
            color = list(bg)
            # Scanlines — a hair of CRT texture, invisible as banding.
            if int(py / (2 * unit)) % 2 == 0:
                color = [c * 0.93 for c in color]
            for bar_color, x0, y0, x1, y1, radius, glows in bars:
                d = _rrect_sdf(fx, fy, x0 * unit, y0 * unit,
                               x1 * unit, y1 * unit, radius * unit)
                if glows and d > 0:
                    color = _over(color, amber, math.exp(-d / (15 * unit)) * 0.45)
                hit = _coverage(d)
                if hit > 0:
                    color = _over(color, bar_color, hit)
            row += bytes(int(max(0.0, min(1.0, c)) * 255 + 0.5) for c in color)
            row += bytes([int(tile * 255 + 0.5)])
        rows.append(row)

    return _png(size, size, rows)


# --------------------------------------------------------------------------
# Palette card emitter
# --------------------------------------------------------------------------

# A swatch card per variant, painted on that variant's own background — the
# accents read differently on cream than on near-black, so showing both on a
# neutral white would misrepresent each of them.
#
# The neutral ramp gets equal billing with the accents: the warm-tinted
# greys are the distinctive part of this palette and a table of hex codes
# hides that completely.

CARD_ACCENTS = ["amber", "red", "orange", "yellow", "green", "cyan", "blue", "purple"]
CARD_NEUTRALS = ["bg_chrome", "bg", "bg_highlight", "bg_selected", "fg_faint", "fg_subtle", "fg_muted", "fg", "fg_strong"]

CARD_FONT = MONO_STACK
CARD_CHIP_W, CARD_CHIP_H, CARD_GAP, CARD_PAD = 92, 56, 12, 28
CARD_TITLES = {"dark": "Spectral Dark", "light": "Spectral Light"}


def _card_row(palette: dict, slots: list[str], top: float, stroke: str) -> list[str]:
    out = []
    for i, slot in enumerate(slots):
        x = CARD_PAD + i * (CARD_CHIP_W + CARD_GAP)
        out.append(
            f'<rect x="{x}" y="{top}" width="{CARD_CHIP_W}" height="{CARD_CHIP_H}" '
            f'rx="6" fill="#{palette[slot]["gui"].lower()}" stroke="{stroke}"/>'
        )
        mid = x + CARD_CHIP_W / 2
        out.append(
            f'<text x="{mid:.0f}" y="{top + CARD_CHIP_H + 20:.0f}" text-anchor="middle" '
            f'font-size="11" fill="{{name}}">{slot}</text>'
        )
        out.append(
            f'<text x="{mid:.0f}" y="{top + CARD_CHIP_H + 35:.0f}" text-anchor="middle" '
            f'font-size="10" fill="{{hex}}">#{palette[slot]["gui"].upper()}</text>'
        )
    return out


def emit_palette_card(variant: str, palette: dict) -> str:
    hexes = {k: f"#{v['gui'].lower()}" for k, v in palette.items()}
    columns = max(len(CARD_ACCENTS), len(CARD_NEUTRALS))
    width = CARD_PAD * 2 + columns * CARD_CHIP_W + (columns - 1) * CARD_GAP
    # Neutrals sit clear of the accent hex labels, which run to top + 91.
    accents_top, neutrals_top = 86.0, 232.0
    height = neutrals_top + CARD_CHIP_H + 46

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height:.0f}" '
        f'viewBox="0 0 {width} {height:.0f}" font-family="{CARD_FONT}">',
        f'<rect width="{width}" height="{height:.0f}" rx="10" fill="{hexes["bg"]}" '
        f'stroke="{hexes["bg_selected"]}"/>',
        f'<text x="{CARD_PAD}" y="42" font-size="17" fill="{hexes["fg"]}">'
        f'{CARD_TITLES[variant]}</text>',
    ]
    for label, top in (("Accents", accents_top), ("Neutrals", neutrals_top)):
        parts.append(
            f'<text x="{CARD_PAD}" y="{top - 14:.0f}" font-size="10" '
            f'letter-spacing="1.5" fill="{hexes["fg_faint"]}">{label.upper()}</text>'
        )
    for slots, top in ((CARD_ACCENTS, accents_top), (CARD_NEUTRALS, neutrals_top)):
        for line in _card_row(palette, slots, top, hexes["bg_selected"]):
            parts.append(line.format(name=hexes["fg_muted"], hex=hexes["fg_subtle"]))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

ITERM_NAMES = {"dark": "Spectral Dark", "light": "Spectral Light"}


def main() -> None:
    resolved: dict[str, dict] = {}
    for variant, spec in PALETTES.items():
        palette = resolve(spec)
        resolved[variant] = palette

        # Vim
        (REPO / "colors" / f"spectral-{variant}.vim").write_text(emit_vim(variant, palette))

        # Ghostty
        (REPO / "ghostty" / f"spectral-{variant}").write_text(emit_ghostty(variant, palette, spec))

        # iTerm2
        with (REPO / "iterm2" / f"{ITERM_NAMES[variant]}.itermcolors").open("wb") as f:
            plistlib.dump(emit_itermcolors(variant, palette, spec), f)

        # Mattermost
        (REPO / "mattermost" / f"spectral-{variant}.json").write_text(emit_mattermost(variant, palette))

        # VS Code
        vscode = REPO / "vscode" / "themes"
        vscode.mkdir(parents=True, exist_ok=True)
        (vscode / f"spectral-{variant}.json").write_text(emit_vscode(variant, palette, spec))

        # tuicr
        tuicr = REPO / "tuicr"
        tuicr.mkdir(exist_ok=True)
        (tuicr / f"spectral-{variant}.toml").write_text(emit_tuicr(variant, palette))
        (tuicr / f"spectral-{variant}.tmTheme").write_bytes(emit_tmtheme(variant, palette))

        # herdr desktop app
        herdr_app = REPO / "herdr-app"
        herdr_app.mkdir(exist_ok=True)
        (herdr_app / f"spectral-{variant}.json").write_text(emit_herdr_app(variant, palette, spec))

        print(f"wrote {variant} variant")

        # Palette card for the README
        cards = REPO / "screenshots"
        cards.mkdir(exist_ok=True)
        (cards / f"palette-{variant}.svg").write_text(emit_palette_card(variant, palette))

    # Marketplace icon — drawn from the dark palette only.
    (REPO / "vscode" / "icon.png").write_bytes(emit_icon(resolved["dark"]))
    print("wrote vscode icon")

    # Zed — one theme family carrying both variants, as Zed's own themes do.
    zed = REPO / "zed" / "themes"
    zed.mkdir(parents=True, exist_ok=True)
    (zed / "spectral.json").write_text(emit_zed(resolved, PALETTES))
    print("wrote zed theme family")

    # herdr — one config block, switching between both variants.
    herdr = REPO / "herdr"
    herdr.mkdir(exist_ok=True)
    (herdr / "spectral.toml").write_text(emit_herdr(resolved))
    print("wrote herdr theme")

    # herdr app icon — drawn from the dark palette only.
    (REPO / "herdr-app" / "icon.svg").write_text(emit_herdr_app_icon(resolved["dark"]))
    print("wrote herdr app icon")

    # lightline — one theme that branches on &background across both variants.
    lightline = REPO / "autoload" / "lightline" / "colorscheme" / "spectral.vim"
    lightline.parent.mkdir(parents=True, exist_ok=True)
    lightline.write_text(emit_lightline(resolved))
    print("wrote lightline theme")


if __name__ == "__main__":
    main()
