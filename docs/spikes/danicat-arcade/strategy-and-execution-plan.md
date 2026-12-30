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
danicat.dev/arcade/ (Hugo Static Page on GitHub Pages)
├── data/arcade.json                  # Game catalog metadata (slug, engine, controls, URLs, ROM link)
├── content/arcade/_index.{en,pt-br,ja}.md
├── layouts/arcade/list.html          # Catalog & Arcade Shell UI
└── assets/js/arcade-runner.js        # Click-to-boot loader, virtual touch pad, GA4 events
        │
        ▼ (mounts isolated <iframe sandbox="allow-scripts allow-same-origin">)
cdn.danicat.dev/arcade/<slug>/        # Cloudflare R2 or GCS + Cloud CDN (Brotli + immutable cache)
├── runner.html                       # Minimal canvas host + postMessage bridge
├── wasm_exec.js                      # Exact Go version matched to this game's binary
├── game.wasm                         # Compiled GOOS=js GOARCH=wasm binary (Brotli-compressed)
└── game.md (optional)                # Downloadable Mega Drive ROM for Chibiten titles
```

**Why this split works:**
- **Keeps `danicat.dev` Git repo tiny.** No 15 MB `.wasm` diffs in Git history.
- **Solves Go version drift.** Each game ships its own matching `wasm_exec.js` inside its CDN folder, so upgrading Go for Game #4 never breaks Game #1.
- **Unlocks Brotli compression.** Cloudflare R2 / GCS + Cloud CDN serve `.wasm` with `Content-Encoding: br` (~65–75% size reduction, turning a 16 MB Go WASM binary into ~4.5 MB over the wire).
- **Protects `danicat.dev` stability.** A panic or runaway loop inside a game stays trapped in the iframe and can be killed with one "Reset" button.

---

## 3. Functionalities (Scoped by Phase)

### MVP (Phase 1 — Ship First)
- **Catalog Grid / Shelf:** Filter by engine (`All`, `Ebitengine`, `Chibiten`) and input type (`Keyboard`, `Mouse`, `Gamepad`).
- **Click-to-Boot Theater:** Never auto-download `.wasm` on page load. Show crisp cover art, download size badge (e.g., `4.2 MB`), and a **Play** button that satisfies the browser Web Audio gesture requirement and displays a streaming download progress bar (`WebAssembly.instantiateStreaming`).
- **Player Controls Bar:** Mute/unmute, Fullscreen toggle, Reset/Restart game, Integer-scale / CRT toggle (for Chibiten 320x224 games), and live Keyboard + Gamepad reference strip.
- **Companion Links:** Direct links to Source Code, Companion Article, and Download `.md` ROM (for Chibiten titles).
- **Deep Linking:** Direct URLs (`/arcade/#swarm-defense` or `/arcade/swarm-defense/`) for sharing individual games on social media and conference slides.
- **Flat GA4 Telemetry:** `arcade_game_boot`, `arcade_game_ready`, `arcade_game_play_60s`, `arcade_rom_download`, `arcade_fullscreen`.

### V1 Polish (Phase 2)
- **On-Screen Virtual Touch Pad:** Responsive D-pad + `A/B/C/Start` overlay in the runner shell that dispatches synthetic `KeyboardEvent`s to the iframe so Chibiten and keyboard Ebitengine games are playable on phones and tablets.
- **Trilingual Catalog Copy:** Localised titles, blurbs, and UI chrome in `en`, `pt-br`, and `ja` via `i18n/` and `data/arcade.json`.
- **Save Management UI:** Export/import/clear `localStorage` SRAM saves per game (with per-game namespaced keys).
- **Schema.org `VideoGame` JSON-LD:** Extend `layouts/partials/schema.html` so each game is indexed cleanly by search engines and AI crawlers.

### Future / Optional (Phase 3 — Only if Traction Justifies It)
- **Daily / Weekly Scoreboards:** Lightweight Firebase Firestore or Cloud Run endpoint (reusing existing `danicat-dev` Firebase project) with anonymous arcade initials (3-letter `AAA` scores) and basic anti-tamper rate limits.
- **Playable Article Embeds:** Hugo shortcode `{{< arcade-embed slug="swarm-defense" >}}` to embed a playable demo directly inside blog posts like *G4Go Part 7*.

