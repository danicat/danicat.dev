# Danicat Arcade: Strategy, Architecture & Execution Plan

**Goal:** Launch `/arcade/` on `danicat.dev` as a fast, zero-backend browser arcade showcasing original-IP games built in Go with Ebitengine and Chibiten (compiled to WebAssembly).

---

## 1. Verified Findings from `danicat.dev` and `chibiten`

### `danicat.dev` Baseline
- **Stack:** Hugo `0.152.2` + Blowfish theme, trilingual (`en`, `pt-br`, `ja`), custom CSS in `assets/css/custom.css` using `.danicat-card` primitives and Blowfish light/dark CSS variables.
- **Deployment:** GitHub Actions builds `public/` and deploys to **GitHub Pages** (`danicat.dev`). Post-build validation runs `scripts/smoke_test.py` (checks RSS feeds, `index.json`, JSON-LD validity, and forbids `rel="noreferrer"`).
- **Analytics:** GA4 (`G-8RHDQGEGZ2`) loads lazily via `layouts/partials/analytics/ga.html` and dispatches flat custom events (`codelab_launch`, `rss_click`, `scroll_25..100`, `code_copy`).
- **Existing Cloud Footprint:** Firebase web config (`danicat-dev`) is already present in `config/_default/params.toml`; external subdomains (`skills.danicat.dev`) and Cloud Run services (Chibi Dani) are already part of the ecosystem.
- **Public Repo Security:** `scripts/pre-commit` blocks drafts, local home paths, databases, and secrets.

### `chibiten` Baseline
- **Runtime:** Pure-Go 2D retro engine (Go `1.26.0`, Ebitengine `v2.10.6`) targeting Mega Drive `.md` ROMs, Sega CD `.iso/.cue`, and Desktop/WebAssembly (`GOOS=js GOARCH=wasm`).
- **WebAssembly Parity (Verified):**
  - `internal/engine/sram_persist_wasm.go` persists battery-backed SRAM to `window.localStorage` under `chibiten:sram:<filePath>` (falling back to `chibiten:sram:default`).
  - `segacd/manifest_desktop.go` provides `ConfigureManifestFS(embed.FS)` so Sega CD data files and CD-DA audio tracks work in WebAssembly without a host filesystem.
  - `internal/host/ebiten/host.go` renders `320x224` (H40) or `256x224` (H32) via `ebiten.FilterNearest` letterboxing, polls standard 1P/2P gamepads, and maps fixed keyboard controls (Arrows, `Z/X/C`, `Enter`, `A/S/D`, `ShiftRight/Tab`).
- **Verified Gaps for Browser Play:**
  - **No touch controls** in `internal/host/ebiten/host.go` — mobile users cannot play Chibiten games without a wrapper-provided virtual gamepad.
  - **Startup audio context** — `host.go` calls `audio.NewContext` and `player.Play()` during `Run()`, which browsers suspend until a user gesture.
  - **Shared SRAM key collision** — Any two Chibiten games on `danicat.dev` that omit a unique SRAM filename will overwrite each other's saves at `chibiten:sram:default`.
  - **DevTools shortcut clash** — `host.go` binds `F12` (alongside `F7`) to cycle the debug HUD/VRAM overlay, which conflicts with browser DevTools.

### Workspace Game Inventory (Original-IP Audit)

| Existing Project | Engine | Original-IP Status | Arcade Readiness |
| :--- | :--- | :--- | :--- |
| `swarm-defense` | Ebitengine v2 | **Clear (Original)** | High — feature-complete 2D tower defense. |
| `dungeon-manager` | Ebitengine v2 | **Clear (Original)** | High — tactical dungeon defense + VN cutscenes. |
| `trashbunnies` / `tbunnies` | Ebitengine v2 | **Clear (Original)** | Medium — audit polish & WASM build. |
| `arcade` (Gopher Maze) | Ebitengine v2 | **Needs Review** | Medium — uses Go Gopher & "Java Cup" motifs; reskin to original Cat-Verse characters for clean IP. |
| `cloud-crush` | Ebitengine v2 | **Blocked as-is** | Uses GCP icons (trademarked). Reskin to original gems/cats before inclusion. |
| `pacgo` | Go | **Exclude** | Pac-Man clone; avoid third-party IP likenesses. |
| `chibiten` (`cdbios` + future titles) | Chibiten | **Clear (Original)** | High — `cdbios` already compiles to `.wasm`; ideal "hardware tech demo" slot alongside first original Chibiten game. |

---

## 2. Strategy & System Architecture

