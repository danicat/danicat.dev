package main

import (
	"context"
	"fmt"
	"io"
	"log/slog"
	"net/http"
	"net/url"
	"regexp"
	"strings"
	"sync"
	"sync/atomic"
	"time"
)

const (
	defaultCorpusBaseURL         = "https://danicat.dev"
	defaultSkillsLLMSURL         = "https://skills.danicat.dev/llms.txt"
	defaultCorpusRefreshInterval = 24 * time.Hour
	defaultCorpusRetryBackoff    = 5 * time.Minute
	defaultCorpusFetchTimeout    = 20 * time.Second
	maxCorpusFileBytes           = 16 << 20
	skillsCorpusCacheKey         = "__skills_llms__"
	webringCorpusCacheKey        = "__webring_json__"
)

var (
	corpusPaths = []string{
		"/llms.txt",
		"/llms-full.txt",
		"/pt-br/llms-full.txt",
		"/ja/llms-full.txt",
	}
	llmsFullSectionRe = regexp.MustCompile(`(?m)^# [^\n]+\n\n- \*\*(?:Markdown|HTML) URL\*\*: (https?://[^\s]+)`)
)

// Corpus holds an immutable snapshot of published danicat.dev content and its prompt index.
type Corpus struct {
	Files            map[string]string
	PromptIndex      string
	Webring          *WebringIndex
	PostCount        int
	SectionCount     int
	WebringPostCount int
	LoadedAt         time.Time
}

// Lookup resolves a canonical URL, markdown URL, or relative path against the corpus snapshot.
func (c *Corpus) Lookup(raw string) (string, bool) {
	if c == nil {
		return "", false
	}
	key := normalizeCorpusKey(raw)
	if key == "" {
		return "", false
	}
	text, ok := c.Files[key]
	return text, ok
}

type cachedResource struct {
	etag         string
	lastModified string
	body         string
}

type fetchResult struct {
	path        string
	notModified bool
	entry       cachedResource
	err         error
}

// CorpusOption configures a remote CorpusStore.
type CorpusOption func(*CorpusStore)

// WithHTTPClient overrides the HTTP client used to fetch corpus endpoints.
func WithHTTPClient(client *http.Client) CorpusOption {
	return func(s *CorpusStore) {
		if client != nil {
			s.client = client
		}
	}
}

// WithRefreshInterval overrides how often the corpus checks for updates.
func WithRefreshInterval(interval time.Duration) CorpusOption {
	return func(s *CorpusStore) {
		if interval > 0 {
			s.refreshInterval = interval
		}
	}
}

// WithRetryBackoff overrides how long to wait before retrying a failed background refresh.
func WithRetryBackoff(backoff time.Duration) CorpusOption {
	return func(s *CorpusStore) {
		if backoff > 0 {
			s.retryBackoff = backoff
		}
	}
}

// WithNow overrides the clock function used for staleness checks and timestamps.
func WithNow(now func() time.Time) CorpusOption {
	return func(s *CorpusStore) {
		if now != nil {
			s.now = now
		}
	}
}

// WithSkillsLLMSURL configures an external skills catalog llms.txt URL to ingest alongside danicat.dev.
func WithSkillsLLMSURL(rawURL string) CorpusOption {
	return func(s *CorpusStore) {
		s.skillsLLMSURL = strings.TrimSpace(rawURL)
	}
}

// WithWebringURL configures the DevRel webring JSON URL to ingest alongside danicat.dev.
func WithWebringURL(rawURL string) CorpusOption {
	return func(s *CorpusStore) {
		s.webringURL = strings.TrimSpace(rawURL)
	}
}

// CorpusStore maintains a concurrency-safe, ETag-cached in-memory Corpus loaded from danicat.dev.
type CorpusStore struct {
	baseURL           string
	skillsLLMSURL     string
	webringURL        string
	client            *http.Client
	refreshInterval   time.Duration
	retryBackoff      time.Duration
	now               func() time.Time
	current           atomic.Pointer[Corpus]
	nextCheckUnixNano atomic.Int64
	mu                sync.Mutex
	cached            map[string]cachedResource
}

