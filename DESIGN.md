# Kontrol Sende — Design System (`Premium Automotive Aesthetic`)

## Visual World & Positioning
Kontrol Sende uses a dedicated **Premium Automotive Aesthetic** inspired by the industrial precision, clarity, and editorial calm of flagship European automotive brands (Porsche, Audi, Mercedes-Benz, Volvo) without imitating any single brand's UI. It replaces legacy purple SaaS chrome with a high-contrast architectural pairing of **deep automotive navy navigation (`#102332`)**, **petrol-teal primary actions (`#086B72` / `#0D8589`)**, and **warm cream work canvases (`#F3F1ED`)** with crisp white (`#FFFFFF`) operational surfaces.

## Color Tokens

| Role | Token | Value | Usage |
|---|---|---|---|
| Primary Navigation | `--ks-nav` | `#102332` | Desktop sidebar, mobile header, bottom tab bar, focal KPI card |
| Secondary Dark Surface | `--ks-nav-2` | `#183847` | Active nav capsule, workshop badge, dark secondary controls |
| Primary Brand | `--ks-brand` | `#086B72` | Primary CTAs (`Fotoğrafla Araç Tanı`, `Giriş Yap`, `Kaydı Oluştur`), active icon badges |
| Brand Accent | `--ks-accent` | `#0D8589` | Hover states, focus rings, active nav border, chart highlights |
| Highlight Teal (Dark Surfaces) | `--ks-teal-hl` | `#2CC5BE` | Headline highlights & dark-mode primary accents |
| Canvas Background | `--ks-bg` | `#F3F1ED` | Warm cream workspace ground (reduces long-session eye fatigue) |
| Content Surface | `--ks-surface` | `#FFFFFF` | Cards, tables, forms, drawers |
| Subtle Surface | `--ks-surface-subtle` | `#F8F7F4` | Table headers, secondary panels, search inputs |
| Primary Text | `--ks-ink` | `#17243A` | Headings, values, primary labels |
| Secondary Text | `--ks-muted` | `#64748B` | Captions, metadata, table headers |
| Borders | `--ks-border` | `#DDE2E5` | 1px structural rules and surface edges |
| Success | `--ks-ok` | `#21834A` | `Tamamlandı`, `Aktif`, `Brüt Kâr`, verified badge |
| Warning | `--ks-warn` | `#B77928` | `Bekliyor`, `Kalan Alacak` (strictly status/warning — never brand color) |
| Error | `--ks-err` | `#B42318` | Validation errors, destructive actions |

## Typography
- **Headings & Metric Figures:** `Barlow` (500, 600, 700; `latin-ext` for full Turkish `ĞÜŞİÖÇ` support), `Barlow Semi Condensed` for compact badges/codes.
- **Body & UI Controls:** `Inter` (400, 500, 600, 700).
- **Financial Values & Counters:** `font-variant-numeric: tabular-nums` enforced across all KPIs, ledgers, tables, and charts.
- **Accounting Terminology:** Strictly **"Brüt Kâr"** (never "Net Brüt Kâr").

## Core Automotive Components
- **Brand Crest:** Real application icon `/pwa-icon.png` inside a `border-radius: 10px` metallic-rimmed frame (`object-fit: cover; transform: scale(1.08)`).
- **Turkish License Plate (`PlakaEtiketi`):** Guaranteed single-line (`white-space: nowrap`), `#17468A` left `TR` band, `1.5px solid #253549` frame, `Barlow 700` uppercase tracking (`0.05em`).
- **Brand Logo Medallion (`MarkaLogosu`):** Real PNG brand logos from `/gorseller/*.png` replace small car thumbnails in all list rows; pale/yellow logos (e.g., Opel) automatically sit on a `#183847` high-contrast medallion.
- **Motion Discipline:** Precision damped curve `cubic-bezier(0.16, 1, 0.3, 1)` at `150–320ms` for interactive feedback, sliding tabs/drawers, and optical hover sweep on primary camera actions. Full `prefers-reduced-motion` support.
- **Role Isolation:** Service panel (`/servis/...`) and Individual owner panel (`/aracim`, `/yakit`, `/harcamalar`, `/hatirlaticilar`) share the same brand identity while remaining strictly isolated in navigation, data, and capabilities.
