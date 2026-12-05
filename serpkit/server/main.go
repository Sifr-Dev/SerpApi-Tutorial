// Command fixtured serves recorded SerpApi-style search responses over HTTP so that
// clients and conformance runners can be exercised without an API key and without
// touching the live service. It is stdlib only.
package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"log"
	"net/http"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"sync"
	"time"
)

const (
	defaultAddr     = "127.0.0.1:8099"
	rateLimitWindow = time.Minute
)

// state holds everything the control endpoint can change, so a test can drive the
// server into a rate limited or slow state deterministically.
type state struct {
	mu             sync.Mutex
	fixtures       string
	rateLimitAfter int
	latency        time.Duration
	counts         map[string]int
}

func (s *state) hit(key string) int {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.counts[key]++
	return s.counts[key]
}

func (s *state) snapshot() (int, time.Duration) {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.rateLimitAfter, s.latency
}

func (s *state) load(rel string, into any) error {
	b, err := os.ReadFile(filepath.Join(s.fixtures, rel))
	if err != nil {
		return err
	}
	return json.Unmarshal(b, into)
}

func writeJSON(w http.ResponseWriter, status int, body any) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.WriteHeader(status)
	enc := json.NewEncoder(w)
	enc.SetEscapeHTML(false)
	_ = enc.Encode(body)
}

// fixtureHost is the placeholder host written into the recorded fixtures. Absolute
// links (pagination.next, search_metadata.json_endpoint) are rewritten to the host
// the request actually arrived on, so the same fixtures work on any port.
const fixtureHost = "http://fixture.local"

func writeFixture(w http.ResponseWriter, r *http.Request, status int, path string) {
	b, err := os.ReadFile(path)
	if err != nil {
		writeJSON(w, http.StatusInternalServerError, map[string]any{"error": "fixture missing: " + path})
		return
	}
	body := strings.ReplaceAll(string(b), fixtureHost, "http://"+r.Host)
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.WriteHeader(status)
	_, _ = w.Write([]byte(body))
}

func errBody(s *state, rel string, fallback string) map[string]any {
	var body map[string]any
	if err := s.load(filepath.Join("errors", rel), &body); err != nil {
		return map[string]any{"error": fallback}
	}
	return body
}

func main() {
	addr := flag.String("addr", defaultAddr, "address to listen on")
	fixtures := flag.String("fixtures", "../fixtures", "directory holding the recorded fixtures")
	verbose := flag.Bool("v", false, "log every request")
	flag.Parse()

	s := &state{fixtures: *fixtures, counts: map[string]int{}}

	mux := http.NewServeMux()
	mux.HandleFunc("/healthz", func(w http.ResponseWriter, r *http.Request) {
		writeJSON(w, http.StatusOK, map[string]string{"status": "ok"})
	})

	mux.HandleFunc("/search.json", func(w http.ResponseWriter, r *http.Request) {
		s.handleSearch(w, r, *verbose)
	})
	mux.HandleFunc("/search_archive.json", func(w http.ResponseWriter, r *http.Request) {
		s.handleArchive(w, r, *verbose)
	})
	mux.HandleFunc("/searches/", func(w http.ResponseWriter, r *http.Request) {
		s.handleSearchResource(w, r, *verbose)
	})
	mux.HandleFunc("/__control", func(w http.ResponseWriter, r *http.Request) {
		s.handleControl(w, r)
	})

	srv := &http.Server{Addr: *addr, Handler: mux, ReadHeaderTimeout: 5 * time.Second}
	log.Printf("fixtured listening on http://%s, fixtures %s", *addr, *fixtures)
	if err := srv.ListenAndServe(); err != nil && err != http.ErrServerClosed {
		log.Fatal(err)
	}
}

func (s *state) handleControl(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		writeJSON(w, http.StatusMethodNotAllowed, map[string]string{"error": "POST only"})
		return
	}
	var req struct {
		Reset          bool `json:"reset"`
		RateLimitAfter *int `json:"rate_limit_after"`
		LatencyMS      *int `json:"latency_ms"`
	}
	if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
		writeJSON(w, http.StatusBadRequest, map[string]string{"error": err.Error()})
		return
	}
	s.mu.Lock()
	if req.Reset {
		s.counts = map[string]int{}
	}
	if req.RateLimitAfter != nil {
		s.rateLimitAfter = *req.RateLimitAfter
	}
	if req.LatencyMS != nil {
		s.latency = time.Duration(*req.LatencyMS) * time.Millisecond
	}
	after, lat := s.rateLimitAfter, s.latency
	s.mu.Unlock()
	writeJSON(w, http.StatusOK, map[string]any{"rate_limit_after": after, "latency_ms": lat.Milliseconds()})
}

