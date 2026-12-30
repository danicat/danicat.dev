# Cat-Verse Plugins Showcase: Layout Proposals & URL Architecture

**Verdict: Host the canonical showcase at `plugins.danicat.dev` (with a redirect from `danicat.dev/plugins`), and ship Option A (Editorial Catalog Rows) or Option B (Visual Showcase Grid) depending on whether you want reading depth or visual scanning first.**

The Cat-Verse plugin lineup has grown from a single writing plugin to five public Antigravity plugins (`Tabby`, `Paint Studio`, `Game Studio`, `Dreams`, and `Speedgrapher`), with more planned. Visitors need one page where they can see what each plugin looks like, understand what it does in plain English, copy the install command, and jump straight to GitHub.

---

## Deliverable Index

| File | Purpose |
| :--- | :--- |
| [mockups/index.html](mockups/index.html) | Interactive comparison gallery for all three layouts with light and dark theme switching. |
| [mockups/option-a-editorial-catalog.html](mockups/option-a-editorial-catalog.html) | **Option A — Editorial Catalog Rows:** Horizontal `danicat-card` rows matching `/videos/` and `/events/` on `danicat.dev`, with category filters and a demo preview modal. |
| [mockups/option-b-visual-grid.html](mockups/option-b-visual-grid.html) | **Option B — Visual Showcase Grid:** Spotlight banner above a two-column visual card grid built for fast scanning and social-link landings. |
| [mockups/option-c-split-explorer.html](mockups/option-c-split-explorer.html) | **Option C — Split-Pane Explorer:** Left plugin rail paired with a persistent stage showing the visual preview, starter prompts, and copyable install command. |

---

## 1. URL Architecture: `plugins.danicat.dev` vs `danicat.dev/plugins`

**Recommendation: Make `plugins.danicat.dev` the canonical showcase, link to it from the `danicat.dev` top navigation (next to `Skills`), and point `danicat.dev/plugins/` to `https://plugins.danicat.dev/` via redirect.**

### Verified Workspace Context

`danicat.dev` and `plugins.danicat.dev` already follow a clear split in the workspace:

- `danicat/plugins` already deploys a dedicated Hugo site at `plugins.danicat.dev` that builds deterministic `.zip` archives, `marketplace.json`, `.well-known/agent-skills/index.json`, and `llms.txt` from upstream GitHub release tags.
- `danicat.dev` already links to `https://skills.danicat.dev` in both its header and footer navigation (`config/_default/menus.en.toml`), establishing `<tool-type>.danicat.dev` as the pattern for installable Antigravity ecosystems.
- `danicat.dev` itself is a trilingual (English, Portuguese, Japanese) editorial blog deployed to GitHub Pages.

### Trade-Off Comparison

| Factor | `plugins.danicat.dev` (Subdomain) | `danicat.dev/plugins` (Subpath) |
| :--- | :--- | :--- |
| **Marketplace endpoints** | Native fit. `marketplace.json`, `.well-known/agent-skills/index.json`, and release `.zip` archives live cleanly at the domain root without colliding with blog routes. | Awkward fit. Hosting marketplace JSON and zipped plugin bundles inside the `danicat.dev` blog repo mixes release automation with article publishing. |
| **Release cadence & Git hygiene** | Decoupled. Syncing a new plugin release never dirties the blog repository or triggers a full trilingual Hugo rebuild. | Coupled. Every plugin version bump commits to `danicat.dev` and rebuilds every post, feed, and webring artifact. |
| **Navigation & brand consistency** | Matches `skills.danicat.dev` directly. Adding a **Plugins** header link on `danicat.dev` makes the site hierarchy symmetric (`Posts`, `Videos`, `Codelabs`, `Skills`, `Plugins`). | Keeps visitors inside the exact Blowfish chrome without a cross-origin jump, making it slightly easier to click back to blog posts. |
| **Search authority (SEO)** | Starts with subdomain authority, though cross-linking from `danicat.dev` header, footer, and launch articles transfers most discovery traffic quickly. | Inherits root-domain authority immediately and benefits from shared `danicat.dev` sitemap and internal article links. |
| **Multilingual maintenance** | English-first with optional localized framing; plugin install commands and manifests stay canonical in one place. | Expected to maintain parity across English, Portuguese, and Japanese editions to avoid half-translated sections on `danicat.dev`. |
| **Short spoken URL** | Easy to say on stage and in videos: *"plugins dot danicat dot dev"*. | Also memorable: *"danicat dot dev slash plugins"*. |

