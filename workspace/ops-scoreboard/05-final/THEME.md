# Theme: Slip Robotics deck palette

**This matches the company deck, not the website.** sliprobotics.com could not be reached when
the theme was made, so nothing here was compared with the site. Source: `Slip_Robotics_Overview_Sep26.pdf`,
pages 1-6. The deck is dark on every page, so the pages are dark whatever the viewer's
light/dark setting. There is no sourced light palette.

The values live in one place: the block between `theme-tokens:start` and `theme-tokens:end`
in `app/site/app.css`. `build_standalone.py` inlines that file into `scoreboard.html`;
`build_report.py` copies the block into `MORNING_REPORT.html`. After changing a colour, run both.

## Palette

"Sampled" means the most common exact pixel value in `pdftoppm` renders of the page (60 and
200 dpi). "Researcher" is the by-eye estimate in `01-research/01-research_theme_v1.md`.
"Builder" is a choice made for this page and is not a brand colour.

| Variable | Value | Role | Source | Researcher's estimate |
|---|---|---|---|---|
| `--bg` | `#13131D` | page background | sampled, slide background p2-p6 | `#13131F` |
| `--surface` | `#131313` | cards | sampled, step cards p5 | `#141414` |
| `--surface-2` | `#0A0A0F` | header band, bar tracks, pills, code | sampled, footer band p3-p6 | `#0B0A10` |
| `--text` | `#FFFFFF` | main text, headings | sampled, headings p1-p6 | `#FFFFFF` |
| `--muted` | `#CFD0D8` | labels, secondary text | sampled, body copy p4, subheading p5 | `#D0D0D8` |
| `--border` | `#434343` | card outlines, dividers | sampled, card outline p2 and p5 | `#3A3A44` |
| `--accent` | `#485CC7` | top bar, heading rule, nav underline, FACT tag fill | sampled, top bar, pills, number tiles p1-p6 | `#4A5DC9` |
| `--link` | `#8C9BEA` | "Source and how it is computed" toggles, focus ring | researcher proposal; not in the deck | `#8C9BEA` |
| `--green` / `-bg` | `#58C98F` / `#12301F` | on target | builder (unchanged from old dark mode) | - |
| `--yellow` / `-bg` | `#F0B84A` / `#38290A` | at risk | builder (unchanged) | - |
| `--red` / `-bg` | `#FF8A80` / `#3D1614` | off target, stale banner | builder (unchanged) | - |
| `--nodata` / `-bg` | `#A6A8B8` / `#24242E` | no data | builder | - |
| `--notset` / `-bg` | `#6FD3E6` / `#0E2F38` | target not set | builder; moved from periwinkle to cyan to stay clear of the brand blue | - |
| `--ungraded` / `-bg` | `#E3A4F0` / `#3A1D42` | not graded | builder; moved from violet to orchid for the same reason | - |
| `--fact` / `-bg` | `#FFFFFF` / `#485CC7` | FACT tag | white on the sampled accent, like the number tiles on p5 | - |
| `--judgment` / `-bg` | `#F0C27A` / `#33260E` | JUDGMENT tag | builder (unchanged) | - |
| print block | light values | paper only | builder; the pre-theme light values, not brand | - |

Also seen in the deck but not used: `#000018` (timeline cards p2), `#6B6C80` (footer
"CONFIDENTIAL" text p5; only 3.6:1 on the background, too faint for text here).

## Fonts

The deck's faces look like Inter Tight (headings) and Instrument Sans (body). The names could
not be read from the PDF, so this is a visual guess. They are listed first in local fallback
stacks and show only on a device that already has them; otherwise the system font is used.
Nothing is downloaded. Page title and section headings are heavy and upper-case as in the
deck; this is done in CSS, the words in the page are unchanged.

## Contrast

WCAG contrast ratio, text colour on the background it sits on. Minimum 4.5:1 for body text
and status labels, 3:1 for large headings. The "measured" column is from the rendered pages
(Chromium, every text element, opacity included); the rest are computed from the hex values.

| Text | On | Ratio | Used for | Measured in page |
|---|---|---|---|---|
| `#FFFFFF` | `#13131D` bg | 18.44 | section headings, text on the page | yes |
| `#FFFFFF` | `#131313` card | 18.58 | values, card text | yes |
| `#FFFFFF` | `#0A0A0F` header | 19.75 | page title | yes |
| `#FFFFFF` | `#3D1614` | 15.87 | stale banner body | yes |
| `#FFFFFF` | `#0E2F38` | 14.17 | "target not set" note body | yes |
| `#FFFFFF` | `#485CC7` | 5.78 | FACT tag | yes |
| `#CFD0D8` | `#13131D` | 12.00 | muted text on the page | yes |
| `#CFD0D8` | `#131313` | 12.09 | labels in cards | yes |
| `#CFD0D8` | `#0A0A0F` | 12.85 | nav links, snapshot line, pills | yes |
| `#8C9BEA` | `#131313` | 7.07 | toggles in cards | yes |
| `#8C9BEA` | `#13131D` / `#0A0A0F` | 7.02 / 7.52 | toggles elsewhere | computed |
| `#58C98F` | `#12301F` | 6.92 | green chip | yes |
| `#58C98F` | `#131313` | 8.99 | good trend text | computed |
| `#F0B84A` | `#38290A` | 7.83 | yellow chip, "untested query" pill | yes |
| `#FF8A80` | `#3D1614` | 6.95 | red chip, stale banner headline | yes |
| `#FF8A80` | `#131313` | 8.14 | bad trend text | computed |
| `#A6A8B8` | `#24242E` | 6.52 | no-data chip | yes |
| `#A6A8B8` | `#131313` | 7.89 | "no data" cells in the report | yes |
| `#6FD3E6` | `#0E2F38` | 8.19 | target-not-set chip and note label | yes |
| `#E3A4F0` | `#3A1D42` | 7.55 | not-graded chip | computed |
| `#F0C27A` | `#33260E` | 8.92 | JUDGMENT tag | yes |
| `#90929F` | `#21212A` | 5.13 | struck-through chips when the snapshot is stale (85% opacity) | yes |

Lowest text pair: 5.13. No text pair is under 4.5:1.

Not text, so not held to 4.5:1: the accent as a bar or rule (`#485CC7` on `#13131D` is 3.19),
and card outlines (`#434343` on `#13131D` is 1.86, the deck's own value). The accent is never
used as a text colour.

## DECISIONS

- Sampled the deck's pixels instead of using the by-eye estimates. Every estimate was within a
  few shades; the table shows both.
- Dark only on screen. The old light and dark blocks are replaced by one palette.
- Status colours: green, yellow and red kept. "Target not set" and "not graded" changed hue so
  neither looks like the brand blue or a link. Each status still has its own shape and word.
- FACT tag is white on the accent. JUDGMENT stays amber.
- Stale view: chip opacity raised from 0.6 to 0.85. At 0.6 the struck-through label measured
  3.2:1 on this background. The chips are still grey, dashed and struck through.
- Added a print block with plain dark-on-white values, because browsers do not print
  backgrounds and white text would disappear on paper. It is not a brand palette.
- Accent used sparingly as structure, as in the deck: a 4px bar across the top, a rule beside
  section headings, the nav hover underline, the report's lede rule.
- No logo, and the wordmark is not imitated.
- `index.html` and `app.js` were not changed.
