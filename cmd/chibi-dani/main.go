package main

import (
	"cmp"
	"context"
	_ "embed"
	"fmt"
	"log/slog"
	"os"
	"os/signal"
	"strings"
	"syscall"
	"time"

	"cloud.google.com/go/firestore"
	"github.com/firebase/genkit/go/ai"
	aix "github.com/firebase/genkit/go/ai/exp"
	"github.com/firebase/genkit/go/genkit"
	genkitx "github.com/firebase/genkit/go/genkit/exp"
	"github.com/firebase/genkit/go/plugins/googlecloud"
	"github.com/firebase/genkit/go/plugins/googlegenai"
	mwexp "github.com/firebase/genkit/go/plugins/middleware/exp"
	"github.com/firebase/genkit/go/plugins/server"
	"google.golang.org/genai"
)

//go:embed system_prompt.md
var baseSystemPrompt string

type readCorpusInput struct {
	Path string `json:"path" jsonschema_description:"Canonical danicat.dev URL or relative path from the Master Content Index (for example https://danicat.dev/posts/<slug>/, https://danicat.dev/about/, https://danicat.dev/events/, or https://danicat.dev/videos/)"`
}

func main() {
	if err := run(); err != nil {
		slog.Error("chibi-dani exited with error", "error", err)
		os.Exit(1)
	}
}

