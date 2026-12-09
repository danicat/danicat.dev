---
title: "A Morte e o Renascimento do MCP"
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
description: "O MCP morreu? Não. Veja como o MCP Apps (SEP-1865) e o Skills over MCP (SEP-2640) dão uma segunda vida ao Model Context Protocol ao lado das Agent Skills."
summary: "O MCP morreu? Não. Veja como o MCP Apps (SEP-1865) e o Skills over MCP (SEP-2640) dão uma segunda vida ao Model Context Protocol ao lado das Agent Skills."
proficiencyLevel: "Intermediate"
dependencies:
  - "Model Context Protocol (SEP-1865 & SEP-2640)"
  - "@modelcontextprotocol/ext-apps v2.x"
  - "github.com/modelcontextprotocol/go-sdk v1.8.0"
  - "Google Antigravity"
---

Dois anos após o seu lançamento, o [Model Context Protocol (MCP)](https://modelcontextprotocol.io) está ganhando uma segunda vida. No último ano, Agent Skills e ferramentas de linha de comando deixaram de lado os wrappers locais de ferramentas MCP, e muitos desenvolvedores deram o protocolo como encerrado.

Agora, duas novas extensões estão trazendo o MCP de volta ao lado das Skills: o MCP Apps transforma servidores MCP em áreas de trabalho visuais portáteis dentro dos agentes de programação, e o Skills over MCP entrega playbooks centralizados sob demanda.

## No começo, havia ferramentas

O MCP foi lançado ao público em novembro de 2024 como o padrão para ferramentas e recursos portáteis entre diferentes modelos e agentes. A comunidade de engenharia adotou a ideia rapidamente. Logo, todo desenvolvedor estava rodando seus agentes de programação com servidores MCP para todo tipo de tarefa, como interagir com o GitHub, fazer testes web com o Playwright e consultar documentação com o Context7.

Isso gerou uma explosão no uso de contexto antes mesmo do primeiro prompt ser enviado. Mais ferramentas não se traduziam necessariamente em respostas melhores, e o pessoal começou a reclamar do inchaço de contexto.

Cheguei um pouco atrasada para a festa, mas acabei virando adepta e comecei a criar meus próprios servidores MCP, como o [GoDoctor]({{< ref "/posts/20250729-how-to-build-an-mcp-server-with-gemini-cli-and-go" >}}) e o [Speedgrapher]({{< ref "/posts/20250805-introducing-speedgrapher" >}}). Explorar a especificação me levou a descobrir todo tipo de coisa interessante sobre prompts, resources, roots, elicitation e sampling.

É isso que me dá confiança para dizer que o problema do inchaço de contexto nunca foi um problema da especificação em si, já que ela sempre permitiu o registro dinâmico de ferramentas. Isso significa que você pode expor apenas uma ferramenta gateway e usá-la para habilitar e desabilitar outras ferramentas sob demanda (eu testei esse conceito em um servidor de vida curta: o [neko](https://github.com/danicat/neko)).

O problema não estava na especificação, mas no fato de que clientes e desenvolvedores de MCP demoraram demais para implementar ou simplesmente ignoraram esses recursos. A maioria das pessoas ficou focada demais em ferramentas e nada mais.

Antes que o pessoal tivesse tempo de acompanhar a especificação, outro padrão tomou o mundo de assalto: as [Agent Skills](https://agentskills.io). A promessa era combater o inchaço de contexto com divulgação progressiva. Ferramentas MCP poderiam ser substituídas pela combinação de skills e aplicações de linha de comando, pagando apenas uma fração do custo de contexto.

As pessoas apontaram esse momento como a morte do MCP: por que se dar ao trabalho de configurar servidores quando um simples arquivo Markdown e uma CLI dão conta do recado?

## Ainda não morreu

A batalha não estava totalmente perdida: existe um argumento forte para uso corporativo. É muito mais prático gerenciar um único servidor MCP para entregar conhecimento de produto ou da empresa do que gerenciar um repositório de skills e confiar que cada usuário vai mantê-las atualizadas. É por isso que sempre recomendo que times de produto entreguem pelo menos um servidor MCP: o de consulta de documentação.

O MCP mais bem-sucedido que segue essa cartilha é o [Developer Knowledge MCP](https://developers.google.com/knowledge/quickstart) do Google. Com ele, você tem acesso instantâneo a toda a documentação de Google Cloud, Go e vários outros produtos. Embora o Google também publique `google/skills` no GitHub, o Developer Knowledge MCP é uma interface muito mais ergonômica, já que você sempre tem certeza de que a documentação está atualizada.

Servidores de documentação provam que o MCP ainda tem valor real por si só, mesmo sem nenhuma extensão nova. O que transforma sobrevivência em um renascimento completo são duas novas adições à especificação: [MCP Apps](https://github.com/modelcontextprotocol/ext-apps) e [Skills over MCP](https://github.com/modelcontextprotocol/ext-skills).

## Aplicações portáteis com MCP Apps (SEP-1865)

Um MCP App, introduzido na Specification Enhancement Proposal SEP-1865, é uma ferramenta MCP que traz a sua própria interface de usuário. Além das ferramentas comuns, o servidor expõe um documento HTML como um recurso `ui://`. Quando a ferramenta roda, o host busca esse recurso e o renderiza em um iframe isolado, seja inline no chat, no painel lateral ou em tela cheia. Uma ponte JSON-RPC bidirecional permite que a interface chame o servidor MCP de volta, anexe contexto passivo ao seu próximo prompt ou envie uma mensagem diretamente para a conversa.

Explorei um modelo de interação parecido em [Criando Ferramentas Visuais com Antigravity UI Extensions]({{< ref "/posts/20261010-building-sidecars-and-ui-extensions-in-antigravity" >}}). Colocar áreas de trabalho visuais vivas ao lado do seu agente de programação muda a forma como você trabalha. Explicar um ajuste de layout, um erro de sprite ou uma edição de parágrafo apenas em texto é lento e impreciso. Sair do editor para abrir aplicativos externos e copiar capturas de tela quebra o seu fluxo. Quando a ferramenta visual vive dentro do editor e conversa direto com o agente em um clique, a colaboração fica muito mais natural.

O problema das Antigravity UI Extensions era que elas dependiam do modelo proprietário de sidecar do Antigravity. O MCP Apps traz essa mesma experiência, mas sobre um padrão portátil. O suporte a MCP Apps já está disponível em agentes de programação como o Claude e o Antigravity. Em vez de criar uma integração presa a um único editor, você constrói uma ferramenta visual portátil uma única vez sobre o MCP.

Para testar isso na prática, migrei três das minhas Antigravity UI Extensions para MCP Apps nativos, seguindo o mesmo modelo de interação:

- [**Speedgrapher**](https://github.com/danicat/speedgrapher) é meu assistente de escrita técnica e editor Markdown no painel lateral (estou escrevendo e revisando este artigo dentro dele). Ele roda como um único binário Go construído com o Go SDK para MCP. Junta um editor rich-text com lentes de legibilidade, AI slop e gramática, além de comentários de revisão inline que posso mandar de volta ao agente.
- [**Paint Studio**](https://github.com/danicat/agy-paint-studio) coloca um editor de imagens em múltiplas camadas com refinamento via Gemini Nano Banana bem ao lado do chat. Como imagens grandes não pertencem a payloads JSON-RPC, ele combina chamadas de controle MCP com um canal HTTP local para camadas binárias. Posso rabiscar um ícone ou ajustar um wireframe e enviar tudo direto para a conversa.
- [**Game Studio**](https://github.com/danicat/agy-game-studio) compila jogos 2D em Go e Ebitengine para WebAssembly e os executa ao vivo bem ao lado do chat. Sempre que algo parece estranho no gameplay, posso pausar, anotar o frame ou gravar um clipe de vídeo e mandar o relato do bug com os logs de console direto para o agente.

![Speedgrapher rodando como um MCP App nativo ao lado do chat do Antigravity durante a edição deste artigo](speedgrapher-mcp-app.png "Speedgrapher rodando como um MCP App nativo no painel lateral do Antigravity, editando e revisando este artigo bem ao lado do chat")

Trabalhar nos três lado a lado deixou claro que compartilhar o protocolo, por si só, não entrega uma experiência de uso coesa. Cada plugin tinha desenvolvido seu próprio layout, popups, estilo de ícone e jeito de mandar mensagens de volta ao chat. Para resolver isso, defini uma linguagem de design compartilhada para os meus plugins (o "Cat-Verse") e a salvei como uma skill pessoal: [`/cat-verse-design`](https://skills.danicat.dev/design/cat-verse-design/). Agora, qualquer novo plugin que eu criar pode carregar essa skill e já nascer com a cara da mesma família desde o primeiro dia.

Construir aplicativos reais sobre a SEP-1865 também expôs algumas arestas. O SDK oficial de MCP para Go ainda não tem os helpers tipados de UI que o TypeScript já oferece, e o Antigravity atualmente renderiza mensagens programáticas do chat como texto puro, em vez de exibir miniaturas de imagem inline.

Se você quiser criar o seu próprio MCP App, o Antigravity já traz skills integradas que cuidam de quase toda essa estrutura para você. Chame `/mcp-app-development` para configurar o recurso `ui://`, os metadados da ferramenta, a política de segurança de conteúdo e a ponte JSON-RPC, e `/plugin` para empacotar o servidor de forma limpa. Você também pode combiná-las com o plugin [Modern Web Guidance](https://github.com/GoogleChrome/modern-web-guidance) do Chrome (`/modern-web-guidance`) para seguir padrões atuais de HTML e CSS.

## Entregando Skills over MCP (SEP-2640)

A segunda metade da retomada vem da [SEP-2640](https://github.com/modelcontextprotocol/ext-skills). A Anthropic lançou recentemente o Skills over MCP em beta público para o Claude e o Claude Code, marcando a primeira grande adoção da extensão do lado dos clientes. No momento em que escrevo, o Antigravity ainda não tem suporte, então a adoção entre clientes ainda está no começo.

Em [O Guia Pragmático para Agent Skills]({{< ref "/posts/20260829-the-pragmatic-guide-to-agent-skills" >}}), escrevi sobre como instalar skills locais demais acaba recriando o mesmo problema de inchaço de contexto que vimos nos servidores MCP. A minha solução foi um [catálogo público de skills](https://skills.danicat.dev) combinado com a minha [CLI kungfu](https://github.com/danicat/kungfu) para carregamento de skills sob demanda (JIT). O Skills over MCP leva esse mesmo modelo de entrega centralizado e pronto para empresas diretamente para o protocolo MCP.

O design em si é bem entediante, e digo isso como um elogio: um bom design não precisa ser empolgante, precisa ser útil. Em vez de despejar instruções gigantes na sua janela de contexto na inicialização, os clientes buscam apenas metadados leves ao conectar e baixam a skill completa e seus arquivos de apoio sob demanda quando uma tarefa precisa deles. Os times param de correr atrás de pastas locais desatualizadas nos laptops dos desenvolvedores, ainda podem fixar uma versão específica por hash quando precisarem e conseguem entregar ferramentas, documentação viva e playbooks operacionais a partir de um único servidor MCP autoritativo.

## Conclusão

Junte MCP Apps e Skills over MCP, e o MCP passa a parecer muito mais útil do que os wrappers inchados de ferramentas de que todo mundo se cansou. O MCP Apps abre caminho para novas formas de experiência de desenvolvimento ao lado de agentes de programação, enquanto o Skills over MCP resolve a distribuição de skills nas empresas.

Ainda assim, o começo da história do MCP nos deixou uma lição dura: uma boa especificação nunca basta sozinha. O registro dinâmico de ferramentas estava na spec original desde o primeiro dia, mas o inchaço de contexto aconteceu do mesmo jeito porque clientes e desenvolvedores de MCP não o adotaram.

Se o MCP vai mesmo completar seu renascimento agora depende da comunidade. Desenvolvedores tanto do lado dos harnesses quanto do lado dos servidores MCP precisam adotar essas extensões. Se elas sobreviverem a esse teste no mundo real, o futuro parece promissor para o MCP.