### Strategic Positioning
Treat Danicat Arcade as a **playable engineering portfolio**, not a casual game portal:
1. **Every game earns its place** by demonstrating a concrete engineering story (Ebitengine gameplay, AI-assisted game dev, or Chibiten bare-metal Sega hardware parity).
2. **Every game links outward** to its companion blog post, GitHub repository, and (for Chibiten games) downloadable `.md` ROM or `.iso` image.
3. **Zero backend required for MVP.** Static Hugo pages + static object storage for `.wasm` binaries = $0 maintenance, instant CDN caching, and zero database ops.

### Target Architecture

```text
danicat.dev/arcade/ (Native Hugo Section & Content Bundles on GitHub Pages)
├── content/arcade/_index.{en,pt-br,ja}.md           # Localized section landing page
├── content/arcade/<slug>/                           # Native Hugo leaf bundle per game
│   ├── index.{en,pt-br,ja}.md                       # Frontmatter: engine, wire size, controls, versioned runner URL, ROM & repo links
│   └── cover.webp                                   # Static cover art (plus optional muted preview clip)
├── layouts/arcade/list.html                         # Server-rendered catalog using .danicat-card
├── layouts/arcade/single.html                       # Per-game page: specs, controls, companion links, & click-to-boot iframe stage
└── assets/js/arcade-boot.js                         # Minimal click-to-boot iframe loader + GA4 click events (no SPA or postMessage)
        │
        ▼ (user click swaps static cover for <iframe sandbox="allow-scripts allow-same-origin" allow="fullscreen; gamepad">)
cdn.danicat.dev/arcade/<slug>/<version>/             # Cloudflare R2 or GCS + Cloud CDN (Brotli + immutable cache on versioned URLs)
├── runner.html                                      # Same-origin WASM loader, loading indicator, virtual touch pad, & SRAM save UI
├── wasm_exec.js                                     # Exact Go version matched to this game release
├── game.wasm                                        # GOOS=js GOARCH=wasm binary (Brotli-compressed, immutable cache under /<version>/)
└── game-<version>.md (optional)                     # Downloadable Mega Drive ROM for Chibiten titles
```

**Why this split works:**
- **Native Hugo, minimal client JavaScript.** Each game is a standard Hugo leaf bundle with its own canonical URL (`/arcade/<slug>/`), trilingual markdown, OpenGraph metadata, and `VideoGame` JSON-LD. The parent page needs only a tiny click-to-boot script to mount the iframe—no client-side SPA router, JSON catalog loader, or cross-origin `postMessage` bridge.
- **Keeps `danicat.dev` Git repo tiny.** No 15 MB `.wasm` diffs in Git history.
- **Solves Go version drift and cache invalidation.** Every game release publishes to a versioned path (`/<slug>/<version>/`) containing `game.wasm` and its matching `wasm_exec.js`. Because the release path itself is versioned, the CDN can safely serve all files under `/<version>/` with `Cache-Control: public, max-age=31536000, immutable` without redundant filename hashing or stranding users on stale binaries.
- **Respects browser origin boundaries.** `danicat.dev` and `cdn.danicat.dev` are cross-origin, so the iframe explicitly declares `allow="fullscreen; gamepad"` for fullscreen play and Web Gamepad API access, while anything that touches the running canvas or its `window.localStorage`—virtual touch controls and SRAM save export/import/clear—lives inside `runner.html` on the `cdn.danicat.dev` origin.
- **Unlocks Brotli compression.** Cloudflare R2 / GCS + Cloud CDN serve `.wasm` with `Content-Encoding: br` (~65–75% size reduction, turning a 16 MB Go WASM binary into ~4.5 MB over the wire).
- **Protects `danicat.dev` stability.** A panic or runaway loop inside a game stays trapped in the iframe and can be cleared with a single Reset button that reloads the iframe `src`.

---

## 3. Functionalities (Scoped by Phase)