---

## 4. Technical & Non-Technical Challenges

### Technical Challenges & Mitigations

| Challenge | Root Cause | Concrete Mitigation |
| :--- | :--- | :--- |
| **Large Go WASM payloads (8–25 MB raw)** | Go runtime + Ebitengine + embedded sprites/audio compile into one `.wasm`. | Build with `-ldflags="-s -w"`, serve via Cloudflare R2 / Cloud CDN with Brotli compression (~3.5–6 MB wire size), stream with `WebAssembly.instantiateStreaming`, and show a real progress bar. |
| **GitHub Pages limits** | 1 GB site cap, 100 MB file cap, no custom Brotli or COOP/COEP headers. | Host `.wasm` bundles on `cdn.danicat.dev` (R2 or GCS), never inside the `danicat.dev` Git repo. |
| **Web Audio autoplay blocking** | Browsers mute `AudioContext` created before a user click (affects `chibiten/internal/host/ebiten/host.go`). | Gate WASM boot behind an explicit **Play** click inside the user gesture handler; resume audio on canvas focus. |
| **Chibiten SRAM key collisions** | `sram_persist_wasm.go` defaults to `chibiten:sram:default` on shared origins. | Enforce unique `SetSRAMPath("<slug>")` per Chibiten game (or host each game's runner on a unique subpath with prefixed storage wrapper). |
| **Mobile & touch unplayability** | Chibiten host polls only keyboard and standard gamepad; many Ebitengine games assume mouse hover or arrow keys. | Tag games with `mobile_ready: true|false`; provide a wrapper virtual D-pad for Chibiten games and a "Play on Desktop / Watch Clip" fallback for mouse-heavy games. |
| **Keyboard scroll hijacking & `F12` clash** | Arrow keys and Space scroll the parent page; `F12` opens DevTools instead of Chibiten debug HUD. | Call `event.preventDefault()` on Arrow/Space keys when the game iframe is focused; document `F7` (not `F12`) for debug HUD in browser builds. |
| **Sega CD bundle size** | `segacd.ConfigureManifestFS(embed.FS)` embeds disc files + CD-DA audio inside `.wasm`. | Keep browser Sega CD demos to compressed OGG/Vorbis tracks or FM/PSG `.csb` banks; avoid uncompressed WAV tracks inside `.wasm`. |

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
| **Phase 0: Infrastructure & Runner** | Week 1 (6–8h) | Set up `cdn.danicat.dev` bucket (Cloudflare R2 or GCS) with Brotli + CORS; build reusable `runner.html` + `arcade-runner.js` + `Makefile` WASM build recipe; fix Chibiten unique SRAM key convention. | One test Chibiten binary (`cdbios.wasm`) boots in <3s on broadband with working audio and isolated `localStorage`. |
| **Phase 1: MVP Launch** | Weeks 2–3 (15–20h) | Compile & QA 3 original-IP games (`swarm-defense`, `dungeon-manager`, and 1 Chibiten showcase); build `/arcade/` Hugo layout + `data/arcade.json` + GA4 events; update `scripts/smoke_test.py` and site navigation. | All 3 games boot cleanly on Chrome, Firefox, and Safari desktop; `hugo --minify` and `smoke_test.py` pass; zero `.wasm` files committed to Git. |
| **Phase 2: Mobile, i18n & Content Flywheel** | Weeks 4–5 (8–12h) | Add virtual touch gamepad for Chibiten titles; translate catalog to `pt-br` and `ja`; add `VideoGame` JSON-LD; publish launch blog post & short gameplay clips tied to *G4Go Part 7*. | Mobile visitors can play at least 1 Chibiten game or watch instant preview clips; all 3 site locales pass `smoke_test.py`. |
| **Phase 3: Evaluate & Iterate** | Day 90 (2h review) | Review GA4 `arcade_*` funnel (visits -> boots -> 60s play -> ROM/repo clicks). Decide whether to add more games, article embed shortcodes, or lightweight scoreboards. | Data-backed go/no-go decision on further investment. |
