#!/usr/bin/env python3
"""Invariants for the generated theme files.

These assert structural properties that a typo in the mapping tables would
break — valid hex everywhere, no scope defined twice, foregrounds that stay
distinguishable from their background. They deliberately do not assert
individual color assignments; that would only restate the mapping dicts.

Run: python3 -m unittest discover -s tools
"""
from __future__ import annotations

import json
import plistlib
import re
import struct
import tomllib
import unittest
import xml.etree.ElementTree as ET

import palette

HEX = re.compile(r"^#[0-9A-Fa-f]{6}([0-9A-Fa-f]{2})?$")

VARIANTS = ("dark", "light")


def resolved(variant: str) -> dict:
    return palette.resolve(palette.PALETTES[variant])


def _luminance(hex_color: str) -> float:
    """WCAG relative luminance. Alpha, if present, is ignored."""
    r, g, b = (int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
           for c in (r, g, b)]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(fg: str, bg: str) -> float:
    a, b = _luminance(fg), _luminance(bg)
    lo, hi = min(a, b), max(a, b)
    return (hi + 0.05) / (lo + 0.05)


class VSCodeTheme(unittest.TestCase):
    def theme(self, variant: str) -> dict:
        spec = palette.PALETTES[variant]
        return json.loads(palette.emit_vscode(variant, palette.resolve(spec), spec))

    def test_has_required_top_level_keys(self):
        for variant in VARIANTS:
            with self.subTest(variant=variant):
                theme = self.theme(variant)
                self.assertIn("name", theme)
                self.assertIn("colors", theme)
                self.assertIn("tokenColors", theme)
                self.assertEqual(theme["type"], variant)

    def test_every_color_is_valid_hex(self):
        for variant in VARIANTS:
            theme = self.theme(variant)
            for key, value in theme["colors"].items():
                with self.subTest(variant=variant, key=key):
                    self.assertRegex(value, HEX)
            for entry in theme["tokenColors"]:
                with self.subTest(variant=variant, token=entry["name"]):
                    self.assertRegex(entry["settings"]["foreground"], HEX)
            for token, settings in theme["semanticTokenColors"].items():
                with self.subTest(variant=variant, semantic=token):
                    self.assertRegex(settings["foreground"], HEX)

    def test_no_scope_is_defined_twice(self):
        # Two entries claiming the same scope is always a mistake: VS Code
        # applies the last one and the earlier assignment vanishes silently.
        theme = self.theme("dark")
        seen: dict[str, str] = {}
        for entry in theme["tokenColors"]:
            for scope in entry["scope"]:
                if scope in seen:
                    self.fail(
                        f"scope {scope!r} defined by both {seen[scope]!r} "
                        f"and {entry['name']!r}"
                    )
                seen[scope] = entry["name"]

    def test_token_colors_stay_legible_on_the_editor_background(self):
        # Not a WCAG gate — comments are dim on purpose. This is the floor
        # that catches a slot mapped so close to the background that the
        # token effectively disappears.
        for variant in VARIANTS:
            theme = self.theme(variant)
            bg = theme["colors"]["editor.background"]
            for entry in theme["tokenColors"]:
                fg = entry["settings"]["foreground"]
                with self.subTest(variant=variant, token=entry["name"]):
                    self.assertGreaterEqual(contrast(fg, bg), 2.0)

    def test_body_text_is_high_contrast(self):
        for variant in VARIANTS:
            with self.subTest(variant=variant):
                theme = self.theme(variant)
                ratio = contrast(
                    theme["colors"]["editor.foreground"],
                    theme["colors"]["editor.background"],
                )
                self.assertGreaterEqual(ratio, 7.0)


