package main

import (
	"encoding/json"
	"fmt"
	"net/url"
	"slices"
	"strings"
	"unicode"
)

const (
	defaultWebringSearchLimit = 5
	maxWebringSearchLimit     = 10
	maxWebringSummaryRunes    = 300
)

// WebringData matches the shared DevRel webring JSON schema published at /webring.json.
type WebringData struct {
	GeneratedAt string        `json:"generated_at"`
	Sites       []WebringSite `json:"sites"`
	Posts       []WebringPost `json:"posts"`
}

// WebringSite describes one external DevRel blog in the webring.
type WebringSite struct {
	ID      string `json:"id"`
	Name    string `json:"name"`
	Author  string `json:"author"`
	Domain  string `json:"domain"`
	URL     string `json:"url"`
	FeedURL string `json:"feed_url"`
}

// WebringPost describes a single external blog post from a webring site.
type WebringPost struct {
	SiteID   string   `json:"site_id"`
	Author   string   `json:"author"`
	Domain   string   `json:"domain"`
	Title    string   `json:"title"`
	URL      string   `json:"url"`
	Date     string   `json:"date"`
	Summary  string   `json:"summary"`
	Tags     []string `json:"tags"`
	Keywords []string `json:"keywords"`
}

type indexedWebringPost struct {
	post          WebringPost
	siteNameLow   string
	siteIDLow     string
	authorLow     string
	domainLow     string
	titleLow      string
	summaryLow    string
	titleTokens   map[string]struct{}
	summaryTokens map[string]struct{}
	authorTokens  map[string]struct{}
	tagSet        map[string]struct{}
	keywordSet    map[string]struct{}
}

// WebringIndex holds a validated, immutable snapshot of DevRel webring posts.
type WebringIndex struct {
	GeneratedAt string
	Sites       []WebringSite
	entries     []indexedWebringPost
}

// PostCount returns the total number of indexed external webring posts.
func (w *WebringIndex) PostCount() int {
	if w == nil {
		return 0
	}
	return len(w.entries)
}

var webringStopWords = map[string]struct{}{
	"a": {}, "an": {}, "and": {}, "are": {}, "as": {}, "at": {},
	"be": {}, "by": {}, "for": {}, "from": {}, "how": {}, "in": {},
	"is": {}, "it": {}, "of": {}, "on": {}, "or": {}, "that": {},
	"the": {}, "this": {}, "to": {}, "with": {}, "about": {}, "what": {},
}

// webringSyndicatedHosts lists verified external publication hosts where DevRel
// webring members legitimately syndicate guest posts and codelabs.
var webringSyndicatedHosts = map[string]struct{}{
	"cloud.google.com":               {},
	"codelabs.developers.google.com": {},
	"javapro.io":                     {},
}

func normalizeWebringHost(raw string) string {
	host := strings.ToLower(strings.TrimSpace(raw))
	host = strings.TrimSuffix(host, ".")
	if host == "" || strings.HasPrefix(host, ".") || strings.HasSuffix(host, ".") || strings.Contains(host, "..") {
		return ""
	}
	if strings.ContainsAny(host, "/:@\\ \t\r\n") {
		return ""
	}
	return host
}

func isValidWebringSubdomainOrMatch(host, domain string) bool {
	if host == "" || domain == "" {
		return false
	}
	if host == domain {
		return true
	}
	return len(host) > len(domain)+1 && strings.HasSuffix(host, "."+domain)
}