// NewRemoteCorpusStore preloads llms.txt and localized llms-full.txt bundles from baseURL.
func NewRemoteCorpusStore(ctx context.Context, baseURL string, opts ...CorpusOption) (*CorpusStore, error) {
	trimmed := strings.TrimRight(strings.TrimSpace(baseURL), "/")
	if trimmed == "" {
		return nil, fmt.Errorf("corpus base URL must not be empty")
	}
	parsed, err := url.Parse(trimmed)
	if err != nil || (parsed.Scheme != "http" && parsed.Scheme != "https") || parsed.Host == "" {
		return nil, fmt.Errorf("invalid corpus base URL %q", baseURL)
	}

	s := &CorpusStore{
		baseURL:         trimmed,
		client:          &http.Client{Timeout: defaultCorpusFetchTimeout},
		refreshInterval: defaultCorpusRefreshInterval,
		retryBackoff:    defaultCorpusRetryBackoff,
		now:             time.Now,
		cached:          make(map[string]cachedResource, len(corpusPaths)),
	}
	for _, opt := range opts {
		if opt != nil {
			opt(s)
		}
	}
	allowedOrigins := map[string]string{
		strings.ToLower(parsed.Host): strings.ToLower(parsed.Scheme),
	}
	if s.skillsLLMSURL != "" {
		skillsParsed, err := url.Parse(s.skillsLLMSURL)
		if err != nil || (skillsParsed.Scheme != "http" && skillsParsed.Scheme != "https") || skillsParsed.Host == "" {
			return nil, fmt.Errorf("invalid skills llms URL %q", s.skillsLLMSURL)
		}
		allowedOrigins[strings.ToLower(skillsParsed.Host)] = strings.ToLower(skillsParsed.Scheme)
	}
	if s.webringURL != "" {
		webringParsed, err := url.Parse(s.webringURL)
		if err != nil || (webringParsed.Scheme != "http" && webringParsed.Scheme != "https") || webringParsed.Host == "" {
			return nil, fmt.Errorf("invalid webring URL %q", s.webringURL)
		}
		allowedOrigins[strings.ToLower(webringParsed.Host)] = strings.ToLower(webringParsed.Scheme)
	}
	clientCopy := *s.client
	clientCopy.CheckRedirect = allowedOriginsCheckRedirect(allowedOrigins)
	s.client = &clientCopy

	initCtx, cancel := context.WithTimeout(ctx, defaultCorpusFetchTimeout)
	defer cancel()
	if _, err := s.refresh(initCtx); err != nil {
		return nil, fmt.Errorf("preload remote corpus: %w", err)
	}
	s.nextCheckUnixNano.Store(s.now().Add(s.refreshInterval).UnixNano())
	return s, nil
}

func allowedOriginsCheckRedirect(allowed map[string]string) func(*http.Request, []*http.Request) error {
	return func(req *http.Request, via []*http.Request) error {
		if len(via) >= 5 {
			return fmt.Errorf("stopped after 5 redirects")
		}
		expectedScheme, ok := allowed[strings.ToLower(req.URL.Host)]
		if !ok || !strings.EqualFold(req.URL.Scheme, expectedScheme) {
			return fmt.Errorf("refused redirect to disallowed target %s", req.URL.Redacted())
		}
		return nil
	}
}

// Snapshot returns the currently loaded Corpus snapshot without checking staleness.
func (s *CorpusStore) Snapshot() *Corpus {
	return s.current.Load()
}

// Current checks whether the refresh interval has elapsed, refreshes via ETag if needed,
// and returns the active Corpus snapshot.
func (s *CorpusStore) Current(ctx context.Context) *Corpus {
	s.RefreshIfStale(ctx)
	return s.current.Load()
}