class ZedTheme(unittest.TestCase):
    # Zed takes #RRGGBBAA and nothing else — a six-digit color is dropped.
    HEX8 = re.compile(r"^#[0-9A-Fa-f]{8}$")

    def family(self) -> dict:
        return json.loads(palette.emit_zed(
            {v: resolved(v) for v in VARIANTS}, palette.PALETTES,
        ))

    def styles(self):
        for theme in self.family()["themes"]:
            yield theme["name"], theme["style"]

    def test_is_a_theme_family_with_both_variants(self):
        family = self.family()
        self.assertEqual(family["name"], "Spectral")
        self.assertIn("author", family)
        self.assertEqual(
            [(t["name"], t["appearance"]) for t in family["themes"]],
            [("Spectral Dark", "dark"), ("Spectral Light", "light")],
        )

    def test_every_color_is_valid_hex(self):
        for name, style in self.styles():
            for key, value in style.items():
                if key in ("players", "accents", "syntax"):
                    continue
                with self.subTest(theme=name, key=key):
                    # The one style value that is a keyword, not a color.
                    if key == "background.appearance":
                        self.assertEqual(value, "opaque")
                    else:
                        self.assertRegex(value, self.HEX8)
            for i, player in enumerate(style["players"]):
                for key, value in player.items():
                    with self.subTest(theme=name, player=i, key=key):
                        self.assertRegex(value, self.HEX8)
            for i, accent in enumerate(style["accents"]):
                with self.subTest(theme=name, accent=i):
                    self.assertRegex(accent, self.HEX8)
            for capture, settings in style["syntax"].items():
                with self.subTest(theme=name, capture=capture):
                    self.assertRegex(settings["color"], self.HEX8)

    def test_no_style_key_is_written_twice(self):
        # ZED_UI, the status triples and the terminal palette all land in one
        # flat dict, so an overlap between them would silently drop whichever
        # emitter ran first.
        status = {
            key
            for name in palette.ZED_STATUS
            for key in (name, f"{name}.background", f"{name}.border")
        }
        terminal = {
            f"terminal.ansi.{prefix}{name}"
            for name in palette.ZED_ANSI_NAMES
            for prefix in ("", "bright_", "dim_")
        }
        for a, b in ((palette.ZED_UI.keys(), status),
                     (palette.ZED_UI.keys(), terminal),
                     (status, terminal)):
            self.assertEqual(set(a) & set(b), set())

    def test_terminal_palette_is_complete(self):
        for name, style in self.styles():
            for ansi in palette.ZED_ANSI_NAMES:
                for prefix in ("", "bright_", "dim_"):
                    with self.subTest(theme=name, color=prefix + ansi):
                        self.assertIn(f"terminal.ansi.{prefix}{ansi}", style)

    def test_every_player_has_a_full_set_of_colors(self):
        for name, style in self.styles():
            self.assertEqual(len(style["players"]), 8)
            self.assertEqual(len(style["accents"]), 8)
            for i, player in enumerate(style["players"]):
                with self.subTest(theme=name, player=i):
                    self.assertEqual(
                        set(player), {"cursor", "background", "selection"},
                    )

    def test_syntax_colors_stay_legible_on_the_editor_background(self):
        for name, style in self.styles():
            bg = style["editor.background"]
            for capture, settings in style["syntax"].items():
                with self.subTest(theme=name, capture=capture):
                    self.assertGreaterEqual(
                        contrast(settings["color"][:7], bg[:7]), 2.0,
                    )


