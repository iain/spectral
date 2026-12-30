# Spectral

A warm, high-contrast colorscheme with an amber-CRT signature, in dark and
light variants.

- **Spectral Dark:** amber phosphor on near-black
- **Spectral Light:** warm cream paper, same amber signature

Every target is generated from one palette definition, so the colors match
across your editor, your terminal, and everything else.

![Spectral Dark palette: accents and the warm neutral ramp](screenshots/palette-dark.svg)

![Spectral Light palette: accents and the warm neutral ramp](screenshots/palette-light.svg)

Ruby with Sorbet type signatures, Markdown headings, and YAML keys in amber:

| Dark | Light |
|------|-------|
| <a href="https://raw.githubusercontent.com/iain/spectral/main/screenshots/billing-dark.svg"><img src="screenshots/billing-dark.svg" width="390" alt="Spectral Dark rendering a Ruby file with Sorbet type signatures"></a> | <a href="https://raw.githubusercontent.com/iain/spectral/main/screenshots/billing-light.svg"><img src="screenshots/billing-light.svg" width="390" alt="Spectral Light rendering the same Ruby file"></a> |
| <a href="https://raw.githubusercontent.com/iain/spectral/main/screenshots/notes-dark.svg"><img src="screenshots/notes-dark.svg" width="390" alt="Spectral Dark rendering a Markdown file with headings and links"></a> | <a href="https://raw.githubusercontent.com/iain/spectral/main/screenshots/notes-light.svg"><img src="screenshots/notes-light.svg" width="390" alt="Spectral Light rendering the same Markdown file"></a> |
| <a href="https://raw.githubusercontent.com/iain/spectral/main/screenshots/deploy-dark.svg"><img src="screenshots/deploy-dark.svg" width="390" alt="Spectral Dark rendering a YAML file with keys in amber"></a> | <a href="https://raw.githubusercontent.com/iain/spectral/main/screenshots/deploy-light.svg"><img src="screenshots/deploy-light.svg" width="390" alt="Spectral Light rendering the same YAML file"></a> |

Click through for the full-size render. Python samples are in
[`screenshots/`](screenshots/).

## Where it runs

| Application  | What ships                                              |
|--------------|---------------------------------------------------------|
| Vim / Neovim | colorscheme, lightline theme, Sorbet syntax plugin      |
| VS Code      | extension: workbench, TextMate scopes, semantic tokens |
| Zed          | extension: one theme family with both variants         |
| Ghostty      | two themes, plus an install script                      |
| iTerm2       | two presets, plus a profile sync script                 |
| Mattermost   | two custom themes                                       |
| tuicr        | two themes, each with a TextMate syntax theme           |
| herdr        | a `[theme]` block carrying both variants                |
| herdr app    | two themes and an app icon                              |

## Vim and Neovim