### MVP (Phase 1 — Ship First)
- **Native Hugo Catalog & Per-Game Pages:** Server-rendered catalog at `/arcade/` using `.danicat-card` (with engine metadata shown on each card) and canonical per-game pages (`/arcade/<slug>/`) for sharing on social media and conference slides.
- **Click-to-Boot Stage:** Never auto-download `.wasm` on page load. Show static cover art, download size badge (e.g., `4.2 MB`), and a **Play** button that mounts the versioned `cdn.danicat.dev` `runner.html` iframe with `sandbox="allow-scripts allow-same-origin" allow="fullscreen; gamepad"`. Inside `runner.html`, the user gesture unlocks Web Audio and streams `game.wasm` via `WebAssembly.instantiateStreaming` behind a clean indeterminate loading indicator (avoiding `Content-Length` byte progress bars that break or misreport under Brotli `Content-Encoding`).
- **Player Controls Bar:** Fullscreen toggle and Reset (reloads iframe `src`) on the Hugo page, plus a static Keyboard + Gamepad reference strip rendered from bundle frontmatter. Games handle their own audio and pixel scaling without fragile DOM or Web Audio monkey-patching in `runner.html`.
- **Companion Links:** Direct links to Source Code, Companion Article, and Download `.md` ROM (for Chibiten titles) rendered natively from bundle frontmatter.
- **Flat GA4 Telemetry:** Parent-page events (`arcade_game_boot`, `arcade_rom_download`, `arcade_fullscreen`) with no cross-origin `postMessage` plumbing required.

### V1 Polish (Phase 2)
- **Same-Origin Virtual Touch Pad (Inside `runner.html`):** Responsive D-pad + `A/B/C/Start` overlay built directly into `cdn.danicat.dev`'s `runner.html` so synthetic `KeyboardEvent`s dispatch within the same origin as the game canvas, making Chibiten and keyboard Ebitengine games playable on phones and tablets.
- **Trilingual Content Bundles:** Standard Hugo localized bundles (`index.en.md`, `index.pt-br.md`, `index.ja.md`) plus `i18n/` strings for UI labels.
- **Same-Origin Save Management UI (Inside `runner.html`):** Export/import/clear `window.localStorage` SRAM saves inside the CDN iframe origin, scoped to each game's unique `chibiten:sram:<slug>` key configured via `chibiten.RunWithSRAMFile(g, "<slug>")` (or `chibiten.RunFrameWithSRAMFile(g, "<slug>")`, guarded by `//go:build !chibiten_md`).
- **Schema.org `VideoGame` JSON-LD:** Extend `layouts/partials/schema.html` so each game bundle page is indexed cleanly by search engines and AI crawlers.

### Future / Optional (Phase 3 — Only if Traction Justifies It)
- **Daily / Weekly Scoreboards:** Lightweight Firebase Firestore or Cloud Run endpoint (reusing existing `danicat-dev` Firebase project) with anonymous arcade initials (3-letter `AAA` scores) and basic anti-tamper rate limits.
- **Playable Article Embeds:** Hugo shortcode `{{< arcade-embed slug="swarm-defense" >}}` to embed a playable demo directly inside blog posts like *G4Go Part 7*.

---

## 4. Technical & Non-Technical Challenges

### Technical Challenges & Mitigations

| Challenge | Root Cause | Concrete Mitigation |
| :--- | :--- | :--- |
| **Large Go WASM payloads (8–25 MB raw) & cache staleness** | Go runtime + Ebitengine + embedded sprites/audio compile into one `.wasm`; unversioned immutable URLs freeze stale builds. | Build with `-ldflags="-s -w"`, publish under versioned release URLs (`/<slug>/<version>/game.wasm`) before setting `Cache-Control: public, max-age=31536000, immutable` + Brotli compression (~3.5–6 MB wire size), and stream directly via `WebAssembly.instantiateStreaming` behind an indeterminate loading state. |
| **GitHub Pages limits** | 1 GB site cap, 100 MB file cap, no custom Brotli or COOP/COEP headers. | Host `.wasm` bundles on `cdn.danicat.dev` (R2 or GCS), never inside the `danicat.dev` Git repo. |
| **Web Audio autoplay blocking** | Browsers mute `AudioContext` created before a user click (affects `chibiten/internal/host/ebiten/host.go`). | Gate iframe boot behind an explicit **Play** click; ensure the audio context resumes on the first gesture inside `runner.html`. |
| **Chibiten SRAM key collisions** | `window.localStorage` is scoped by origin (`https://cdn.danicat.dev`), not URL subpath, and `sram_persist_wasm.go` defaults to `chibiten:sram:default`. | Launch browser/desktop Chibiten builds with `chibiten.RunWithSRAMFile(g, "<slug>")` or `chibiten.RunFrameWithSRAMFile(g, "<slug>")` guarded by `//go:build !chibiten_md` (writing `chibiten:sram:<slug>`), and use a unique per-game key prefix (`danicat:save:<slug>`) in Ebitengine games. Do not rely on URL subpaths for storage isolation. |
| **Mobile & touch unplayability (cross-origin constraint)** | Chibiten host polls only keyboard and standard gamepad; `danicat.dev` cannot inject synthetic key events or read `localStorage` across origins into `cdn.danicat.dev`. | Tag games with `mobile_ready: true|false`; host the virtual D-pad and save-management UI inside `cdn.danicat.dev`'s `runner.html` (same origin as the canvas), and show a "Play on Desktop / Watch Clip" fallback for mouse-heavy games. |
| **Keyboard scroll hijacking & `F12` clash** | Arrow keys and Space scroll the parent page; `F12` opens DevTools instead of Chibiten debug HUD. | Call `event.preventDefault()` on Arrow/Space keys when the game iframe is focused; document `F7` (not `F12`) for debug HUD in browser builds. |
| **Sega CD bundle size** | `segacd.ConfigureManifestFS(embed.FS)` embeds disc files + CD-DA audio inside `.wasm`, and Chibiten only decodes uncompressed RIFF/WAVE CD-DA tracks and FM/PSG `.csb` sound banks. | Keep browser Sega CD demos to compact FM/PSG `.csb` banks (or short trimmed RIFF/WAVE clips if needed) and avoid embedding full-length uncompressed RIFF/WAVE CD-DA tracks inside `.wasm`. |