### Why the Hybrid Redirect Wins

Keeping **`plugins.danicat.dev`** as the canonical home avoids duplicating plugin metadata across two repositories and keeps `marketplace.json` at the exact URL Antigravity users already register. Adding a simple redirect page at **`danicat.dev/plugins/`** captures anyone who types the subpath from memory or follows a spoken link, giving you the best of both patterns with zero maintenance duplication.

**When to reverse this decision:** Choose `danicat.dev/plugins` as the sole showcase only if you plan to retire the separate `danicat/plugins` marketplace repository altogether and rely strictly on direct GitHub installs (`agy plugin install https://github.com/danicat/<plugin>`) with no hosted `marketplace.json` or `.zip` archives.

---

## 2. Three Layout Proposals

Every layout below presents all five initial Cat-Verse plugins with a visual preview, a plain-English summary, a one-click install command, and a direct GitHub link, and is built to read cleanly in both light and dark themes.

### Option A — Editorial Catalog Rows

Horizontal cards matching the `.danicat-card` pattern already used on `danicat.dev/videos/` and `danicat.dev/events/`. Each row pairs a 16:9 visual preview on the left with the plugin title, plain-English summary, copyable `agy plugin install` bar, and **GitHub** / **Preview** actions on the right. Category filter pills sit above the list.

- **Pros:**
  - Feels immediately native to `danicat.dev` readers; reuses existing Blowfish card spacing, borders, and light/dark tokens.
  - Gives each plugin enough horizontal room for a clear two-sentence plain-English summary and a full, untruncated install command.
  - Scales smoothly from 5 plugins to 15+ without turning into a cramped wall of tiny tiles.
- **Cons:**
  - Shows fewer plugins above the fold (2 to 3 rows on a laptop screen) than a multi-column grid.
  - Visual previews are smaller (~280–320 px wide) unless the visitor opens the preview modal.
  - Reads more like a reference directory than a visual product gallery.

### Option B — Visual Showcase Grid

A full-width spotlight card at the top for a featured plugin (or quickstart marketplace banner), followed by a responsive two-column visual grid. Each card leads with a large 16:9 preview, followed by the plugin name, a tight one-sentence summary, a compact copyable install strip, and direct **GitHub** and **Demo** buttons.

- **Pros:**
  - Strongest first impression for visitors arriving from social posts, conference slides, or YouTube descriptions; 4 plugins are visible within one scroll.
  - Gives the Cat-Verse visual craft (Paint Studio canvas, Game Studio playtest pane, Tabby Kanban board, Dreams insight map, Speedgrapher studio) the space it deserves.
  - Works cleanly on mobile by collapsing into a single vertical stack with no horizontal scrolling.
- **Cons:**
  - Tighter copy budget per card; long technical descriptions break row alignment and must stay disciplined at 1–2 sentences.
  - Long `agy plugin install https://github.com/danicat/...` strings need horizontal scroll or a compact copy control inside narrower columns.
  - Requires consistent 16:9 artwork or screenshots for every future plugin so the grid stays balanced.

### Option C — Split-Pane Explorer

A two-column desktop layout modeled after Antigravity's own side-pane workflow. A compact left rail lists every plugin by name and role; clicking any item updates the persistent right stage with a large visual preview, plain-English overview, three starter prompts, copyable install command, and GitHub link. On mobile, the rail becomes a horizontal selector bar above the stage.