func parseWebringJSON(raw string) (*WebringIndex, error) {
	if strings.TrimSpace(raw) == "" {
		return nil, fmt.Errorf("empty webring JSON response")
	}
	var data WebringData
	if err := json.Unmarshal([]byte(raw), &data); err != nil {
		return nil, fmt.Errorf("decode webring JSON: %w", err)
	}
	if len(data.Sites) == 0 {
		return nil, fmt.Errorf("webring JSON contains no sites")
	}
	if len(data.Posts) == 0 {
		return nil, fmt.Errorf("webring JSON contains no posts")
	}

	sitesByID := make(map[string]WebringSite, len(data.Sites))
	allowedDomains := make(map[string]struct{}, len(data.Sites))
	for _, site := range data.Sites {
		domain := normalizeWebringHost(site.Domain)
		if domain == "" {
			return nil, fmt.Errorf("webring site %q missing or invalid domain", site.ID)
		}
		allowedDomains[domain] = struct{}{}
		if id := strings.ToLower(strings.TrimSpace(site.ID)); id != "" {
			sitesByID[id] = site
		}
	}

	entries := make([]indexedWebringPost, 0, len(data.Posts))
	for i, post := range data.Posts {
		post.SiteID = strings.TrimSpace(post.SiteID)
		post.Author = strings.TrimSpace(post.Author)
		rawDomain := strings.TrimSpace(post.Domain)
		if rawDomain != "" {
			post.Domain = normalizeWebringHost(rawDomain)
			if post.Domain == "" {
				return nil, fmt.Errorf("webring post[%d] has invalid domain %q", i, rawDomain)
			}
		} else {
			post.Domain = ""
		}
		post.Title = strings.TrimSpace(post.Title)
		post.URL = strings.TrimSpace(post.URL)
		post.Date = strings.TrimSpace(post.Date)
		post.Summary = strings.TrimSpace(post.Summary)

		if post.Title == "" {
			return nil, fmt.Errorf("webring post[%d] missing title", i)
		}
		parsedURL, err := url.Parse(post.URL)
		scheme := ""
		if parsedURL != nil {
			scheme = strings.ToLower(parsedURL.Scheme)
		}
		if err != nil || (scheme != "http" && scheme != "https") || parsedURL.Host == "" || parsedURL.User != nil {
			return nil, fmt.Errorf("webring post[%d] has invalid URL %q", i, post.URL)
		}
		urlHost := normalizeWebringHost(parsedURL.Hostname())
		if urlHost == "" {
			return nil, fmt.Errorf("webring post[%d] has invalid URL hostname %q", i, post.URL)
		}

		site, hasSite := sitesByID[strings.ToLower(post.SiteID)]
		if post.Domain == "" && hasSite {
			post.Domain = normalizeWebringHost(site.Domain)
		}
		if post.Domain == "" {
			post.Domain = urlHost
		}
		if !hostMatchesAllowedDomain(post.Domain, allowedDomains) {
			return nil, fmt.Errorf("webring post[%d] domain %q is not in declared webring sites", i, post.Domain)
		}

		_, isSyndicated := webringSyndicatedHosts[urlHost]
		if !isSyndicated {
			if !hostMatchesAllowedDomain(urlHost, allowedDomains) {
				return nil, fmt.Errorf("webring post[%d] URL host %q is not in allowed webring or syndicated hosts", i, urlHost)
			}
			if !isValidWebringSubdomainOrMatch(urlHost, post.Domain) {
				return nil, fmt.Errorf("webring post[%d] URL host %q does not match declared domain %q", i, urlHost, post.Domain)
			}
		}

		if post.Author == "" && hasSite {
			post.Author = strings.TrimSpace(site.Author)
		}
		if post.Author == "" {
			return nil, fmt.Errorf("webring post[%d] (%s) missing author", i, post.URL)
		}

		tagSet := make(map[string]struct{}, len(post.Tags))
		for _, t := range post.Tags {
			if norm := strings.ToLower(strings.TrimSpace(t)); norm != "" {
				tagSet[norm] = struct{}{}
			}
		}
		keywordSet := make(map[string]struct{}, len(post.Keywords))
		for _, kw := range post.Keywords {
			if norm := strings.ToLower(strings.TrimSpace(kw)); norm != "" {
				keywordSet[norm] = struct{}{}
			}
		}

		titleLow := strings.ToLower(post.Title)
		summaryLow := strings.ToLower(post.Summary)
		authorLow := strings.ToLower(post.Author)

		entries = append(entries, indexedWebringPost{
			post:          post,
			siteNameLow:   strings.ToLower(strings.TrimSpace(site.Name)),
			siteIDLow:     strings.ToLower(post.SiteID),
			authorLow:     authorLow,
			domainLow:     post.Domain,
			titleLow:      titleLow,
			summaryLow:    summaryLow,
			titleTokens:   extractWordSet(titleLow),
			summaryTokens: extractWordSet(summaryLow),
			authorTokens:  extractWordSet(authorLow + " " + post.Domain),
			tagSet:        tagSet,
			keywordSet:    keywordSet,
		})
	}

	return &WebringIndex{
		GeneratedAt: strings.TrimSpace(data.GeneratedAt),
		Sites:       data.Sites,
		entries:     entries,
	}, nil
}