// RefreshIfStale conditionally refreshes the corpus when the refresh interval has elapsed.
// When upstream returns 304 Not Modified, the existing snapshot pointer is preserved.
// If a refresh fails, the last known good snapshot stays active until retryBackoff elapses.
func (s *CorpusStore) RefreshIfStale(ctx context.Context) {
	if s.now().UnixNano() < s.nextCheckUnixNano.Load() {
		return
	}

	s.mu.Lock()
	defer s.mu.Unlock()

	if s.now().UnixNano() < s.nextCheckUnixNano.Load() {
		return
	}

	refreshCtx, cancel := context.WithTimeout(ctx, defaultCorpusFetchTimeout)
	defer cancel()

	changed, err := s.refresh(refreshCtx)
	if err != nil {
		slog.Error("corpus_refresh_failed", "error", err, "retry_in", s.retryBackoff)
		s.nextCheckUnixNano.Store(s.now().Add(s.retryBackoff).UnixNano())
		return
	}

	s.nextCheckUnixNano.Store(s.now().Add(s.refreshInterval).UnixNano())
	snap := s.current.Load()
	if !changed {
		slog.Info("corpus_refresh_unchanged", "posts", snap.PostCount, "sections", snap.SectionCount, "webring_posts", snap.WebringPostCount)
		return
	}
	slog.Info("corpus_refreshed", "posts", snap.PostCount, "sections", snap.SectionCount, "webring_posts", snap.WebringPostCount)
}

// refresh fetches all corpus paths concurrently. Caller must hold s.mu (or be in construction).
func (s *CorpusStore) refresh(ctx context.Context) (bool, error) {
	type target struct {
		key string
		url string
	}
	targets := make([]target, 0, len(corpusPaths)+2)
	for _, path := range corpusPaths {
		targets = append(targets, target{key: path, url: s.baseURL + path})
	}
	if s.skillsLLMSURL != "" {
		targets = append(targets, target{key: skillsCorpusCacheKey, url: s.skillsLLMSURL})
	}
	if s.webringURL != "" {
		targets = append(targets, target{key: webringCorpusCacheKey, url: s.webringURL})
	}

	results := make([]fetchResult, len(targets))
	var wg sync.WaitGroup
	for i, t := range targets {
		prev, hasPrev := s.cached[t.key]
		wg.Add(1)
		go func(idx int, key, rawURL string, cached cachedResource, ok bool) {
			defer wg.Done()
			results[idx] = s.fetchURL(ctx, key, rawURL, cached, ok)
		}(i, t.key, t.url, prev, hasPrev)
	}
	wg.Wait()

	allNotModified := true
	updatedCache := make(map[string]cachedResource, len(targets))
	for _, res := range results {
		if res.err != nil {
			return false, res.err
		}
		if !res.notModified {
			allNotModified = false
		}
		updatedCache[res.path] = res.entry
	}

	if allNotModified && s.current.Load() != nil {
		return false, nil
	}

	next, err := s.buildCorpus(updatedCache)
	if err != nil {
		return false, err
	}
	s.cached = updatedCache
	s.current.Store(next)
	return true, nil
}

func (s *CorpusStore) fetchURL(ctx context.Context, key, rawURL string, prev cachedResource, hasPrev bool) fetchResult {
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, rawURL, nil)
	if err != nil {
		return fetchResult{path: key, err: fmt.Errorf("build request for %s: %w", rawURL, err)}
	}
	if hasPrev && prev.body != "" {
		if prev.etag != "" {
			req.Header.Set("If-None-Match", prev.etag)
		} else if prev.lastModified != "" {
			req.Header.Set("If-Modified-Since", prev.lastModified)
		}
	}

	resp, err := s.client.Do(req)
	if err != nil {
		return fetchResult{path: key, err: fmt.Errorf("fetch %s: %w", rawURL, err)}
	}
	defer resp.Body.Close()

	switch resp.StatusCode {
	case http.StatusNotModified:
		if !hasPrev || prev.body == "" {
			return fetchResult{path: key, err: fmt.Errorf("unexpected 304 Not Modified without cached body for %s", rawURL)}
		}
		return fetchResult{path: key, notModified: true, entry: prev}
	case http.StatusOK:
		data, err := io.ReadAll(io.LimitReader(resp.Body, maxCorpusFileBytes+1))
		if err != nil {
			return fetchResult{path: key, err: fmt.Errorf("read %s: %w", rawURL, err)}
		}
		if len(data) > maxCorpusFileBytes {
			return fetchResult{path: key, err: fmt.Errorf("response for %s exceeds %d byte limit", rawURL, maxCorpusFileBytes)}
		}
		return fetchResult{
			path: key,
			entry: cachedResource{
				etag:         strings.TrimSpace(resp.Header.Get("ETag")),
				lastModified: strings.TrimSpace(resp.Header.Get("Last-Modified")),
				body:         string(data),
			},
		}
	default:
		return fetchResult{path: key, err: fmt.Errorf("unexpected status %d fetching %s", resp.StatusCode, rawURL)}
	}
}

