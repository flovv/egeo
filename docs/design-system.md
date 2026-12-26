# EGEO Design System (v2.0 — Wafu / Japanese Palette)

**EGEO** is built to feel like a Tokyo financial newspaper meets an autonomous agent lab: warm paper, heavy charcoal ink, unmistakable vermilion signal, tight ALL CAPS display typography, and zero decorative fluff.

---

## Control Images (`.jpg`)

| Asset | File | Use |
| :--- | :--- | :--- |
| **Logo Mark (1:1)** | [`assets/egeo-logo-mark.jpg`](../assets/egeo-logo-mark.jpg) · [SVG](../assets/egeo-logo-mark.svg) | Favicon, GitHub avatar, compact icons (≥ 20px) |
| **Logo Lockup (16:9)** | [`assets/egeo-logo-lockup.jpg`](../assets/egeo-logo-lockup.jpg) · [SVG](../assets/egeo-logo-lockup.svg) | README header, docs navigation, pitch reports |
| **Design System Board** | [`assets/egeo-design-system.jpg`](../assets/egeo-design-system.jpg) | Visual reference for palette, type, and components |
| **Social Preview (OG)** | [`assets/egeo-social-preview.jpg`](../assets/egeo-social-preview.jpg) | Dark Sumi banner for GitHub Social Preview & link unfurls |

![EGEO Design System v2.0](../assets/egeo-design-system.jpg)

---

## 1. Logo & Iconography

The **EGEO** mark fuses two ideas inside a bold Hanko-inspired square stamp:
- **Markets:** Four rising **Sumi Ink (`#1C1917`)** bar columns — representing competing listings, bids, and rank order.
- **Agents:** A sharp **Shu-iro Vermilion (`#D9381E`)** autonomous node and upward routing arrow cutting across the market columns.
- **Wordmark:** Always set in **ALL CAPS, EXTRA BOLD (`EGEO`, weight `800–900`)** with tight editorial authority.

![EGEO Logo Lockup](../assets/egeo-logo-lockup.jpg)

### Usage Rules
- **Clear space:** At least `1×` frame stroke width on all sides.
- **Minimum size:** `20×20px` for the mark, `110px` wide for the lockup.
- **Light surface:** Washi Paper (`#F6F2EA`) or Pure White (`#FFFFFF`) with Sumi bars and Vermilion arrow.
- **Dark surface:** Sumi Ink (`#1C1917`) with Washi bars/frame and Vermilion arrow (as shown in `egeo-social-preview.jpg`).
- **Do not:** Lowercase the wordmark in logos, replace Vermilion with neon/blue, or add drop shadows/gradients.

---

## 2. Japanese Color Palette (*Wafu / Nihon no Iro*)

| Token | Traditional Name | Hex | Tint / Surface | Role |
| :--- | :--- | :--- | :--- | :--- |
| `--egeo-accent` | **Shu-iro (朱色)** · Vermilion Seal | `#D9381E` | `#FCEAE6` | Primary brand accent, agent arrow, primary CTAs, accent rules |
| `--egeo-ink` | **Sumi-iro (墨色)** · Sumi Ink | `#1C1917` | `#292524` | Primary typography, market bars, dark banners, secondary CTAs |
| `--egeo-canvas` | **Washi (和紙)** · Warm Paper | `#F6F2EA` | `#FFFFFF` | Page background canvas (warm editorial paper) |
| `--egeo-border` | **Suna-iro (砂色)** · Warm Sand | `#DDD5C7` | — | 1px hairline borders and grid dividers |
| `--egeo-muted` | **Nezumi-iro (鼠色)** · Ink Gray | `#6E665E` | `#EDE8DF` | Metadata, table headers, subtle labels |
| `--egeo-indigo` | **Ai-iro (藍色)** · Deep Indigo | `#1F3A5F` | `#E6ECF2` | Secondary data & agent routing highlights |
| `--egeo-verified` | **Tokiwa-iro (常磐色)** · Evergreen | `#2A6F4E` | `#E1EFE8` | Positive rank delta, Top-3 heatmap, `FACT-GUARD PASSED` |
| `--egeo-caution` | **Yamabuki (山吹色)** · Amber | `#C27D14` | `#FBF0D9` | Mid-pack rank (#4–#6), warnings |
| `--egeo-flag` | **Enji-iro (臙脂色)** · Deep Crimson | `#9E2A2B` | `#F8E3E3` | Rank drop, bottom heatmap, `FACT-GUARD FAILED`, diff deletions |

```css
:root {
  --egeo-accent: #d9381e;
  --egeo-ink: #1c1917;
  --egeo-canvas: #f6f2ea;
  --egeo-surface: #ffffff;
  --egeo-border: #ddd5c7;
  --egeo-muted: #6e665e;
  --egeo-indigo: #1f3a5f;
  --egeo-verified: #2a6f4e;
  --egeo-verified-bg: #e1efe8;
  --egeo-caution: #c27d14;
  --egeo-caution-bg: #fbf0d9;
  --egeo-flag: #9e2a2b;
  --egeo-flag-bg: #f8e3e3;
}
```

---

## 3. Typography

- **Display / Wordmark:** `Inter`, `'Helvetica Neue'`, `Arial`, sans-serif — **ALL CAPS, weight `800–900`**, tight tracking (`0.01em–0.02em`).
- **UI Labels / Kickers:** **ALL CAPS**, `11–12px`, weight `700`, letter-spacing `0.08em`.
- **Body:** `Inter`, `14px`, weight `400`, line-height `1.5`.
- **Metrics / Code / Ranks:** `JetBrains Mono`, `ui-monospace, SFMono-Regular, Menlo, monospace` with `font-variant-numeric: tabular-nums;`.

---

## 4. Layout & Components

- **Grid:** Sharp editorial layout with `1px solid #DDD5C7` hairline rules.
- **Border radius:** `4px–8px` (architectural, crisp — avoid puffy consumer rounded cards), `999px` only for compact status pills if needed.
- **Elevation:** Flat surfaces separated by contrast (`#FFFFFF` on `#F6F2EA` or `#F6F2EA` on `#1C1917`), zero heavy drop shadows.
- **Buttons:** Primary = solid **Shu-iro `#D9381E`** uppercase white text (`RUN AUDIT`); Secondary = solid **Sumi `#1C1917`** uppercase Washi text (`PRETEST SPECS`).

---

## 5. Social Preview (Dark Sumi Variant)

![EGEO GitHub Social Preview](../assets/egeo-social-preview.jpg)