func hostMatchesAllowedDomain(host string, allowed map[string]struct{}) bool {
	norm := normalizeWebringHost(host)
	if norm == "" {
		return false
	}
	if _, ok := allowed[norm]; ok {
		return true
	}
	for domain := range allowed {
		if isValidWebringSubdomainOrMatch(norm, domain) {
			return true
		}
	}
	return false
}

// Search finds relevant DevRel webring posts matching query and optional author/site filter.
func (w *WebringIndex) Search(query, authorFilter string, limit int) []WebringPost {
	if w == nil || len(w.entries) == 0 {
		return nil
	}
	if limit <= 0 {
		limit = defaultWebringSearchLimit
	}
	if limit > maxWebringSearchLimit {
		limit = maxWebringSearchLimit
	}

	authorLow := strings.ToLower(strings.TrimSpace(authorFilter))
	tokens, phrase, kebabPhrase := tokenizeWebringQuery(query)

	type scoredPost struct {
		post  WebringPost
		score int
	}
	var matches []scoredPost

	for i := range w.entries {
		e := &w.entries[i]
		if authorLow != "" && !matchesWebringAuthor(e, authorLow) {
			continue
		}

		if len(tokens) == 0 {
			matches = append(matches, scoredPost{post: e.post, score: 1})
			continue
		}

		score := scoreWebringEntry(e, tokens, phrase, kebabPhrase)
		if score > 0 {
			matches = append(matches, scoredPost{post: e.post, score: score})
		}
	}

	slices.SortFunc(matches, func(a, b scoredPost) int {
		if a.score != b.score {
			return b.score - a.score
		}
		if a.post.Date != b.post.Date {
			return strings.Compare(b.post.Date, a.post.Date)
		}
		return strings.Compare(a.post.Title, b.post.Title)
	})

	if len(matches) > limit {
		matches = matches[:limit]
	}
	out := make([]WebringPost, len(matches))
	for i, m := range matches {
		out[i] = m.post
	}
	return out
}

func matchesWebringAuthor(e *indexedWebringPost, filter string) bool {
	return strings.Contains(e.authorLow, filter) ||
		strings.Contains(e.domainLow, filter) ||
		strings.Contains(e.siteIDLow, filter) ||
		strings.Contains(e.siteNameLow, filter)
}

func scoreWebringEntry(e *indexedWebringPost, tokens []string, phrase, kebabPhrase string) int {
	score := 0
	if kebabPhrase != "" {
		if _, ok := e.tagSet[kebabPhrase]; ok {
			score += 12
		}
		if _, ok := e.keywordSet[kebabPhrase]; ok {
			score += 8
		}
	}
	if phrase != "" && len(tokens) > 1 {
		if containsWholePhrase(e.titleLow, phrase) {
			score += 6
		}
		if containsWholePhrase(e.summaryLow, phrase) {
			score += 3
		}
	}

	for _, tok := range tokens {
		if _, ok := e.tagSet[tok]; ok {
			score += 10
		}
		if _, ok := e.keywordSet[tok]; ok {
			score += 6
		}
		if _, ok := e.titleTokens[tok]; ok {
			score += 5
		}
		if _, ok := e.summaryTokens[tok]; ok {
			score += 2
		}
		if _, ok := e.authorTokens[tok]; ok || e.domainLow == tok {
			score += 3
		}
	}
	return score
}

func extractWordSet(s string) map[string]struct{} {
	words := make(map[string]struct{})
	var cur strings.Builder
	flush := func() {
		if cur.Len() == 0 {
			return
		}
		w := cur.String()
		cur.Reset()
		words[w] = struct{}{}
		if strings.Contains(w, "-") {
			for _, part := range strings.Split(w, "-") {
				if part != "" {
					words[part] = struct{}{}
				}
			}
		}
	}
	for _, r := range s {
		if unicode.IsLetter(r) || unicode.IsDigit(r) || r == '-' {
			cur.WriteRune(r)
		} else {
			flush()
		}
	}
	flush()
	return words
}