- **Pros:**
  - Zero page navigation or modal overlays; visitors can compare all five plugins in seconds with one click per plugin.
  - Plenty of room on the active stage for both a large demo preview and practical onboarding details (prerequisites, starter prompts, and install command).
  - Mirrors the interactive workspace feel of the Cat-Verse plugins themselves.
- **Cons:**
  - Hides non-selected plugin previews until clicked, which lowers passive visual discovery for skimmers.
  - Harder to scan all install commands at once or deep-link without hash routing (`#tabby`, `#paint-studio`, etc.).
  - Scales less gracefully past ~12 plugins unless the left rail adds search or grouping.

### Side-by-Side Comparison

| Criterion | Option A: Editorial Catalog | Option B: Visual Grid | Option C: Split-Pane Explorer |
| :--- | :--- | :--- | :--- |
| **Above-the-fold visual impact** | Medium | **High** | High (for 1 active plugin) |
| **Scan speed across 5–15 plugins** | High | **High** | Medium (requires clicking each item) |
| **Install command readability** | **Best** (full width) | Good (compact strip) | **Best** (dedicated stage block) |
| **Light & dark mode parity** | **Best** (matches Blowfish) | High | High |
| **Mobile ergonomics** | **Best** (natural stack) | **Best** (1-col stack) | Good (horizontal pill strip) |
| **Maintenance effort per new plugin** | Low | Medium (needs crisp 16:9 preview) | Low-Medium |

### Layout Recommendation

- **If shipping on `plugins.danicat.dev`:** Start with **Option B (Visual Showcase Grid)**. Visitors land there specifically to browse tools, and the larger 16:9 previews sell what each plugin does before they read a word.
- **If shipping directly under `danicat.dev/plugins`:** Start with **Option A (Editorial Catalog Rows)**. It matches `/videos/` and `/events/` out of the box and keeps visual rhythm uniform across the site.
- **Hybrid upgrade path:** Use Option B's two-column visual cards for browsing and open a lightweight detail drawer (borrowing Option C's starter prompts and install block) when a visitor clicks **Preview**.

---

## 3. Initial Plugin Inventory

All five candidate plugins below are verified against their local `plugin.json` and `README.md` files.

| Plugin | Role | Plain-English Summary | GitHub | Quick Install |
| :--- | :--- | :--- | :--- | :--- |
| **Tabby** | Tasks & Agents | Personal Kanban board for Antigravity that runs fresh, isolated coding agents on each task and checks build and Git gates before asking for review. | [danicat/tabby](https://github.com/danicat/tabby) | `agy plugin install https://github.com/danicat/tabby` |
| **Paint Studio** | Drawing & Art | Side-pane multi-layer drawing, PSD editing, and Gemini image refinement studio inside Antigravity. | [danicat/paint-studio](https://github.com/danicat/paint-studio) | `agy plugin install https://github.com/danicat/paint-studio` |
| **Game Studio** | 2D Game Dev | Go and Ebitengine 2D game studio with live WebAssembly playtesting, rolling 2-minute DVR capture, and Sprite Studio. | [danicat/game-studio](https://github.com/danicat/game-studio) | `agy plugin install https://github.com/danicat/game-studio` |
| **Dreams** | Memory & Research | Coding-session memory engine that distills transcripts into project guides, cross-project playbooks, and external discovery cards. | [danicat/dreams](https://github.com/danicat/dreams) | `agy plugin install https://github.com/danicat/dreams` |
| **Speedgrapher** | Writing & Editing | Side-pane Markdown writing studio with Reader, Editor, Reviewer, and Raw modes plus Fog, Slop, Vale, and SEO lenses. | [danicat/speedgrapher](https://github.com/danicat/speedgrapher) | `agy plugin install https://github.com/danicat/speedgrapher` |
