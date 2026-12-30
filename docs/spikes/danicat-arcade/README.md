# Danicat Arcade: Viability Report, Impact & ROI Analysis

**Verdict: Build it as a lean, curated showcase (3–5 original-IP games), not a full game portal.**

Danicat Arcade is technically viable today with near-zero hosting cost ($0–$5/month) and roughly 25–40 hours of initial engineering effort. Both `danicat.dev` (Hugo + Blowfish) and `chibiten` (Go 1.26 + Ebitengine v2.10.6 with working `js/wasm` builds) already have the foundations needed. The catch is discipline: hosting raw Go WebAssembly binaries inside the `danicat.dev` Git repository or shipping mobile-unfriendly controls will degrade the site. Offload binaries to object storage, enforce a strict original-IP gate, and tie every game to an article, talk, or Chibiten release.

---

## Deliverable Index

| Document / Artifact | Purpose |
| :--- | :--- |
| [strategy-and-execution-plan.md](strategy-and-execution-plan.md) | Verified repo findings, system architecture, feature scope, technical & non-technical challenges, and phased execution plan. |
| [mockups/index.html](mockups/index.html) | Interactive mockup gallery comparing all three interface options side by side. |
| [mockups/option-a-editorial-catalog.html](mockups/option-a-editorial-catalog.html) | **Option A — Editorial Playbook:** Native Blowfish card catalog with click-to-play theater modal. |
| [mockups/option-b-retro-cabinet.html](mockups/option-b-retro-cabinet.html) | **Option B — Cabinet Floor:** Dark-first retro arcade shelf with CRT stage and virtual control deck. |
| [mockups/option-c-studio-workbench.html](mockups/option-c-studio-workbench.html) | **Option C — Split-Pane Workbench:** Persistent play canvas paired with live engine specs, devlog, and ROM downloads. |

---

## 1. Viability Assessment

### Technical Viability: High (with two non-negotiable guardrails)

- **Chibiten already compiles to WebAssembly.** Recent work in `chibiten` added `js/wasm` SRAM persistence via `window.localStorage`, embedded disc/manifest loading (`segacd.ConfigureManifestFS`), and `GOOS=js GOARCH=wasm` verification.
- **Ebitengine games already exist in the workspace.** Several original-IP prototypes (`swarm-defense`, `dungeon-manager`, `trashbunnies`) can be audited and compiled to WebAssembly without starting from scratch.
- **Guardrail 1 — External binary hosting.** `danicat.dev` deploys to GitHub Pages (1 GB site cap, 100 MB per-file cap, no custom Brotli or COOP/COEP headers). Go WebAssembly binaries typically weigh 8–25 MB uncompressed (3–7 MB compressed). Storing binaries in Cloudflare R2, Google Cloud Storage + CDN, or Firebase Hosting keeps the Git repository fast and clean.
- **Guardrail 2 — Click-to-boot iframe shell.** Modern browsers suspend Web Audio until a user gesture, and Chibiten's desktop host defaults to a shared `localStorage` key (`chibiten:sram:default`) with no built-in touch controls. A thin iframe wrapper fixes audio unlock, isolates keyboard focus, prevents save collisions, and adds an optional mobile virtual gamepad.

### Operational & IP Viability: Medium-High (requires curation)

- **Strict original-IP gate.** Existing prototypes with third-party branding or game likenesses (`cloud-crush` using Google Cloud product icons, `pacgo`, `valis3`, `cavestory`) must stay out of Danicat Arcade unless reskinned into original Cat-Verse IP.
- **Low maintenance ceiling.** Standardising on one Go/Ebitengine build script per game (pinned `wasm_exec.js` bundled alongside each `.wasm`) prevents site-wide breakage when Go versions advance.

---

## 2. Estimated Impact on Online Presence

Danicat Arcade will **not** overtake search-driven technical tutorials as the main traffic engine for `danicat.dev`. Its real value is **differentiation, memorability, and authority** across three channels:

| Channel | Expected Effect | Why It Matters |
| :--- | :--- | :--- |
| **Developer Relations & Conference Talks** | **High** | Live playable URLs beat slides. Audiences at Go, Cloud, and AI conferences remember the speaker whose talk ended with a playable browser game (and downloadable Mega Drive ROM). |
| **Social Sharing (LinkedIn, X, Bluesky, YouTube)** | **Medium-High** | Short gameplay clips paired with a "play it in your browser right now" link earn higher engagement and reposts than static article cards. |
| **Portfolio & Brand Positioning** | **High** | Reinforces a rare niche: *Go + AI-assisted game dev + bare-metal retro compilers (Chibiten)* under one memorable personal brand (`danicat.dev`). |
| **Organic Search (SEO / GEO)** | **Low-Medium** | Modest long-tail discovery for "Ebitengine WebAssembly demo", "Go browser game", and "Chibiten Mega Drive Go". Greatest SEO lift comes from the companion engineering articles, not the catalog page alone. |