With [vim-plug](https://github.com/junegunn/vim-plug):

```vim
Plug 'iain/spectral'
```

With Pathogen, clone into `~/.vim/bundle`. Manually, copy `colors/` into
`~/.vim/colors` (Vim) or `~/.config/nvim/colors` (Neovim). Then add to your
`.vimrc` or `init.vim`:

```vim
set termguicolors
colorscheme spectral        " picks the variant matching &background
```

`spectral-dark` and `spectral-light` force a variant. Requires Vim 7.4+ or
Neovim 0.5+, and a true-color terminal.

**Languages:** Ruby (including Sorbet), Python, JavaScript, TypeScript, Go,
HTML, CSS, Markdown, JSON, YAML, TOML, XML, and Vim script.

**Plugins:** GitGutter, Signify, fugitive, NERDTree, netrw, ALE, CoC, fzf,
CtrlP, Telescope, Startify, and vim-which-key.

**Neovim:** Treesitter (0.8+), covering both the legacy `@text.*` captures and
the `@markup.*` names Neovim 0.10 renamed them to; LSP diagnostics, references,
code lens, inlay hints and signature help (0.5+); semantic tokens (0.9+);
floating windows, WinBar and WinSeparator.

### Statusline

A matching [lightline.vim](https://github.com/itchyny/lightline.vim) theme
ships with the colorscheme. Once Spectral is on your runtimepath:

```vim
let g:lightline = { 'colorscheme': 'spectral' }
```

It follows `&background` once lightline reloads.

### Sorbet type signatures

`plugin/sorbet.vim` loads automatically for Ruby files and dims `sig` blocks,
`T::` types and `extend T::Sig`, so signatures recede behind the code they
annotate.

### Extra syntax

Three more files in `plugin/` add the syntax matches that the stock syntax
files lack:

- `plugin/go.vim` picks out the keys in Go composite literals
  (`User{Name: "x"}`), which Go's syntax file leaves as plain text.
- `plugin/comment_urls.vim` picks out URLs inside comments in every language,
  so they read as links.
- `plugin/markdown.vim` gives the `#` of a vim-polyglot H1 a group of its own,
  so it joins the amber field behind the heading; polyglot uses one group for
  the `#` at every level.

Under Treesitter, Neovim shows URLs in comments as links only when the
`comment` parser is installed. `queries/` extends Neovim's Markdown queries
with a capture for the address behind a link, so it can be dimmed while
autolinks stay blue; other colorschemes fall back to `@markup.link.url`.

Markdown is styled for both Vim's bundled syntax and vim-polyglot's.

## VS Code

`vscode/` is a self-contained extension covering the workbench, the integrated
terminal's ANSI palette, TextMate scopes, and LSP semantic tokens.

To use it without publishing, link it into your extensions directory and
reload:

```bash
ln -s "$PWD/vscode" ~/.vscode/extensions/spectral
```

To build a `.vsix`:

```bash
cd vscode && npx @vscode/vsce package
```

The mapping departs from the Vim theme in one place, where the Vim theme is
internally inconsistent: **regular expressions** follow the richer `rubyRegexp*`
treatment (cyan body, orange escapes, purple character classes), not the flat
orange of `@string.regex`.

Markdown H1 is amber, bold and underlined, without the amber field: token colors
cannot set a background.

Sorbet signatures are not dimmed, Go composite literal keys are not amber, and
URLs in comments are not marked as links. All three rely on the syntax matches
in `plugin/`, which have no TextMate scope to hook.

## Zed

`zed/` is an extension with `zed/themes/spectral.json`: one theme family
with both variants, so Zed's `system` mode switches between them:

```json
{
  "theme": {
    "mode": "system",
    "light": "Spectral Light",
    "dark": "Spectral Dark"
  }
}
```

To use it without publishing, either drop the theme file in Zed's themes
directory:

```bash
ln -s "$PWD/zed/themes/spectral.json" ~/.config/zed/themes/spectral.json
```

or install the whole directory from the extensions page with **Install Dev
Extension**, which is what publishing to Zed's extension store expects.

Four mappings depart from the Vim theme, all because Zed's captures are
coarser than Neovim's:

- **Keys** keep the amber signature only in JSON, which has a capture of its
  own (`property.json_key`). YAML and CSS share the generic `property`
  capture with member access on an object, so amber there would paint every
  `obj.field` amber too; they follow body text instead.
- **TOML table headers** are not amber: Zed captures the table name as the
  same `property` as every key.
- **Markdown headings** are all amber bold rather than stepping down: Zed
  captures every level as `title`.
- **Markdown autolinks** are dimmed rather than blue: Zed captures them as the
  same `link_uri` as the address behind a link.

If you would rather have the keys and take the member access with them, Zed's
`theme_overrides` flips that one capture without touching the theme file:

```json
{
  "theme_overrides": {
    "Spectral Dark":  { "syntax": { "property": { "color": "#F9AD26" } } },
    "Spectral Light": { "syntax": { "property": { "color": "#A76C01" } } }
  }
}
```

Ruby symbols and Python decorators carry the signature as they do everywhere
else. Regular expressions follow the VS Code reading:
Zed injects a regex grammar, so escapes stay orange inside the cyan body.
Sorbet signatures are not dimmed, for the same reason they are not in VS Code.

## Ghostty

`ghostty/spectral-dark` and `ghostty/spectral-light`. Run `ghostty/install.sh`
to symlink them into `${XDG_CONFIG_HOME:-~/.config}/ghostty/themes/`, then
reference them by name:

```
theme = dark:spectral-dark,light:spectral-light
```

Pass `--force` to replace existing files at the destination.

## iTerm2

`iterm2/Spectral Dark.itermcolors` and `iterm2/Spectral Light.itermcolors`.
Import via Settings → Profiles → Colors → Color Presets → Import.

To wire both variants into one profile so iTerm2's automatic dark/light
switching works:

```bash
iterm2/sync.py <path-to-com.googlecode.iterm2.plist> [profile-name]
```

The profile name defaults to `Default`. The script writes the dark preset to
the unsuffixed and `(Dark)` color keys, and the light preset to the `(Light)`
keys.

## Mattermost

`mattermost/spectral-dark.json` and `mattermost/spectral-light.json`. Open
Settings → Display → Theme → Custom Theme, expand "Copy/Paste Theme Colors",
and paste either file. Amber anchors mentions, buttons and the active-channel
border; the team rail is the darkest neutral.

## tuicr

`tuicr/spectral-dark.toml` and `tuicr/spectral-light.toml`, for the
[tuicr](https://tuicr.dev/) code review TUI. Each has a `.tmTheme` beside it
that colors code in diffs with the VS Code token rules. Put all four files in
`${XDG_CONFIG_HOME:-~/.config}/tuicr/themes/`, then in tuicr's `config.toml`:

```toml
theme_dark = "spectral-dark"
theme_light = "spectral-light"
```

Amber marks the focused border, the cursor, the mode block and files still
to review.

## herdr

[herdr](https://herdr.dev) has no theme files, only color overrides in its
`config.toml`, so `herdr/spectral.toml` is a `[theme]` block to paste into
`~/.config/herdr/config.toml` (`%APPDATA%\herdr\config.toml` on Windows),
replacing any `[theme]` section already there. It turns on `auto_switch` and
carries both variants, so herdr follows the terminal's light or dark
appearance.

Amber is the accent: active borders, the mode badge and key hints. The active
space and focused agent sit on `bg_chrome` in the dark variant, where herdr's muted
session titles read best, and on an amber wash in the light one. The
sidebar is left transparent so it shows the terminal's own background, which
is Spectral too if you use the Ghostty or iTerm2 presets. Agent states keep
herdr's meanings: yellow for working, red for blocked, cyan for done, green
for idle.

## herdr desktop app

`herdr-app/spectral-dark.json` and `herdr-app/spectral-light.json`, for the
[herdr desktop app](https://github.com/herdrdev/herdr-app). Put both in
`${XDG_CONFIG_HOME:-~/.config}/herdr-app/themes/`, then in `settings.json`
beside that folder:

```json
"theme": { "light": "spectral-light", "dark": "spectral-dark" }
```

Terminals match the Ghostty presets. Amber marks the accent, buttons and
keyboard focus, the sidebars sit on `bg_chrome`, and agents are yellow when
working, red when blocked, cyan when done and gray when idle.

`herdr-app/icon.svg` is herdr's logo in amber on the dark background, to use as
the app's icon. The logo is herdr's, under the Apache License 2.0.

## The palette

Each variant is defined in OKLCH: lightness 0–1, chroma, and hue in degrees.
The accents sit in a similar lightness band, so no hue jumps out as much
brighter than the rest, and the neutrals all share one warm hue at low chroma.

Amber is the signature, and it goes on whatever gives a language its texture:
the element you see constantly. Ruby symbols came first; the rest were picked
one language at a time.

| Language                   | Element                        |
|----------------------------|--------------------------------|
| Ruby                       | symbols                        |
| Python                     | decorators                     |
| YAML, JSON                 | keys                           |
| TOML                       | table headers                  |
| CSS                        | property names                 |
| JavaScript, TypeScript, Go | object and struct literal keys |
| Markdown, HTML             | headings                       |

Headings step down from the signature: H1 amber bold on a dim amber field, H2
amber bold, H3 amber, H4 orange, and deeper levels bold body text. TOML takes
its headers rather than its keys because a key starts nearly every line.

XML and Vim script have no amber yet: nothing in them is both frequent and
characteristic enough without swamping the file.

Links are blue and underlined wherever they appear, including URLs inside
comments. In a Markdown link that is the text, as it renders; the address
behind it is dimmed with the brackets.

### Neutrals

Neutrals are named for their role rather than their lightness, so a name means
the same in both variants. Both ramps run in the order below, from the chrome
towards the strongest text: lighter at each step in the dark variant, darker in
the light one. In the dark variant, each step from `bg` to `fg_subtle` is about
0.10 in OKLCH.

| Neutral        | Dark      | Light     | Role                                |
|----------------|-----------|-----------|-------------------------------------|
| `bg_chrome`    | `#040302` | `#FFFDFA` | Sidebars, tab bars, status bars     |
| `bg`           | `#110F0C` | `#FFFAEE` | The main background                 |
| `bg_highlight` | `#282622` | `#F6EAD1` | Cursor line, tabs, terminal black   |
| `bg_selected`  | `#403D36` | `#E7D9BD` | Selection, status line, separators  |
| `fg_faint`     | `#5E574A` | `#6E6249` | Comments, line numbers, inactive UI |
| `fg_subtle`    | `#7B7463` | `#5D5139` | Muted UI text, Vim's status line    |
| `fg_muted`     | `#A19784` | `#463C28` | Secondary text, punctuation         |
| `fg`           | `#DCD0B5` | `#2B2313` | Main text                           |
| `fg_strong`    | `#F4E6CA` | `#171105` | Emphasis                            |

### Spectral Dark

| Color             | OKLCH                | Hex       | Usage                          |
|-------------------|----------------------|-----------|--------------------------------|
| Amber (signature) | `0.80 / 0.16 / 75°`  | `#F9AD26` | Symbols, keys, headings        |
| Red               | `0.68 / 0.22 / 27°`  | `#FF544C` | Keywords, control flow         |
| Orange            | `0.74 / 0.20 / 50°`  | `#FF8432` | Parameters, special characters |
| Yellow            | `0.88 / 0.20 / 98°`  | `#F8D700` | Strings                        |
| Green             | `0.86 / 0.22 / 135°` | `#8DEF46` | Functions, methods             |
| Cyan              | `0.80 / 0.13 / 195°` | `#2AD7D7` | Types, built-in functions      |
| Blue              | `0.72 / 0.18 / 255°` | `#60A7FF` | Links, namespaces              |
| Purple            | `0.70 / 0.17 / 320°` | `#CC77DF` | Constants, numbers, booleans   |

Background `0.17 / 0.006 / 85°` → `#110F0C` · Foreground `0.86 / 0.038 / 85°` → `#DCD0B5`

### Spectral Light

| Color             | OKLCH                 | Hex       | Usage                          |
|-------------------|-----------------------|-----------|--------------------------------|
| Amber (signature) | `0.58 / 0.124 / 72°`  | `#A76C01` | Symbols, keys, headings        |
| Red               | `0.50 / 0.200 / 27°`  | `#BB0916` | Keywords, control flow         |
| Orange            | `0.56 / 0.183 / 38°`  | `#C83E01` | Parameters, special characters |
| Yellow            | `0.64 / 0.131 / 88°`  | `#AD8600` | Strings                        |
| Green             | `0.52 / 0.166 / 142°` | `#1A7F11` | Functions, methods             |
| Cyan              | `0.53 / 0.091 / 205°` | `#007A85` | Types, built-in functions      |
| Blue              | `0.45 / 0.148 / 255°` | `#0053A4` | Links, namespaces              |
| Purple            | `0.48 / 0.233 / 302°` | `#791DC7` | Constants, numbers, booleans   |

Background `0.985 / 0.020 / 85°` → `#FFFAEE` · Foreground `0.26 / 0.030 / 85°` → `#2B2313`

Where a requested chroma falls outside the sRGB gamut, the generator reduces it
by bisection, preserving L and H, so each hex is the closest representable
color. Some distinctions also depend on the editor: namespaces separate from
types only under Treesitter, LSP or semantic tokens, and fall back to cyan in
Vim's regex syntax.

## Working on the theme

Edit the `PALETTES` dict in `tools/palette.py` and run it to regenerate every
target in one pass:

```bash
python3 tools/palette.py
```

That writes `colors/spectral-*.vim`, `ghostty/spectral-*`,
`herdr/spectral.toml`, `herdr-app/spectral-*.json`, `herdr-app/icon.svg`,
`iterm2/*.itermcolors`, `mattermost/spectral-*.json`,
`vscode/themes/spectral-*.json`, `vscode/icon.png`,
`zed/themes/spectral.json`, `tuicr/spectral-*`, `screenshots/palette-*.svg`, and
`autoload/lightline/colorscheme/spectral.vim`. All of those are generated, so
don't hand-edit them. After regenerating the iTerm2 presets, run
`iterm2/sync.py <plist>` to push them into your own plist.

### Tests

```bash
python3 -m unittest discover -s tools
```

They check the generated output: valid hex everywhere, no TextMate scope
claimed by two entries, a contrast floor, and every key tuicr requires. CI runs them alongside a check
that the generated files match the palette.

### Screenshots

```bash
python3 tools/screenshots.py            # every sample, both variants
python3 tools/screenshots.py billing    # only samples matching a stem
```

Each file in `tools/samples/` is rendered through a real headless Vim and
written to `screenshots/`. The colors come from Vim's own `:TOhtml` rather than
from the palette, so a screenshot reports what the colorscheme actually
resolved each syntax group to.

This needs `vim` on `PATH`, and is not part of the CI drift check: `:TOhtml`
markup shifts between Vim versions, so regenerating on a different Vim produces
spurious diffs. Rerun it by hand when the palette changes. The `palette-*.svg`
cards come from `tools/palette.py` instead, need no Vim, and are drift-checked
like every other generated file.

## License

MIT