### Non-Technical Challenges & Mitigations

| Challenge | Risk | Concrete Mitigation |
| :--- | :--- | :--- |
| **IP & trademark hygiene** | Including `cloud-crush` (GCP icons), `pacgo`, or third-party console ports risks takedowns or brand confusion. | Enforce a written **Original-IP Checklist** before adding any game: 100% original characters, palettes, audio, and titles (Cat-Verse universe). |
| **Employer / Open-Source policy** | Personal creative projects on `danicat.dev` must stay clearly separated from employer-owned products. | Keep the standard non-Google disclaimer, release open-source game code under Apache 2.0 / MIT, and avoid employer logos in game art. |
| **Maintenance fatigue ("arcade rot")** | Upgrading Go/Ebitengine across 5+ games becomes a chore. | Freeze compiled `.wasm` + `wasm_exec.js` artifacts per release tag on CDN; only rebuild a game when updating its features. |
| **Scope creep** | Building accounts, achievements, comments, and leaderboards delays launch by months. | Ship Phase 1 with zero backend and 3 games. Gate Phase 3 behind 90-day analytics proof. |
| **Mobile social bounce** | LinkedIn/X/Bluesky clicks are predominantly mobile. | Pair every game card with a 10–15 second autoplay-muted WebP/MP4 preview clip so mobile visitors still experience the game immediately. |

---

## 5. Phased Execution Plan

| Phase | Duration | Concrete Deliverables | Exit Criteria |
| :--- | :--- | :--- | :--- |
| **Phase 0: Infrastructure & Runner** | Week 1 (6–8h) | Set up `cdn.danicat.dev` bucket (Cloudflare R2 or GCS) with Brotli + versioned `/<version>/` paths + immutable cache headers; build same-origin `runner.html` + minimal `arcade-boot.js` (`allow="fullscreen; gamepad"`) + `Makefile` WASM build recipe; wire `chibiten.RunWithSRAMFile(g, "<slug>")` / `RunFrameWithSRAMFile` (guarded by `//go:build !chibiten_md`) in Chibiten builds. | One test Chibiten binary (`cdbios/v1/game.wasm`) boots in <3s on broadband with working audio and isolated `chibiten:sram:<slug>` storage. |
| **Phase 1: MVP Launch** | Weeks 2–3 (15–20h) | Compile & QA 3 original-IP games (`swarm-defense`, `dungeon-manager`, and 1 Chibiten showcase); create native Hugo bundles (`content/arcade/<slug>/`), `layouts/arcade/{list,single}.html`, and flat GA4 events; update `scripts/smoke_test.py` and site navigation. | All 3 games boot cleanly on Chrome, Firefox, and Safari desktop; `hugo --minify` and `smoke_test.py` pass; zero `.wasm` files committed to Git. |
| **Phase 2: Mobile, i18n & Content Flywheel** | Weeks 4–5 (8–12h) | Add same-origin virtual touch gamepad and SRAM save UI inside `cdn.danicat.dev`'s `runner.html`; localize game bundles to `pt-br` and `ja`; add `VideoGame` JSON-LD; publish launch blog post & short gameplay clips tied to *G4Go Part 7*. | Mobile visitors can play at least 1 Chibiten game or watch instant preview clips; all 3 site locales pass `smoke_test.py`. |
| **Phase 3: Evaluate & Iterate** | Day 90 (2h review) | Review GA4 `arcade_*` funnel (visits -> boots -> ROM/repo clicks). Decide whether to add more games, article embed shortcodes, or lightweight scoreboards. | Data-backed go/no-go decision on further investment. |
