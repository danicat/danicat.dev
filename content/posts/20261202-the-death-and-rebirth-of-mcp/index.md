---
title: "The Death and Rebirth of MCP"
date: 2026-12-04
draft: false
categories:
  - Agentic Coding
tags:
  - agent-skills
  - antigravity
  - golang
  - google-cloud
  - mcp
heroStyle: big
slug: "the-death-and-rebirth-of-mcp"
description: "Is MCP dead? No. See how MCP Apps (SEP-1865) and Skills over MCP (SEP-2640) give the Model Context Protocol a second life alongside Agent Skills."
summary: "Is MCP dead? No. See how MCP Apps (SEP-1865) and Skills over MCP (SEP-2640) give the Model Context Protocol a second life alongside Agent Skills."
proficiencyLevel: "Intermediate"
dependencies:
  - "Model Context Protocol (SEP-1865 & SEP-2640)"
  - "@modelcontextprotocol/ext-apps v2.x"
  - "github.com/modelcontextprotocol/go-sdk v1.8.0"
  - "Google Antigravity"
---

Two years after its launch, the [Model Context Protocol (MCP)](https://modelcontextprotocol.io) is getting a second life. Over the past year, Agent Skills and command line tools pushed local MCP tool wrappers aside, and many developers wrote the protocol off altogether.

Now two new extensions are bringing MCP back alongside Skills: MCP Apps turns MCP servers into portable visual workspaces inside coding agents, and Skills over MCP delivers centralised playbooks on demand.

## In the beginning, there were tools

MCP was released to the public in November 2024 as the standard for portable tools and resources across different models and agents. The engineering community quickly embraced it. Soon every developer was running their coding agents with MCP servers for all sorts of purposes like, for example, interacting with GitHub, web testing with Playwright, and retrieving documentation with Context7.

This led to an explosion in context usage even before the first prompt was issued. More tools did not necessarily translate to better output quality, and people started complaining about context bloat.

I was a bit late to the party, but eventually I became an adopter and started building my own MCP servers like [GoDoctor]({{< ref "/posts/20250729-how-to-build-an-mcp-server-with-gemini-cli-and-go" >}}) and [Speedgrapher]({{< ref "/posts/20250805-introducing-speedgrapher" >}}). Exploring the spec led me to discover all sorts of interesting things about prompts, resources, roots, elicitation, and sampling.

This is what gives me confidence to say, the problem of context bloat was never a problem of the spec itself, as it always allowed dynamic registration of tools. This means that you can expose just one gateway tool and use it to enable and disable other tools on demand (I tested this concept on a short-lived server: [neko](https://github.com/danicat/neko)).

The problem was not in the spec, but the fact that the clients and MCP developers alike were either too slow to implement or completely ignored those features. The majority of the people were too focused on tools and nothing else.

Before people had time to catch up with the spec, another standard took the world by storm: [Agent Skills](https://agentskills.io). The promise was to fight context bloat with progressive disclosure. MCP tools could be replaced by the combination of skills and command line applications, paying a fraction of the context tax.

People signalled this moment as the death of MCP: why bother configuring servers when a simple markdown file and a CLI could do the job?

## Not quite dead yet

The battle was not entirely lost: there is a strong case for enterprise usage. It is much more practical to manage a single MCP server to deliver product and/or corporate knowledge than to manage a repository of skills and trust the user to keep them up to date. This is why I always recommend product teams to ship at least one MCP server: documentation retrieval.

The most successful MCP that follows this playbook is Google's [Developer Knowledge MCP](https://developers.google.com/knowledge/quickstart). Using this MCP you have instant access to all documentation under Google Cloud, Go, and many other products. While Google also publishes `google/skills` on GitHub, the Developer Knowledge MCP is a much more ergonomic interface as you can always be sure the documentation will be up to date.

Documentation servers prove MCP still has real value on its own, even without any new extensions. What turns survival into a full rebirth are two new additions to the spec: [MCP Apps](https://github.com/modelcontextprotocol/ext-apps) and [Skills over MCP](https://github.com/modelcontextprotocol/ext-skills).

## Portable applications with MCP Apps (SEP-1865)

An MCP App, introduced in Specification Enhancement Proposal SEP-1865, is an MCP tool that ships its own user interface. Alongside its regular tools, the server exposes an HTML document as a `ui://` resource. When the tool runs, the host fetches that resource and renders it inside a sandboxed iframe, either inline in chat, in the side pane, or full-page. A bidirectional JSON-RPC bridge lets the interface call back into the MCP server, attach passive context to your next prompt, or send a message straight into the conversation.

I explored a similar interaction model in [Building Visual Tools with Antigravity UI Extensions]({{< ref "/posts/20261010-building-sidecars-and-ui-extensions-in-antigravity" >}}). Putting live visual workspaces right beside your coding agent changes how you work. Explaining a layout tweak, a sprite glitch, or a paragraph edit in plain text is slow and imprecise. Bouncing out to external apps to copy and paste screenshots breaks your flow. When the visual tool sits inside your editor and talks directly to the agent with a single click, collaboration becomes much more natural.

The catch with Antigravity UI Extensions was that they relied on Antigravity's proprietary sidecar model. MCP Apps brings that same experience, but using a portable standard. MCP Apps support is already available in coding agents like Claude and Antigravity. Instead of building a one-off integration tied to a single editor, you build a portable visual tool once on top of MCP.

To test this in practice, I migrated three of my Antigravity UI Extensions to native MCP Apps around a shared interaction model:

- [**Speedgrapher**](https://github.com/danicat/speedgrapher) is my technical writing assistant and side-panel Markdown editor (I am writing and reviewing this article inside it). It runs as a single Go binary built with the Go SDK for MCP. It pairs a rich-text editor with readability, AI slop, and grammar lenses plus inline review comments I can send back to the agent.
- [**Paint Studio**](https://github.com/danicat/agy-paint-studio) puts a multi-layer image editor with Gemini Nano Banana refinement right beside chat. Since large images do not belong in JSON-RPC payloads, it pairs MCP control calls with a local HTTP channel for binary layers. I can sketch an icon or wireframe tweak and send it straight into the conversation.
- [**Game Studio**](https://github.com/danicat/agy-game-studio) compiles Go and Ebitengine 2D games to WebAssembly and plays them live right beside chat. Whenever gameplay looks off, I can pause, annotate the frame, or record a video clip and send the bug report and console logs straight to the agent.

![Speedgrapher running as a native MCP App beside Antigravity chat while editing this article](speedgrapher-mcp-app.png "Speedgrapher running as a native MCP App in the Antigravity side pane, editing and reviewing this article right beside chat")

Working on all three side by side made it clear that a shared protocol alone does not give you a cohesive user experience. Each plugin had grown its own layout, popups, icon style, and way of sending messages back to chat. To fix that, I defined a shared design language for my plugins (the "Cat-Verse") and saved it as a personal skill: [`/cat-verse-design`](https://skills.danicat.dev/design/cat-verse-design/). Now any new plugin I build can load that skill and feel part of the same family from day one.

Building real apps on SEP-1865 also exposed a few rough edges. Go's official MCP SDK still lacks the typed UI helpers that TypeScript ships, and Antigravity currently renders programmatic chat messages as plain text rather than showing inline image thumbnails.

If you want to build your own MCP App, Antigravity ships with built-in skills that handle most of that wiring for you. Invoke `/mcp-app-development` for the `ui://` resource, tool metadata, content security policy, and JSON-RPC bridge, and `/plugin` to bundle the server cleanly. You can also pair them with Chrome's [Modern Web Guidance](https://github.com/GoogleChrome/modern-web-guidance) plugin (`/modern-web-guidance`) for current HTML and CSS patterns.

## Delivering Skills over MCP (SEP-2640)

The second half of the revival comes from [SEP-2640](https://github.com/modelcontextprotocol/ext-skills). Anthropic recently launched Skills over MCP in public beta for Claude and Claude Code, giving the extension its first major client rollout. At the time of writing, Antigravity does not support it yet, so cross-client adoption is still early.

In [The Pragmatic Guide to Agent Skills]({{< ref "/posts/20260829-the-pragmatic-guide-to-agent-skills" >}}), I wrote about how installing too many local skills eventually recreates the same context bloat problem we saw with MCP servers. My own workaround was a [public skills catalogue](https://skills.danicat.dev) paired with my [kungfu CLI](https://github.com/danicat/kungfu) for just-in-time (JIT) skill loading. Skills over MCP brings that same centralised, enterprise-grade delivery model straight into the MCP protocol.

The design itself is quite boring, and I mean that as a compliment: good design does not need to be exciting, it needs to be useful. Instead of dumping bulky instructions into your context window at startup, clients fetch only lightweight metadata on connect and pull the full skill and any supporting files on demand when a task needs them. Teams stop chasing stale local skill folders across developer laptops, can still pin a specific version by hash when needed, and can ship tools, live documentation, and operational playbooks from a single authoritative MCP server.

## Conclusion

Put MCP Apps and Skills over MCP together, and MCP looks far more useful than the bloated tool wrappers people grew tired of. MCP Apps enables new forms of developer experience alongside coding agents, while Skills over MCP solves skill distribution for enterprises.

Still, the early history of MCP taught us a hard lesson: a good spec is never enough on its own. Dynamic tool registration was in the original spec from day one, but context bloat happened anyway because clients and MCP developers didn't adopt it.

Whether MCP truly completes its rebirth now comes down to the community. Developers on both the harness side and the MCP side need to adopt these extensions. If they survive this real-world test, the future looks bright for MCP.