**Key risk to impact:** Social traffic is heavily mobile. If a LinkedIn visitor taps a game link on their phone and hits a dead keyboard-only canvas, they bounce in 5 seconds. Providing either a mobile-playable virtual pad or a clear "Best on desktop / Watch 15s clip" fallback protects first impressions.

---

## 3. Return on Investment (ROI) Analysis

### Cost Estimate (First 12 Months)

| Cost Category | Lean MVP (Recommended) | Overbuilt Portal (Avoid) |
| :--- | :--- | :--- |
| **Initial Build (Arcade UI + Runner + CI)** | 20–30 hours | 80–120 hours |
| **Porting & Polishing 3 Original-IP Games** | 10–15 hours (using existing prototypes) | 60+ hours (new assets + backend) |
| **Annual Maintenance (Go/WASM rebuilds, fixes)** | 4–8 hours/year | 25–40 hours/year |
| **Infrastructure (Cloudflare R2 / GCS / Firebase)** | $0–$5/month (free tier covers ~50k plays/mo) | $20–$60/month (DB + APIs + auth) |
| **Total Year-1 Cash Outlay** | **~$0–$60** | **$240–$720+** |

*Bandwidth sanity check:* At 5 MB compressed per game load, 10,000 game boots consume ~50 GB of egress. Cloudflare R2 charges $0 egress; GitHub Pages has a 100 GB/month soft cap.

### Return Scenarios (12-Month Horizon)

Because `danicat.dev` is a personal brand and DevRel platform rather than an ad-supported game site, ROI is measured in **qualified developer attention, talk leverage, and ecosystem adoption** rather than direct ad revenue.

| Scenario | Assumptions | Estimated Outcomes | ROI Verdict |
| :--- | :--- | :--- | :--- |
| **Conservative** | 3 games launched with 1 announcement post; minimal promotion. | 1,500–3,000 game boots; 1 reusable talk demo; +15–30 GitHub stars on Chibiten/game repos. | **Positive** — Pays back the ~30h build as a permanent portfolio & talk asset. |
| **Expected** | 3–5 original-IP games tied to G4Go Part 7, Chibiten launches, and 2–3 conference talks; short gameplay clips on social. | 8,000–20,000 game boots; 2–4 min average engaged play session; strong conference Q&A recall; +100–250 GitHub stars across Chibiten & game repos. | **Strong Positive** — High brand differentiation at near-zero cash cost. |
| **Upside** | One original game or Chibiten Mega Drive + browser dual-release hits Hacker News / Lobsters / Go Weekly. | 30,000–80,000+ game boots in a spike week; major newsletter/podcast mentions; spike in `danicat.dev` RSS & YouTube subscribers. | **Outsized** — Single viral dev-tool showcase can match months of regular blogging. |

### Break-Even & Kill Criteria

- **Break-even point:** Shipping the MVP in **under 35 hours** with **zero recurring backend ops**. Even if only used as the live companion to *G4Go Part 7 (AI Assisted Game Development)* and two conference talks, the asset pays for itself.
- **Stop / pivot signals (review 90 days post-launch):**
  - If `< 15%` of `/arcade/` visitors click **Play** -> thumbnails, load-time expectations, or mobile UX need fixing.
  - If `> 50%` of boots abandon before the first frame -> `.wasm` payloads are too large or missing compression/loading progress.
  - If maintenance exceeds 2 hours/quarter -> freeze older game binaries with their own bundled `wasm_exec.js` instead of rebuilding them on every Go release.

---

## 4. Recommended Interface Choice

**Start with Option C (Split-Pane Workbench) or Option A (Editorial Playbook) — specifically, a hybrid of Option A's Blowfish catalog cards leading into Option C's split-pane player.**

- **Why:** `danicat.dev` readers are engineers, not casual Flash-portal players. Option A keeps `/arcade/` visually unified with `/videos/`, `/events/`, and `/chibi/` in both light and dark mode. Option C turns each game into a live technical showcase by placing controls, engine specs (Ebitengine vs Chibiten 68000/VDP), companion blog posts, and downloadable `.md` ROMs right beside the canvas.
- **When to pick Option B (Cabinet Floor):** Choose Option B if the primary goal is a standalone, shareable "retro arcade microsite" (`arcade.danicat.dev`) rather than a seamless section of `danicat.dev`.
