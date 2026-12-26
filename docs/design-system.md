# egeo Design System (v1.0)

`egeo` is a measurement tool, not a hype machine. Its visual language borrows from **Swiss editorial grids** and **precision lab instruments**: light paper surfaces, hairline rules, high-contrast ink, tabular numbers, and zero decorative gradients.

---

## Control Images (`.jpg`)

| Asset | File | Use |
| :--- | :--- | :--- |
| **Logo Mark** | [`assets/egeo-logo-mark.jpg`](../assets/egeo-logo-mark.jpg) · [SVG](../assets/egeo-logo-mark.svg) | Favicon, GitHub avatar, compact icons (≥ 16px) |
| **Logo Lockup** | [`assets/egeo-logo-lockup.jpg`](../assets/egeo-logo-lockup.jpg) · [SVG](../assets/egeo-logo-lockup.svg) | README header, docs navigation, pitch reports |
| **Design System Board** | [`assets/egeo-design-system.jpg`](../assets/egeo-design-system.jpg) | Visual reference for tokens, type, and components |
| **Social Preview (OG)** | [`assets/egeo-social-preview.jpg`](../assets/egeo-social-preview.jpg) | GitHub Social Preview & link unfurls |

![egeo Design System Control Board](../assets/egeo-design-system.jpg)

---

## 1. Logo Usage

The `egeo` mark represents a ranked product list shaped like an abstract lowercase **e**:
- **Top bar** — Signal Cobalt (`#2563EB`), elevated in width to show rank lift.
- **Verification dot** — Verified Green (`#15803D`), representing Fact-Guard verification.
- **Lower two bars** — Slate Ink (`#0F172A`), representing competing candidates.

### Rules
- **Clear space:** Maintain padding equal to at least **1× the height of a single bar** on all sides.
- **Minimum size:** `16×16px` for the mark (`egeo-logo-mark.svg`), `96px` wide for the lockup (`egeo-logo-lockup.svg`).
- **Backgrounds:** Use on Paper Canvas (`#F8FAFC`) or Pure White (`#FFFFFF`). On dark backgrounds, swap the two Slate Ink bars to `#F8FAFC`.
- **Do not:** Add drop shadows, gradients, outlines, rotation, or rearrange the bar colors.

![egeo Logo Lockup](../assets/egeo-logo-lockup.jpg)

---

## 2. Color Tokens

Matches the inline CSS custom properties used in `egeo/io/report.py`:

| Token | Hex | Tint / Surface | Role |
| :--- | :--- | :--- | :--- |
| `--color-accent` | `#2563EB` | `#EFF6FF` | Primary brand accent, active links, primary CTAs |
| `--color-ink` | `#0F172A` | — | Headings, primary body copy, ranking bars |
| `--color-muted` | `#64748B` | `#F1F5F9` | Metadata, table headers, secondary captions |
| `--color-canvas` | `#F8FAFC` | — | Page background (Paper Canvas) |
| `--color-surface` | `#FFFFFF` | — | Elevated cards, tables, modals |
| `--color-border` | `#E2E8F0` | — | 1px hairline borders and grid dividers |
| `--color-verified` | `#15803D` | `#DCFCE7` | Positive rank delta, Top-3 heatmap, Fact-Guard PASSED |
| `--color-caution` | `#A16207` | `#FEF9C3` | Mid-pack rank (#4–#6), warnings, review needed |
| `--color-flag` | `#B91C1C` | `#FEE2E2` | Rank drop, bottom heatmap, Fact-Guard FAILED, diff deletions |

```css
:root {
  --egeo-accent: #2563eb;
  --egeo-ink: #0f172a;
  --egeo-muted: #64748b;
  --egeo-canvas: #f8fafc;
  --egeo-surface: #ffffff;
  --egeo-border: #e2e8f0;
  --egeo-verified: #15803d;
  --egeo-verified-bg: #dcfce7;
  --egeo-caution: #a16207;
  --egeo-caution-bg: #fef9c3;
  --egeo-flag: #b91c1c;
  --egeo-flag-bg: #fee2e2;
}
```

---

## 3. Typography

- **UI & Headings:** `Inter`, `-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif`
- **Data, Code, Ranks & IDs:** `JetBrains Mono`, `ui-monospace, SFMono-Regular, Menlo, monospace`
- Always enable `font-variant-numeric: tabular-nums;` on rank columns, deltas (`+4.3`), percentages, and USD cost readouts so rows align vertically.

| Style | Font | Size / Weight | Line Height | Example |
| :--- | :--- | :--- | :--- | :--- |
| Display / H1 | Inter | `26–32px` / `700–800` | `1.2` | `Product Ranking Report` |
| Section H2 | Inter | `18px` / `700` | `1.3` | `Multi-LLM Re-Ranker Breakdown` |
| Body | Inter | `14px` / `400` | `1.5` | Plain factual descriptions |
| KPI Value | Inter / Mono | `28–30px` / `800` | `1.1` | `#6.4 → #2.1` |
| Label / Kicker | Inter | `12px` / `600` UPPER | `1.2` | `FACT-GUARD VERIFICATION` |
| Metric / Code | JetBrains Mono | `12–13px` / `500` | `1.4` | `+4.3 ranks` |

---

## 4. Layout, Spacing & Radius

- **Base spacing unit:** `4px` (`8`, `12`, `16`, `20`, `24`, `32`, `48px` scale).
- **Max content width:** `1120px` (audit reports) / `1180px` (heatmap matrices).
- **Border radius:** `12px` (cards), `8px` (buttons, heatmap cells, diff boxes), `999px` (status pills).
- **Elevation:** Prefer `1px solid #E2E8F0` hairline borders over heavy shadows. Keep shadow subtle (`0 1px 2px rgba(15, 23, 42, 0.04)`).

---

## 5. Voice & Copy Rules

Following the Ogilvy-style README:
1. **Specific numbers over adjectives:** Write `Mean rank #6.4 → #2.1 (+4.3)` instead of *"Dramatic ranking improvement."*
2. **State boundaries plainly:** Always show confidence intervals, flag rates, and Fact-Guard verdicts alongside rank gains.
3. **Never hype:** No purple neon gradients, no sparkle icons, no unverifiable claims.