class TuicrTheme(unittest.TestCase):
    # Every key tuicr 0.27 refuses to load a local theme without
    # (require_local_theme_color in src/theme/mod.rs). It takes #RRGGBB only.
    REQUIRED = (
        "panel_bg", "pending", "bg_highlight", "fg_primary", "fg_secondary",
        "fg_dim", "diff_add", "diff_add_bg", "diff_del", "diff_del_bg",
        "diff_context", "diff_hunk_header", "expanded_context_fg",
        "syntax_add_bg", "syntax_del_bg", "file_added", "file_modified",
        "file_deleted", "file_renamed", "reviewed", "comment_note",
        "comment_suggestion", "comment_issue", "comment_praise",
        "border_focused", "border_unfocused", "status_bar_bg", "cursor_color",
        "cursor_line_bg", "branch_name", "help_indicator", "message_info_fg",
        "message_info_bg", "message_warning_fg", "message_warning_bg",
        "message_error_fg", "message_error_bg", "update_badge_fg",
        "update_badge_bg", "mode_fg", "mode_bg",
    )
    HEX6 = re.compile(r"^#[0-9A-Fa-f]{6}$")

    def theme(self, variant: str) -> dict:
        return tomllib.loads(palette.emit_tuicr(variant, resolved(variant)))

    def test_defines_every_key_tuicr_requires_as_rrggbb(self):
        for variant in VARIANTS:
            theme = self.theme(variant)
            for key in self.REQUIRED:
                with self.subTest(variant=variant, key=key):
                    self.assertRegex(theme.get(key, ""), self.HEX6)

    def test_writes_no_key_tuicr_would_warn_about_on_every_start(self):
        for variant in VARIANTS:
            with self.subTest(variant=variant):
                unknown = set(self.theme(variant)) - set(self.REQUIRED) - {"syntax_theme"}
                self.assertEqual(unknown, set())

    def test_text_stays_legible_on_what_it_is_drawn_over(self):
        # Pairs tuicr paints one on the other. Badges and the mode block get
        # the WCAG large-text floor; they're short labels, not reading text.
        pairs = {
            ("fg_primary", "panel_bg"): 7.0,
            ("diff_context", "syntax_add_bg"): 4.5,
            ("diff_context", "syntax_del_bg"): 4.5,
            ("diff_add", "diff_add_bg"): 3.0,
            ("diff_del", "diff_del_bg"): 3.0,
            ("message_info_fg", "message_info_bg"): 3.0,
            ("message_warning_fg", "message_warning_bg"): 3.0,
            ("message_error_fg", "message_error_bg"): 3.0,
            ("update_badge_fg", "update_badge_bg"): 3.0,
            ("mode_fg", "mode_bg"): 3.0,
        }
        for variant in VARIANTS:
            theme = self.theme(variant)
            for (fg, bg), floor in pairs.items():
                with self.subTest(variant=variant, fg=fg, bg=bg):
                    self.assertGreaterEqual(contrast(theme[fg], theme[bg]), floor)

    def test_highlights_syntax_with_its_own_textmate_theme(self):
        for variant in VARIANTS:
            with self.subTest(variant=variant):
                theme = self.theme(variant)
                self.assertEqual(theme["syntax_theme"], f"spectral-{variant}.tmTheme")
                tm = plistlib.loads(palette.emit_tmtheme(variant, resolved(variant)))
                base, *rules = tm["settings"]
                self.assertEqual(base["settings"]["background"], theme["panel_bg"])
                self.assertTrue(rules)
                for rule in rules:
                    fg = rule["settings"]["foreground"]
                    with self.subTest(variant=variant, rule=rule["name"]):
                        self.assertRegex(fg, self.HEX6)
                        self.assertGreaterEqual(contrast(fg, theme["panel_bg"]), 2.0)


class HerdrTheme(unittest.TestCase):
    # herdr's CustomThemeColors. Anything left out falls through to the
    # built-in catppuccin base, so the file has to set all of them.
    TOKENS = {
        "accent", "panel_bg", "sidebar_bg", "active_row_bg", "selection_bg",
        "surface0", "surface1", "surface_dim", "overlay0", "overlay1",
        "text", "subtext0", "mauve", "green", "yellow", "red", "blue",
        "teal", "peach",
    }

    def config(self) -> dict:
        return tomllib.loads(palette.emit_herdr({v: resolved(v) for v in VARIANTS}))

    def modes(self):
        for variant in VARIANTS:
            yield variant, self.config()["theme"]["custom"][variant]

    def test_switches_between_both_variants(self):
        # herdr only reads [theme.custom.dark] and [theme.custom.light] when
        # auto_switch is on.
        self.assertIs(self.config()["theme"]["auto_switch"], True)
        for variant, colors in self.modes():
            with self.subTest(variant=variant):
                self.assertEqual(set(colors), self.TOKENS)

    def test_every_color_is_valid_hex(self):
        for variant, colors in self.modes():
            for key, value in colors.items():
                with self.subTest(variant=variant, key=key):
                    # The sidebar deliberately shows the terminal through.
                    if key == "sidebar_bg":
                        self.assertEqual(value, "reset")
                    else:
                        self.assertRegex(value, HEX)

    def test_sidebar_rows_stay_distinct_and_legible(self):
        # The floors herdr's own tests hold every built-in theme to. The
        # sidebar is transparent, so the rows sit on the terminal's background.
        for variant, colors in self.modes():
            sidebar = f"#{resolved(variant)['bg']['gui']}"
            with self.subTest(variant=variant):
                self.assertNotEqual(colors["active_row_bg"], colors["selection_bg"])
                for row in ("active_row_bg", "selection_bg"):
                    self.assertGreaterEqual(contrast(colors[row], sidebar), 1.05)
                    self.assertGreaterEqual(contrast(colors["text"], colors[row]), 3.0)

    def test_the_light_focused_space_sits_on_an_amber_wash(self):
        # Some mix of the background toward amber, as behind a Vim H1.
        colors = dict(self.modes())["light"]
        pal = resolved("light")
        washes = {
            "#%02X%02X%02X" % palette._mix(pal["bg"]["rgb"], pal["amber"]["rgb"], t / 100)
            for t in range(5, 50)
        }
        self.assertIn(colors["active_row_bg"], washes)

    def test_text_on_selected_rows_stays_legible(self):
        # Names, titles, branches and "· machine" on the focused row and the
        # navigate cursor. Status colors get a lower floor: the state is also
        # carried by the icon's shape, and light yellow cannot reach 3:1.
        floors = {"text": 3.0, "subtext0": 3.0, "overlay0": 3.0, "mauve": 3.0}
        floors |= dict.fromkeys(["green", "yellow", "red", "teal", "peach"], 2.0)
        for variant, colors in self.modes():
            for row in ("active_row_bg", "selection_bg"):
                for key, floor in floors.items():
                    with self.subTest(variant=variant, row=row, key=key):
                        self.assertGreaterEqual(contrast(colors[key], colors[row]), floor)

    def test_the_dark_focused_space_is_on_the_chrome(self):
        # herdr draws session titles in muted overlay0 on every row; the
        # darkest neutral gives them the most contrast on the focused one.
        colors = dict(self.modes())["dark"]
        chrome = resolved("dark")["bg_chrome"]["gui"]
        self.assertEqual(colors["active_row_bg"], f"#{chrome}")

    def test_badges_on_the_accent_stay_legible(self):
        # herdr writes mode badges and overlay titles in panel_bg on the accent.
        for variant, colors in self.modes():
            with self.subTest(variant=variant):
                self.assertGreaterEqual(contrast(colors["panel_bg"], colors["accent"]), 3.0)