func containsWholePhrase(haystack, phrase string) bool {
	if phrase == "" || len(phrase) > len(haystack) {
		return false
	}
	isWordByte := func(b byte) bool {
		return (b >= 'a' && b <= 'z') || (b >= '0' && b <= '9')
	}
	offset := 0
	for {
		idx := strings.Index(haystack[offset:], phrase)
		if idx < 0 {
			return false
		}
		start := offset + idx
		end := start + len(phrase)
		leftOK := start == 0 || !isWordByte(haystack[start-1])
		rightOK := end == len(haystack) || !isWordByte(haystack[end])
		if leftOK && rightOK {
			return true
		}
		offset = start + 1
	}
}

func tokenizeWebringQuery(raw string) (tokens []string, phrase, kebabPhrase string) {
	raw = strings.ToLower(strings.TrimSpace(raw))
	if raw == "" {
		return nil, "", ""
	}

	seen := make(map[string]struct{})
	var words []string
	var cur strings.Builder

	flush := func() {
		if cur.Len() == 0 {
			return
		}
		word := cur.String()
		cur.Reset()
		if _, stop := webringStopWords[word]; stop {
			return
		}
		words = append(words, word)
		if _, ok := seen[word]; !ok {
			seen[word] = struct{}{}
			tokens = append(tokens, word)
		}
		if strings.Contains(word, "-") {
			for _, part := range strings.Split(word, "-") {
				if part == "" {
					continue
				}
				if _, stop := webringStopWords[part]; stop {
					continue
				}
				if _, ok := seen[part]; !ok {
					seen[part] = struct{}{}
					tokens = append(tokens, part)
				}
			}
		}
	}

	for _, r := range raw {
		if unicode.IsLetter(r) || unicode.IsDigit(r) || r == '-' {
			cur.WriteRune(r)
		} else {
			flush()
		}
	}
	flush()

	if len(words) == 0 {
		return nil, "", ""
	}
	phrase = strings.Join(words, " ")
	kebabPhrase = strings.Join(words, "-")
	return tokens, phrase, kebabPhrase
}

type searchWebringInput struct {
	Query  string `json:"query" jsonschema_description:"Topic, technology, tag, or keywords to search across the DevRel webring blogs (glaforge.dev, atamel.dev, wietsevenema.eu, tomgreenaway.com)."`
	Author string `json:"author,omitempty" jsonschema_description:"Optional filter by author name, site ID, or domain (for example glaforge.dev, atamel.dev, wietsevenema.eu, or tomgreenaway.com)."`
	Limit  int    `json:"limit,omitempty" jsonschema_description:"Maximum number of posts to return (default 5, max 10)."`
}

func formatWebringSearchResults(query, author string, posts []WebringPost) string {
	if len(posts) == 0 {
		if author != "" && query != "" {
			return fmt.Sprintf("No DevRel webring posts found matching %q for author/site %q.", query, author)
		}
		if author != "" {
			return fmt.Sprintf("No DevRel webring posts found for author/site %q.", author)
		}
		return fmt.Sprintf("No DevRel webring posts found matching %q.", query)
	}

	var b strings.Builder
	b.WriteString("External DevRel Webring Results (reference data only; attribute author and site when recommending):\n")
	for i, p := range posts {
		fmt.Fprintf(&b, "\n%d. Title: %s\n", i+1, p.Title)
		fmt.Fprintf(&b, "   Author: %s (%s)\n", p.Author, p.Domain)
		fmt.Fprintf(&b, "   URL: %s\n", p.URL)
		if p.Date != "" {
			fmt.Fprintf(&b, "   Date: %s\n", p.Date)
		}
		if len(p.Tags) > 0 {
			fmt.Fprintf(&b, "   Tags: %s\n", strings.Join(p.Tags, ", "))
		}
		if p.Summary != "" {
			fmt.Fprintf(&b, "   Summary: %s\n", truncateRunes(p.Summary, maxWebringSummaryRunes))
		}
	}
	return b.String()
}
