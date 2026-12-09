---
title: "MCPの死と再生"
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
description: "MCPは終わったのか？いいえ。MCP Apps (SEP-1865) とSkills over MCP (SEP-2640) が、Agent Skillsと並びModel Context Protocolに第2の人生をもたらす仕組みを解説します。"
summary: "MCPは終わったのか？いいえ。MCP Apps (SEP-1865) とSkills over MCP (SEP-2640) が、Agent Skillsと並びModel Context Protocolに第2の人生をもたらす仕組みを解説します。"
proficiencyLevel: "Intermediate"
dependencies:
  - "Model Context Protocol (SEP-1865 & SEP-2640)"
  - "@modelcontextprotocol/ext-apps v2.x"
  - "github.com/modelcontextprotocol/go-sdk v1.8.0"
  - "Google Antigravity"
---

公開から2年が経ち、[Model Context Protocol (MCP)](https://modelcontextprotocol.io) は第2の人生を歩み始めています。この1年でAgent SkillsとコマンドラインツールがローカルのMCPツールラッパーを置き換え、多くの開発者がこのプロトコルは終わったと見なしました。

そして今、2つの新しい拡張がSkillsと並走する形でMCPを復活させようとしています。MCPサーバーをコーディングエージェント内のポータブルなビジュアルワークスペースに変えるMCP Appsと、一元管理されたプレイブックをオンデマンドで配信するSkills over MCPです。

## はじめにツールありき

MCPは、異なるモデルやエージェント間でツールやリソースをポータブルに扱うための標準仕様として2024年11月に一般公開されました。エンジニアリングコミュニティはすぐにこれを受け入れ、あっという間に誰もがGitHub連携、PlaywrightによるWebテスト、Context7でのドキュメント検索など、あらゆる目的でMCPサーバーをコーディングエージェントに繋いで動かすようになりました。

その結果、最初のプロンプトを送る前からコンテキスト消費量が爆発的に増える問題が起きました。ツールを増やせば出力品質が上がるわけではなく、コンテキスト肥大化への不満が広がりました。

少し出遅れましたが、やがて私も利用者になり、[GoDoctor]({{< ref "/posts/20250729-how-to-build-an-mcp-server-with-gemini-cli-and-go" >}}) や [Speedgrapher]({{< ref "/posts/20250805-introducing-speedgrapher" >}}) といった自作MCPサーバーを作るようになりました。仕様を掘り下げていくうちに、prompts、resources、roots、elicitation、sampling について実にさまざまな面白い仕組みを発見しました。

だからこそ断言できるのですが、コンテキスト肥大化の問題は仕様そのものの欠陥ではありませんでした。仕様には最初からツールの動的登録が用意されていたからです。ゲートウェイツールを1つだけ公開し、必要に応じて他のツールを有効化・無効化できるのです（私も短命なサーバー [neko](https://github.com/danicat/neko) でこの仕組みを試しています）。

問題は仕様ではなく、クライアント側もMCP開発者側もそれらの機能の実装が遅すぎたか、まったく無視してしまったことにあります。大多数の人がツールばかりに目を向け、それ以外の要素を見ていなかったのです。

人々が仕様に追いつく間もなく、別の標準仕様 [Agent Skills](https://agentskills.io) が業界を席巻しました。段階的開示（progressive disclosure）によってコンテキスト肥大化を抑えるというのが売りでした。MCPツールをスキルとコマンドラインツールの組み合わせに置き換えれば、コンテキスト消費をほんの一部に抑えられます。

人々はこの瞬間を「MCPの死」と呼びました。シンプルなMarkdownファイルとCLIで済むのに、わざわざサーバーを設定する意味があるのか、というわけです。

## まだ死んではいない

とはいえ、戦いが完全に終わったわけではありません。エンタープライズ用途には強い優位性があるからです。製品知識や社内ナレッジを届ける場合、スキルのリポジトリを管理してユーザー側の更新任せにするよりも、単一のMCPサーバーで一元管理するほうがずっと現実的です。だからこそ私は、プロダクトチームには最低でも1つ、ドキュメント検索用のMCPサーバーを提供すべきだと常に勧めています。

このアプローチで最も成功しているのが、Googleの [Developer Knowledge MCP](https://developers.google.com/knowledge/quickstart) です。これを使えば、Google CloudやGoをはじめとする多くの製品のドキュメントへ即座にアクセスできます。GoogleはGitHubで `google/skills` も公開していますが、常に最新のドキュメントを参照できるという点ではDeveloper Knowledge MCPのほうがずっと使いやすいインターフェースです。

ドキュメントサーバーは、新しい拡張がなくてもMCP単体に確かな価値があることを証明しています。そんな生き残りを本格的な「再生」へと変えるのが、仕様への2つの新しい拡張、[MCP Apps](https://github.com/modelcontextprotocol/ext-apps) と [Skills over MCP](https://github.com/modelcontextprotocol/ext-skills) です。

## MCP Appsで実現するポータブルなアプリケーション (SEP-1865)

Specification Enhancement Proposal SEP-1865 で導入されたMCP Appは、独自のユーザーインターフェースを同梱したMCPツールです。サーバーは通常のツールに加えて、HTMLドキュメントを `ui://` リソースとして公開します。ツールが実行されると、ホストはそのリソースを取得してサンドボックス化されたiframe内（チャット内のインライン、サイドパネル、またはフルページ）に描画します。双方向のJSON-RPCブリッジにより、UIからMCPサーバーを呼び出したり、次のプロンプトに受動的なコンテキストを添付したり、会話へ直接メッセージを送ったりできます。

私は以前、[Antigravity UI Extensionsでビジュアルツールを構築する]({{< ref "/posts/20261010-building-sidecars-and-ui-extensions-in-antigravity" >}}) でよく似た対話モデルを取り上げました。コーディングエージェントのすぐ隣に動くビジュアルワークスペースを置くと、開発体験は一変します。レイアウトの微調整やスプライトの崩れ、段落の修正をテキストだけで説明するのは遅くて曖昧ですし、外部アプリに切り替えてスクリーンショットを貼り付ける作業は思考を途切れさせます。ビジュアルツールがエディタの中に常駐し、ワンクリックでエージェントとやり取りできれば、協調作業はぐっと自然になります。

Antigravity UI Extensionsの難点は、Antigravity独自のサイドカーモデルに依存していたことでした。MCP Appsは、まさにその開発体験をポータブルな標準仕様で実現します。MCP AppsのサポートはすでにClaudeやAntigravityといったコーディングエージェントで利用できます。特定のエディタに縛られた単発の拡張ではなく、MCPの上にポータブルなビジュアルツールを一度作ればよいのです。

実用性を確かめるため、自作のAntigravity UI Extensions 3つをネイティブのMCP Appsへ移行し、共通の対話モデルに揃えました。

- [**Speedgrapher**](https://github.com/danicat/speedgrapher) は、技術執筆アシスタント兼サイドパネルMarkdownエディタです（この記事もまさにその中で書いてレビューしています）。Go向けMCP SDKで構築した単一のGoバイナリとして動作し、リッチテキストエディタに可読性・AIスロップ・文法の診断レンズと、エージェントへ直接渡せるインラインレビューコメントを組み合わせています。
- [**Paint Studio**](https://github.com/danicat/agy-paint-studio) は、Gemini Nano Bananaによる画像リファイン機能を備えたマルチレイヤー画像エディタをチャットのすぐ隣に置きます。大きな画像データはJSON-RPCのペイロードには向かないため、MCPの制御メッセージとバイナリレイヤー用のローカルHTTPチャネルを組み合わせています。アイコンやワイヤーフレームの修正を描いて、そのまま会話に送れます。
- [**Game Studio**](https://github.com/danicat/agy-game-studio) は、GoとEbitengine製の2DゲームをWebAssemblyにコンパイルし、チャットの隣でライブ実行します。ゲームプレイに違和感があれば、その場で一時停止してフレームに注釈をつけたり動画クリップを録画したりして、コンソールログと一緒にバグ報告をエージェントへ直接送れます。

![Antigravityのチャット隣でネイティブMCP Appとして動作しこの記事を編集しているSpeedgrapherの画面](speedgrapher-mcp-app.png "AntigravityのサイドパネルでネイティブMCP Appとして動作し、チャットの隣でこの記事を執筆・レビューしているSpeedgrapher")

3つを並行して作ってみてはっきりしたのは、プロトコルを共通化しただけでは一貫したユーザー体験は生まれないということです。各プラグインが独自のレイアウト、ポップアップ、アイコンスタイル、チャットへの送信方法を持つようになっていました。そこで、自分のプラグイン群（「Cat-Verse」）向けに共通のデザイン言語を定義し、個人用スキル [`/cat-verse-design`](https://skills.danicat.dev/design/cat-verse-design/) としてまとめました。おかげで、新しくプラグインを作るときもそのスキルを読み込むだけで、初日から同じファミリーらしい統一感を出せます。

SEP-1865で実用アプリを作ってみると、まだ荒削りな部分も見えてきました。公式のGo向けMCP SDKにはTypeScript版にあるような型付きUIヘルパーがまだなく、Antigravity側も現時点ではプログラムから送られたチャットメッセージをインライン画像サムネイルではなくプレーンテキストとして描画します。

自分でMCP Appを作ってみたい場合も、Antigravityには面倒な配線作業を肩代わりしてくれる組み込みスキルが用意されています。`ui://` リソース、ツールメタデータ、コンテンツセキュリティポリシー、JSON-RPCブリッジの配線には `/mcp-app-development`、プラグインとしてのパッケージングには `/plugin` を使えます。さらにChromeの [Modern Web Guidance](https://github.com/GoogleChrome/modern-web-guidance) プラグイン（`/modern-web-guidance`）を組み合わせれば、最新のHTML・CSSパターンも押さえられます。

## Skills over MCPによるスキル配信 (SEP-2640)

復活を支えるもう半分が [SEP-2640](https://github.com/modelcontextprotocol/ext-skills) です。Anthropicは最近、ClaudeおよびClaude Code向けにSkills over MCPのパブリックベータを公開し、クライアント側として初の本格的な展開に踏み出しました。執筆時点でAntigravityはまだ対応していないため、クライアント横断での普及はこれからです。

[Agent Skills実践ガイド]({{< ref "/posts/20260829-the-pragmatic-guide-to-agent-skills" >}}) でも書いた通り、ローカルにスキルをインストールしすぎると、結局MCPサーバーと同じコンテキスト肥大化問題が再発します。私はその回避策として、[公開スキルカタログ](https://skills.danicat.dev) と自作の [kungfu CLI](https://github.com/danicat/kungfu) を組み合わせ、必要なときにだけ読み込むJIT（ジャストインタイム）方式を作りました。Skills over MCPは、まさにその中央集約型でエンタープライズ向けの配信モデルをMCPプロトコル本体へ取り込みます。

設計自体はとても地味ですが、これは褒め言葉です。良い設計に派手さは不要で、役に立つことが何より大事だからです。起動時に膨大な手順をコンテキストへ流し込むのではなく、クライアントは接続時に軽量なメタデータだけを取得し、タスクに必要なタイミングでスキル本体や付属ファイルをオンデマンドで読み込みます。開発者のPCごとに散らばる古いローカルスキルフォルダを追いかける手間から解放され、必要に応じてハッシュで特定バージョンを固定することもでき、製品チームやプラットフォームチームはツール、最新ドキュメント、運用プレイブックを1つの信頼できるMCPサーバーからまとめて配信できます。

## まとめ

MCP AppsとSkills over MCPを並べてみると、かつて敬遠された肥大化ツールラッパーとはまったく別物の姿が見えてきます。MCP Appsはコーディングエージェントと協働する新しい開発体験を切り拓き、Skills over MCPはエンタープライズにおけるスキル配布の課題を解決します。

それでも、MCPの初期の歴史は厳しい教訓を残しました。優れた仕様だけでは決して十分ではないということです。ツールの動的登録は初日から仕様に入っていたのに、クライアント側とMCP開発者側の双方が採用しなかったためにコンテキスト肥大化が起きてしまいました。

MCPが本当に再生を遂げられるかどうかは、これからコミュニティにかかっています。ハーネス側とMCP側の両方の開発者がこれらの拡張を採用する必要があります。現実世界でのこのテストを乗り越えられれば、MCPの未来は明るいと言えるでしょう。
