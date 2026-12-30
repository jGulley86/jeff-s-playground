# Research: Slip Robotics visual theme (v1)

Date: 2026-12-30 (UTC). Owner: research.

**The website was not read. Nothing below describes sliprobotics.com.** Everything visual comes from the company deck, `/home/user/jeff-s-playground/Slip_Robotics_Overview_Sep26.pdf`, pages 1-6 (cited as "p1".."p6").

Labels: FACT = directly observable or returned by a tool. ASSUMPTION = estimated or proposed. UNCERTAIN = weak or unverified evidence. **All hex values are ASSUMPTION**: they were judged by eye from rendered pages, not sampled from pixels or read from the file. Expect them to be off by a few shades.

## 1. Palette

### 1a. Dark mode (matches the deck)

| Role | Hex | Where read | Label |
|---|---|---|---|
| Page background | `#13131F` | p2-p6, slide background (near-black navy) | ASSUMPTION (estimate) |
| Footer / deepest band | `#0B0A10` | p3-p6, bottom strip | ASSUMPTION |
| Surface / card | `#141414` | p5, numbered step cards (neutral near-black) | ASSUMPTION |
| Surface / card, alternate | `#03021A` | p2, timeline cards (very dark navy) | ASSUMPTION |
| Primary text | `#FFFFFF` | p1-p6, headings | ASSUMPTION |
| Secondary text | `#D0D0D8` | p4 body copy, p5 subheading (off-white / light grey) | ASSUMPTION |
| Brand accent | `#4A5DC9` | p1 top bar, headline underline and tagline; p2 timeline dots; p3 side rules; p4 dividers; p5 number tiles; p2-p6 pill labels | ASSUMPTION (the hex); FACT that one blue-violet accent is used in all these places |
| Button background | `#4A5DC9` | No button appears on p1-p6; taken from p5 solid number tiles | ASSUMPTION |
| Button text | `#FFFFFF` | p5, numerals on the accent tiles | ASSUMPTION |
| Link | `#8C9BEA` | Not in the deck. Proposed lighter tint of the accent | ASSUMPTION (proposal) |
| Border | `#3A3A44` | p5 card outline; p2 card outline (highlighted card uses the accent) | ASSUMPTION |

Contrast (computed from the estimates, so approximate): `#4A5DC9` on `#13131F` is about 3.2:1, below 4.5:1 for small text. Use it for bars, rules, borders and fills, and `#8C9BEA` (about 7:1) for links and small accent text. White on `#4A5DC9` is about 5.7:1.

### 1b. Light mode (not observed anywhere)

p1-p6 contain no light slide. These are proposals only.

| Role | Hex | Basis | Label |
|---|---|---|---|
| Page background | `#F5F5F8` | cool off-white | ASSUMPTION (proposal) |
| Surface / card | `#FFFFFF` | - | ASSUMPTION |
| Primary text | `#13131F` | reuses the deck background | ASSUMPTION |
| Secondary text | `#55556A` | muted navy-grey | ASSUMPTION |
| Brand accent / button bg / link | `#4A5DC9` | deck accent; about 5.7:1 on white | ASSUMPTION |
| Button text | `#FFFFFF` | - | ASSUMPTION |
| Border | `#DADAE3` | - | ASSUMPTION |

### 1c. Fit with the current dashboard (FACT)

Variables are in `/home/user/jeff-s-playground/workspace/ops-scoreboard/05-final/app/site/app.css`: `--bg`, `--surface`, `--surface-2`, `--text`, `--muted`, `--border`, `--link`, `--radius: 10px`, `--gap: 12px`, with dark mode under `prefers-color-scheme: dark`. It also defines status colours (green, yellow, red, nodata, notset, ungraded, fact, judgment).

ASSUMPTION (recommendation): leave the status colours alone, since they carry meaning. `--notset` (`#3b4a9e` light, `#a3b1ff` dark) is close to the brand blue, so check that "not set" does not read as a link or brand element.

## 2. Typography

Font names could not be read from the PDF: a text search for font entries returned no matches. The names below are visual identification only.

| Use | Family | Weights / treatment | Source | Label |
|---|---|---|---|---|
| Headings | Looks like Inter Tight (or Inter Display) | Bold/extra-bold, ALL CAPS, tight (slightly negative) letter-spacing | p1-p6 titles | Family: UNCERTAIN. Caps and heavy weight: FACT. Tight tracking: ASSUMPTION |
| Body and subheads | Looks like Instrument Sans | Regular for body; bold for card and column titles, in mixed case | p2-p6 | Family: UNCERTAIN. Weights and case: FACT (visual) |
| Section pill labels | Same sans as body | Regular, mixed case, accent colour | p2-p6 | FACT (visual) |
| Footer "CONFIDENTIAL" | A monospace face | Small caps-lock, grey | p2-p6 | FACT that it looks monospaced; family unknown |
| Nav | Not observable | A deck has no nav | - | UNCERTAIN |

The "SLIP ROBOTICS" wordmark is custom lettering. Do not imitate or copy it.

Suggested fallback stacks (ASSUMPTION; local fonts only, no downloads):

- Heading: `"Inter Tight", "Inter", "Helvetica Neue", "Segoe UI", Roboto, Arial, sans-serif` with `font-weight: 800; text-transform: uppercase; letter-spacing: -0.01em`
- Body: `"Instrument Sans", "Inter", system-ui, -apple-system, "Segoe UI", Roboto, sans-serif`
- Mono (small labels only): `ui-monospace, SFMono-Regular, Menlo, Consolas, monospace`

Note: the named brand fonts will render only if installed on the device; most phones will use the system fallback.

## 3. Shape and feel

- Dark throughout on p2-p6, with a thin full-width accent bar at the very top of every slide (p1-p6). Deck observation: FACT. That the website is also dark: UNCERTAIN.
- Cards are rounded, with a 1px muted outline and little or no shadow (p2, p5, p6). FACT (visual). About 10px radius on a 1000px-wide slide is ASSUMPTION, so the current `--radius: 10px` can stay.
- Outlined, fully rounded pill labels in the accent colour sit above each title (p2-p6). FACT. A button style is not observable; solid accent fill with white text and 8px radius is ASSUMPTION.
- Accent is used sparingly as structure: left rules beside text blocks (p3), horizontal dividers under numbers (p4), solid rounded-square number tiles (p5). FACT.
- Spacing is open, left-aligned, with large uppercase titles over small body text (p2-p6). FACT (visual).

## 4. Reachability

| Source | Result |
|---|---|
| https://www.sliprobotics.com | Not fetched: `getaddrinfo ENOTFOUND`. The tool said the host is likely outside this session's allowed network domains |
| https://sliprobotics.com | Not fetched: same error |
| Web search (one query) | No brand guide, palette or typeface for Slip Robotics |
| PDF p1-p6 | Read |

Not read: any website HTML, CSS, variables, theme-color, font declarations, radius or default light/dark setting. PDF pages after 6 were not read (per the handoff).

UNCERTAIN: the search summary said one directory lists "Google Font API" among the site's technologies and notes the homepage is JavaScript-rendered. It did not say clearly which page said which, and neither was verified. Candidates: https://builtwith.com/sliprobotics.com?NR=1 and https://www.roboticscenter.ai/institutions/companies/slip-robotics.

## Gap

The request was to match the website. This delivers a match to a company deck (filename suggests September 2026; marked CONFIDENTIAL on its pages), which may differ from the site, especially in light/dark default. To close it, someone must allow `sliprobotics.com` and `www.sliprobotics.com` in the session's network settings, or supply the site's CSS, a screenshot, or a brand guide.