func (s *CorpusStore) buildCorpus(resources map[string]cachedResource) (*Corpus, error) {
	llmsTxt := resources["/llms.txt"].body
	if strings.TrimSpace(llmsTxt) == "" {
		return nil, fmt.Errorf("empty /llms.txt response")
	}

	files := make(map[string]string)
	for _, fullPath := range corpusPaths[1:] {
		sections, err := parseLLMSFull(resources[fullPath].body)
		if err != nil {
			return nil, fmt.Errorf("parse %s: %w", fullPath, err)
		}
		for k, v := range sections {
			files[k] = v
		}
	}

	postCount := 0
	for k := range files {
		if strings.HasPrefix(k, "posts/") {
			postCount++
		}
	}

	skillsLLMS := strings.TrimSpace(resources[skillsCorpusCacheKey].body)
	if skillsLLMS != "" {
		files["skills"] = skillsLLMS
	}

	var webring *WebringIndex
	if s.webringURL != "" {
		parsedWebring, err := parseWebringJSON(resources[webringCorpusCacheKey].body)
		if err != nil {
			return nil, fmt.Errorf("parse webring %s: %w", s.webringURL, err)
		}
		webring = parsedWebring
	}

	return &Corpus{
		Files:            files,
		PromptIndex:      formatPromptIndexFromLLMS(llmsTxt, skillsLLMS),
		Webring:          webring,
		PostCount:        postCount,
		SectionCount:     len(files),
		WebringPostCount: webring.PostCount(),
		LoadedAt:         s.now(),
	}, nil
}

func normalizeCorpusKey(raw string) string {
	s := strings.TrimSpace(raw)
	if s == "" {
		return ""
	}
	if u, err := url.Parse(s); err == nil && (u.Scheme == "http" || u.Scheme == "https") {
		s = u.Path
	} else if idx := strings.IndexAny(s, "?#"); idx >= 0 {
		s = s[:idx]
	}
	s = strings.TrimPrefix(s, "/")
	s = strings.TrimSuffix(s, "/index.md")
	s = strings.TrimSuffix(s, "index.md")
	s = strings.TrimSuffix(s, "/")
	return s
}

func formatPromptIndexFromLLMS(llmsTxt, skillsLLMS string) string {
	cleaned := strings.ReplaceAll(strings.TrimSpace(llmsTxt), "/index.md)", "/)")
	var b strings.Builder
	b.WriteString("\n## Master Content Index (Synced From danicat.dev/llms.txt)\n")
	b.WriteString("Call `read_corpus` with any listed URL or path (prepend `/pt-br/` or `/ja/` for Portuguese or Japanese editions) before quoting technical details, talks, videos, or projects.\n\n")
	b.WriteString(cleaned)
	if trimmedSkills := strings.TrimSpace(skillsLLMS); trimmedSkills != "" {
		b.WriteString("\n\n## Agent Skills Catalog (Synced From skills.danicat.dev/llms.txt)\n")
		b.WriteString(trimmedSkills)
	}
	return b.String()
}

func parseLLMSFull(raw string) (map[string]string, error) {
	normalized := strings.ReplaceAll(raw, "\r\n", "\n")
	matches := llmsFullSectionRe.FindAllStringSubmatchIndex(normalized, -1)
	if len(matches) == 0 {
		return nil, fmt.Errorf("no sections found in llms-full.txt")
	}

	sections := make(map[string]string, len(matches))
	for i, m := range matches {
		start := m[0]
		end := len(normalized)
		if i+1 < len(matches) {
			end = matches[i+1][0]
		}
		rawURL := normalized[m[2]:m[3]]
		key := normalizeCorpusKey(rawURL)
		if key == "" {
			continue
		}
		section := strings.TrimSpace(normalized[start:end])
		if before, ok := strings.CutSuffix(section, "\n---"); ok {
			section = strings.TrimSpace(before)
		}
		sections[key] = section
	}
	if len(sections) == 0 {
		return nil, fmt.Errorf("no valid section keys parsed from llms-full.txt")
	}
	return sections, nil
}
