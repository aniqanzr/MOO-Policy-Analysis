# Portfolio handover, SW · 002

Files for the portfolio site's MOO entry. Generated from this repo's committed data:

```bash
python -m src.export.artifacts      # web/data JSON, needs the stage 14 sweep CSV
python -m src.export.ternary_svg    # the ternary map
python -m src.export.figures_svg    # the gallery figures
```

Every SVG is plain markup in the site's palette, IBM Plex Mono for text, and has a `<title>`
for screen readers. Classes and ids are prefixed `moo-`.

Sizes. The tile is 210 by 230 and its shading is traced as smooth shapes, so it stays clean when
the bench zooms it to fill the screen. The gallery files are 320 wide, drawn for a display width of
280 to 320 pixels: the smallest text renders at 9.6 pixels or more at 280. Each file was checked in
Chromium at 1x and 3x.

## Tile

| File | Use |
|---|---|
| `sw-002-ternary.svg` | Inline it. Colours come from the page's `--steel1`, `--steel2`, `--ink`, `--ink2` and `--oxblood`, so it follows the theme switch. Falls back to the light palette if the variables are missing. |
| `sw-002-ternary-light.svg`, `sw-002-ternary-dark.svg` | The same tile with each palette baked in, for an `<img>`. |

Alt text: "Ternary preference map. Each point is a weighting of cost, congestion and revenue,
shaded by the policy it picks. A red line marks where today's policy comes closest to optimal."

The line draws in over 1.6 seconds on load. It is off under `prefers-reduced-motion`.

## Gallery

Each has a `-light.svg` and a `-dark.svg`, 320 wide.

| File | Caption |
|---|---|
| `sw-002-ternary-gallery` | Each point is a value system. The shading is the policy it would pick, and the red line is where today's policy comes closest to optimal. |
| `sw-002-fig1-front-shape` | Whether cost and revenue can be traded off depends on the premium estimates. At the central estimates the front is a curve; across the range the fits allow, it is not settled. |
| `sw-002-fig2-elasticities` | Every usable estimate sits between 0 and -1: a 1 percent rise in quota lowers the premium by less than 1 percent, so bid revenue rises with quota. |
| `sw-002-fig3-speeds` | Vehicles per lane-km of expressway rose 17 percent from 2004 to 2023 while peak speeds stayed between 59 and 64 km/h. The data cannot price congestion. |
| `sw-002-fig4-ratio` | Today's policy implies congestion weighted more than cost and revenue together at every exponent tested. How much more depends on a number the data cannot pin. |

Alt text, in order:

1. Ternary map with horizontal bands of shading from light at the top corner, congestion, to
   dark at the bottom edge between cost and revenue. A red line crosses the upper middle. A
   legend of the six shades sits below.
2. Dot plot of 48 fronts, one row per elasticity setting with its label above, against a curve
   zone below 0.10 and a surface zone above 0.15. The central setting, in red, sits in the curve
   zone; the 2014 window and the interval ends mostly sit in the surface zone.
3. Eighteen estimates with intervals for Categories A, B and C, grouped by category, all between
   0 and -1, with a dashed line at -1. The central estimates are red.
4. Two scatter plots stacked, expressways above arterial roads, of peak-hour speed against
   vehicles per lane-km, 2004 to 2023. Neither shows speed falling as vehicles rise.
5. Two bands against the BPR exponent from 1 to 10 on a log scale, both above a dashed line at
   1. The full sweep band widens from about 1 to 26; the central band runs from 1.25 to 3.4.

## Draft spec sheet

Frontmatter fields as the site's `pieceSchema` defines them. Gallery paths assume the files are
copied to `public/media/moo/`. The site renders `gallery` only for design pieces at present.

```yaml
role: "Product direction and scoping; AI-assisted build"
summary: "What does a chosen policy say about what was valued? A multi-objective model of Singapore's COE quota system."
facts:
  - { k: Data, v: "LTA and SingStat via data.gov.sg, COE bidding 2002 to 2026, 31 LTA quota releases, peak-hour speeds 2004 to 2025" }
  - { k: Objectives, v: "Cost of ownership, congestion, bid revenue" }
  - { k: Levers, v: "Car growth rate, goods vehicle growth rate, quarterly COE injection" }
  - { k: Method, v: "LTA quota formula, fitted premium elasticities, NSGA-II, weight simplex map, 64-front sensitivity sweep" }
  - { k: Stack, v: "Python, pymoo, statsmodels, static JSON and SVG" }
  - { k: Front, v: "256 non-dominated policies from 4,096 sampled, 7 seconds" }
gallery:
  - { src: "/media/moo/sw-002-ternary-gallery-light.svg", alt: "..." }
  - { src: "/media/moo/sw-002-fig1-front-shape-light.svg", alt: "..." }
  - { src: "/media/moo/sw-002-fig3-speeds-light.svg", alt: "..." }
  - { src: "/media/moo/sw-002-fig4-ratio-light.svg", alt: "..." }
links:
  - { label: Repository, href: "https://github.com/aniqanzr/MOO-Policy-Analysis" }
```

### The question
Policy arguments often look like disagreements about facts when they are disagreements about
weights. This project models Singapore's COE quota system as a trade-off between the cost of
owning a car, road congestion and bid revenue, then asks the reverse question: what weighting
would make today's policy the best choice?

### What it found
More quota lowers the COE premium by less than it adds COEs, so cheaper cars and more bid
revenue come together. At the central estimates that leaves one trade-off, road space against
the number of cars. Across the range the fits allow, that is not settled: some settings still
let cost and revenue pull apart.

Within the range of growth rates the model considers, today's policy comes closest to optimal
for a value system that weights congestion more than cost and revenue together. How much more depends on the shape of the congestion curve, which
published speeds cannot pin down: they barely moved while vehicles per lane-km rose.

### What it doesn't claim
It does not predict COE prices. It does not say what anyone in government values: the recovered
weight is what the policy implies under this model. It does not treat COE as a revenue
instrument, which no official source does. The congestion axis rests on a conventional
engineering value, not an estimate, and computed bid revenue reconciles to only 79 percent of
the published figure. The model forces a wicked problem into a tame form, and the repo records
each choice that took.