// checkCommon applies the rules every endpoint shares: latency, key, rate limit.
// It reports whether the response has already been written.
func (s *state) checkCommon(w http.ResponseWriter, r *http.Request) bool {
	_, latency := s.snapshot()
	if latency > 0 {
		time.Sleep(latency)
	}
	q := r.URL.Query()
	key := q.Get("api_key")
	if key == "" || key == "bad-key" {
		writeJSON(w, http.StatusUnauthorized, errBody(s, "invalid_key.json", "Invalid API key."))
		return true
	}
	after, _ := s.snapshot()
	if after > 0 && s.hit(key) > after {
		w.Header().Set("Retry-After", "60")
		writeJSON(w, http.StatusTooManyRequests, errBody(s, "rate_limited.json", "Too many requests."))
		return true
	}
	return false
}

func (s *state) handleSearch(w http.ResponseWriter, r *http.Request, verbose bool) {
	if verbose {
		log.Printf("GET %s", r.URL.String())
	}
	if s.checkCommon(w, r) {
		return
	}
	q := r.URL.Query()
	engine := q.Get("engine")
	if engine == "" {
		engine = "google"
	}
	switch engine {
	case "google", "google_light":
	default:
		writeJSON(w, http.StatusBadRequest, errBody(s, "unknown_engine.json", "Unsupported search engine."))
		return
	}
	query := strings.TrimSpace(q.Get("q"))
	if query == "" {
		writeJSON(w, http.StatusBadRequest, errBody(s, "missing_query.json", "Missing query `q` parameter."))
		return
	}
	start := 0
	if raw := q.Get("start"); raw != "" {
		n, err := strconv.Atoi(raw)
		if err != nil || n < 0 || n%10 != 0 {
			writeJSON(w, http.StatusBadRequest, map[string]any{
				"error": "Invalid `start` parameter. It must be a non negative multiple of 10.",
			})
			return
		}
		start = n
	}

	rel, total, ok := s.pageFor(query, start)
	if !ok {
		// A query with no recorded page answers the way the live service documents for a
		// query with no results: HTTP 200 and a top level error key, not a 4xx.
		writeFixture(w, r, http.StatusOK, filepath.Join(s.fixtures, "errors", "no_results_200.json"))
		return
	}
	if start >= total {
		body := map[string]any{
			"search_metadata":    map[string]any{"id": "6a1f2c9d4e8b7a3c5d1e0f94", "status": "Success"},
			"search_parameters":  map[string]any{"engine": engine, "q": query, "start": start},
			"search_information": map[string]any{"query_displayed": query, "total_results": total},
			"organic_results":    []any{},
			"pagination": map[string]any{
				"current":  start/10 + 1,
				"next":     nil,
				"previous": fmt.Sprintf("http://fixture.local/search.json?engine=%s&q=%s&start=%d", engine, urlQuery(query), start-10),
			},
		}
		writeJSON(w, http.StatusOK, body)
		return
	}
	writeFixture(w, r, http.StatusOK, filepath.Join(s.fixtures, rel))
}

func urlQuery(s string) string {
	r := strings.NewReplacer(" ", "+")
	return r.Replace(s)
}

// pageFor maps a (query, start) pair onto a recorded page file.
func (s *state) pageFor(query string, start int) (string, int, bool) {
	switch query {
	case "coffee auckland":
		if start == 0 {
			return "google/coffee_auckland_start_0.json", 20, true
		}
		if start == 10 {
			return "google/coffee_auckland_start_10.json", 20, true
		}
		return "google/coffee_auckland_start_0.json", 20, true
	case "مقاهي القاهرة":
		return "google/cairo_cafes_start_0.json", 5, true
	}
	return "", 0, false
}

func (s *state) handleArchive(w http.ResponseWriter, r *http.Request, verbose bool) {
	if verbose {
		log.Printf("GET %s", r.URL.String())
	}
	if s.checkCommon(w, r) {
		return
	}
	id := r.URL.Query().Get("search_id")
	if id == "" {
		writeJSON(w, http.StatusBadRequest, map[string]any{"error": "Missing `search_id` parameter."})
		return
	}
	s.serveArchive(w, r, id)
}

func (s *state) handleSearchResource(w http.ResponseWriter, r *http.Request, verbose bool) {
	if verbose {
		log.Printf("GET %s", r.URL.String())
	}
	if s.checkCommon(w, r) {
		return
	}
	rest := strings.TrimPrefix(r.URL.Path, "/searches/")
	id := strings.TrimSuffix(rest, ".json")
	if strings.HasSuffix(rest, ".html") {
		writeJSON(w, http.StatusNotFound, map[string]any{"error": "No raw HTML recorded for this search."})
		return
	}
	s.serveArchive(w, r, id)
}

func (s *state) serveArchive(w http.ResponseWriter, r *http.Request, id string) {
	// The documented code for a search that was archived and has since expired is 410,
	// not 404: 404 means the id never existed.
	if strings.HasPrefix(id, "expired") {
		writeJSON(w, http.StatusGone, errBody(s, "search_expired.json", "The search expired."))
		return
	}
	path := filepath.Join(s.fixtures, "archive", id+".json")
	if _, err := os.Stat(path); err != nil {
		writeJSON(w, http.StatusNotFound, errBody(s, "search_id_not_found.json", "Search ID not found."))
		return
	}
	writeFixture(w, r, http.StatusOK, path)
}