func run() error {
	ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGINT, syscall.SIGTERM)
	defer stop()

	projectID := strings.TrimSpace(os.Getenv("GOOGLE_CLOUD_PROJECT"))
	armorTemplate := strings.TrimSpace(os.Getenv("MODEL_ARMOR_TEMPLATE"))
	geminiAPIKey := strings.TrimSpace(os.Getenv("GEMINI_API_KEY"))
	if projectID == "" || armorTemplate == "" || geminiAPIKey == "" {
		return fmt.Errorf("GOOGLE_CLOUD_PROJECT, MODEL_ARMOR_TEMPLATE, and GEMINI_API_KEY are required")
	}
	decisionsThreshold, err := parseDecisionsThreshold(os.Getenv("DECISIONS_THRESHOLD"))
	if err != nil {
		return fmt.Errorf("invalid DECISIONS_THRESHOLD: %w", err)
	}
	port := cmp.Or(strings.TrimSpace(os.Getenv("PORT")), "8080")
	corpusBaseURL := cmp.Or(strings.TrimSpace(os.Getenv("CORPUS_BASE_URL")), defaultCorpusBaseURL)
	skillsLLMSURL := cmp.Or(strings.TrimSpace(os.Getenv("SKILLS_LLMS_URL")), defaultSkillsLLMSURL)
	defaultWebringURL := strings.TrimRight(corpusBaseURL, "/") + "/webring.json"
	webringURL := cmp.Or(strings.TrimSpace(os.Getenv("WEBRING_URL")), defaultWebringURL)
	refreshInterval := defaultCorpusRefreshInterval
	if rawRefresh := strings.TrimSpace(os.Getenv("CORPUS_REFRESH_INTERVAL")); rawRefresh != "" {
		parsed, err := time.ParseDuration(rawRefresh)
		if err != nil || parsed <= 0 {
			return fmt.Errorf("invalid CORPUS_REFRESH_INTERVAL %q: must be a positive duration", rawRefresh)
		}
		refreshInterval = parsed
	}
	firestoreCollection := cmp.Or(strings.TrimSpace(os.Getenv("FIRESTORE_COLLECTION")), "chibi_sessions")

	googlecloud.EnableGoogleCloudTelemetry(&googlecloud.GoogleCloudTelemetryOptions{
		ProjectID: projectID,
	})

	corpusStore, err := NewRemoteCorpusStore(ctx, corpusBaseURL,
		WithRefreshInterval(refreshInterval),
		WithSkillsLLMSURL(skillsLLMSURL),
		WithWebringURL(webringURL),
	)
	if err != nil {
		return fmt.Errorf("load corpus: %w", err)
	}

	decisionsMW, err := NewDecisionsMiddleware(DecisionsConfig{
		APIKey:    geminiAPIKey,
		Threshold: decisionsThreshold,
	})
	if err != nil {
		return fmt.Errorf("init decisions guard: %w", err)
	}

	armorMW, closeArmor, err := NewModelArmorMiddleware(ctx, armorTemplate)
	if err != nil {
		return fmt.Errorf("init model armor: %w", err)
	}
	defer func() {
		if closeErr := closeArmor(); closeErr != nil {
			slog.Warn("Model Armor close warning", "error", closeErr)
		}
	}()

	fsClient, err := firestore.NewClient(ctx, projectID)
	if err != nil {
		return fmt.Errorf("init firestore: %w", err)
	}
	defer func() {
		if closeErr := fsClient.Close(); closeErr != nil {
			slog.Warn("Firestore close warning", "error", closeErr)
		}
	}()

	g := genkit.Init(ctx,
		genkit.WithExperimental(),
		genkit.WithPlugins(&googlegenai.VertexAI{ProjectID: projectID, Location: "global"}),
	)

	readCorpus := genkit.DefineTool(g, "read_corpus",
		"Read the full markdown source of a published danicat.dev page listed in the Master Content Index.",
		func(_ *ai.ToolContext, in readCorpusInput) (string, error) {
			text, ok := corpusStore.Snapshot().Lookup(in.Path)
			if !ok {
				return fmt.Sprintf("page %q not found in published corpus", in.Path), nil
			}
			return text, nil
		},
	)
	searchWebring := defineSearchWebringTool(g, corpusStore.Snapshot)

	sessions := newBoundedSessionStore[any](defaultMaxSessions, defaultSessionTTL)
	chibi := genkitx.DefineAgent(g, "chibi-dani",
		aix.InlinePrompt{
			ai.WithModelName("vertexai/gemini-4-hydrogen"),
			ai.WithConfig(&genai.GenerateContentConfig{
				MaxOutputTokens: 3000,
				ThinkingConfig: &genai.ThinkingConfig{
					ThinkingLevel: genai.ThinkingLevelLow,
				},
			}),
			ai.WithSystemFn(func(ctx context.Context, _ any) (string, error) {
				c := corpusStore.Current(ctx)
				return strings.TrimSpace(baseSystemPrompt) + "\n" + c.PromptIndex, nil
			}),
			ai.WithMaxTurns(5),
			ai.WithTools(readCorpus, searchWebring),
			ai.WithUse(
				NewTelemetryMiddleware(fsClient, firestoreCollection),
				decisionsMW,
				armorMW,
				newPublicMaxTurnsMiddleware(),
				newPublicBudgetMiddleware(&mwexp.Budget{
					Scope: mwexp.BudgetScopeSession,
					Limit: ai.GenerationUsage{InputTokens: 500_000, OutputTokens: 24_000, ThoughtsTokens: 64_000},
				}),
				newPublicBudgetMiddleware(&mwexp.Budget{
					Scope: mwexp.BudgetScopeRun,
					Limit: ai.GenerationUsage{InputTokens: 160_000, OutputTokens: 3_000, ThoughtsTokens: 16_000},
				}),
			),
		},
		aix.WithSessionStore[any](sessions),
		aix.WithDescription[any]("Chibi Dani, grounded companion agent for danicat.dev"),
	)

	allowLocalhost := strings.EqualFold(strings.TrimSpace(os.Getenv("CHIBI_ALLOW_LOCALHOST")), "true")
	snap := corpusStore.Snapshot()
	slog.Info("Chibi Dani ready",
		"project", projectID,
		"corpus_base_url", corpusBaseURL,
		"refresh_interval", refreshInterval.String(),
		"posts", snap.PostCount,
		"sections", snap.SectionCount,
		"webring_posts", snap.WebringPostCount,
		"port", port,
		"allow_localhost", allowLocalhost,
	)

	mux := newHTTPMux(chibi.Name(), sessions, genkit.Handler(chibi), allowLocalhost)
	return server.Start(ctx, ":"+port, mux)
}

func defineSearchWebringTool(g *genkit.Genkit, getSnapshot func() *Corpus) ai.Tool {
	return genkit.DefineTool(g, "search_webring",
		"REQUIRED before mentioning, recommending, or linking any external DevRel blog post (glaforge.dev, atamel.dev, wietsevenema.eu, tomgreenaway.com). Always call this tool when a visitor asks about a language or stack Daniela has not written about (such as Java, .NET, LangChain4j, or Cloud Run networking) or when adding external companion reading.",
		func(_ *ai.ToolContext, in searchWebringInput) (string, error) {
			snap := getSnapshot()
			if snap == nil || snap.Webring == nil {
				return "DevRel webring index is not loaded.", nil
			}
			matches := snap.Webring.Search(in.Query, in.Author, in.Limit)
			return formatWebringSearchResults(in.Query, in.Author, matches), nil
		},
	)
}