class HerdrAppTheme(unittest.TestCase):
    # The app refuses a theme with any other top-level key.
    KEYS = {"background", "foreground", "selection", "cursor", "ansi", "colors"}
    HEX6 = re.compile(r"^#[0-9A-Fa-f]{6}$")

    def themes(self):
        for variant in VARIANTS:
            spec = palette.PALETTES[variant]
            yield variant, json.loads(palette.emit_herdr_app(variant, palette.resolve(spec), spec))

    def test_has_the_shape_the_app_accepts(self):
        for variant, theme in self.themes():
            with self.subTest(variant=variant):
                self.assertEqual(set(theme), self.KEYS)
                self.assertEqual(len(theme["ansi"]), 16)
                for color in [theme["background"], theme["foreground"], theme["selection"],
                              theme["cursor"], *theme["ansi"]]:
                    self.assertRegex(color, self.HEX6)
                for color in theme["colors"].values():
                    self.assertRegex(color, HEX)

    def test_terminals_match_ghostty(self):
        for variant, theme in self.themes():
            spec = palette.PALETTES[variant]
            ghostty = palette.emit_ghostty(variant, palette.resolve(spec), spec)
            with self.subTest(variant=variant):
                self.assertEqual(theme["ansi"], re.findall(r"^palette = \d+=(#\w+)$", ghostty, re.M))
                self.assertIn(f"\nbackground = {theme['background'][1:]}\n", ghostty)
                self.assertIn(f"\nforeground = {theme['foreground'][1:]}\n", ghostty)

    def test_panel_text_stays_legible(self):
        for variant, theme in self.themes():
            colors = theme["colors"]
            for panel in ("chrome", "surface", "popover", "raised"):
                for text, floor in {"foreground": 7.0, "muted": 4.5, "dim": 3.0}.items():
                    with self.subTest(variant=variant, text=text, panel=panel):
                        self.assertGreaterEqual(contrast(colors[text], colors[panel]), floor)
            for fill in ("accent", "solid"):
                with self.subTest(variant=variant, fill=fill):
                    self.assertGreaterEqual(contrast(colors[f"{fill}_foreground"], colors[fill]), 3.0)


class HerdrAppIcon(unittest.TestCase):
    def test_draws_the_ram_in_amber_on_the_background(self):
        pal = resolved("dark")
        svg = "{http://www.w3.org/2000/svg}"
        icon = ET.fromstring(palette.emit_herdr_app_icon(pal))
        gradients = {f"url(#{g.get('id')})": g for g in icon.iter(f"{svg}linearGradient")}
        tile = icon.find(f"{svg}g/{svg}rect")
        ram = icon.find(f"{svg}g/{svg}g/{svg}path")
        # Both are lit from above, down to the palette's own color.
        for shape, slot in ((tile, "bg"), (ram, "amber")):
            with self.subTest(slot=slot):
                top, bottom = (stop.get("stop-color") for stop in gradients[shape.get("fill")])
                self.assertEqual(bottom, f"#{pal[slot]['gui']}")
                self.assertGreater(_luminance(top), _luminance(bottom))


class MarketplaceIcon(unittest.TestCase):
    def test_is_a_valid_256px_rgba_png(self):
        data = palette.emit_icon(resolved("dark"))
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(data[12:16], b"IHDR")
        width, height, depth, color_type = struct.unpack(">IIBB", data[16:26])
        self.assertEqual((width, height), (256, 256))
        self.assertEqual(depth, 8)
        self.assertEqual(color_type, 6)  # RGBA

    def test_icon_is_drawn_from_the_palette(self):
        # A static blob would survive a palette change; this must not.
        spec = dict(palette.PALETTES["dark"])
        spec["amber"] = (0.80, 0.16, 200)
        self.assertNotEqual(
            palette.emit_icon(resolved("dark")),
            palette.emit_icon(palette.resolve(spec)),
        )


class VimPunctuation(unittest.TestCase):
    def test_every_punctuation_group_matches_the_treesitter_captures(self):
        source = (palette.REPO / "autoload" / "spectral.vim").read_text()
        groups = ["Delimiter", "cssBraces", "javaScriptBraces", "typescriptBraces",
                  "jsonBraces", "@punctuation.delimiter", "@punctuation.bracket"]
        for group in groups:
            with self.subTest(group=group):
                self.assertRegex(source, rf"s:HL\('{re.escape(group)}', +s:fg_muted,")


class NeutralRamp(unittest.TestCase):
    def test_every_step_moves_from_the_chrome_towards_the_strongest_text(self):
        direction = {"dark": 1, "light": -1}
        for variant in VARIANTS:
            lightness = [palette.PALETTES[variant][slot][0] for slot in palette.CARD_NEUTRALS]
            for step, (before, after) in enumerate(zip(lightness, lightness[1:])):
                with self.subTest(variant=variant, step=step):
                    self.assertGreater((after - before) * direction[variant], 0)


class PaletteCard(unittest.TestCase):
    def test_every_slot_it_claims_is_drawn_and_labelled(self):
        for variant in VARIANTS:
            pal = resolved(variant)
            card = palette.emit_palette_card(variant, pal)
            for slot in palette.CARD_ACCENTS + palette.CARD_NEUTRALS:
                with self.subTest(variant=variant, slot=slot):
                    self.assertIn(f'fill="#{pal[slot]["gui"].lower()}"', card)
                    self.assertIn(f'#{pal[slot]["gui"].upper()}', card)

    def test_draws_one_swatch_per_slot(self):
        # Background rect plus one chip each; a dropped row would still emit
        # valid SVG, just a card that quietly understates the palette.
        expected = len(palette.CARD_ACCENTS) + len(palette.CARD_NEUTRALS) + 1
        for variant in VARIANTS:
            with self.subTest(variant=variant):
                card = palette.emit_palette_card(variant, resolved(variant))
                self.assertEqual(card.count("<rect"), expected)

    def test_every_neutral_is_on_the_card_and_fits(self):
        for variant in VARIANTS:
            with self.subTest(variant=variant):
                card = palette.emit_palette_card(variant, resolved(variant))
                width = int(re.search(r'<svg[^>]* width="(\d+)"', card)[1])
                neutrals = [slot for slot in palette.PALETTES[variant]
                            if slot.startswith(("bg", "fg"))]
                for slot in neutrals:
                    self.assertIn(f">{slot}</text>", card)
                swatches = re.findall(r'<rect x="(\d+)" y="[^"]+" width="(\d+)"', card)
                for x, chip_width in swatches:
                    self.assertLessEqual(int(x) + int(chip_width), width)


if __name__ == "__main__":
    unittest.main()
