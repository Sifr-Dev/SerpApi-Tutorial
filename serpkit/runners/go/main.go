// Command run executes the language neutral contract spec against the fixture
// server using this language's client.
package main

import (
	"bytes"
	"encoding/json"
	"flag"
	"fmt"
	"net/http"
	"os"
	"strconv"
	"time"
)

type Assertion struct {
	Path     string `json:"path"`
	Eq       any    `json:"eq"`
	Ne       any    `json:"ne"`
	Exists   *bool  `json:"exists"`
	Length   *int   `json:"length"`
	Contains string `json:"contains"`
	Matches  string `json:"matches"`
}

type Case struct {
	ID       string  `json:"id"`
	Title    string  `json:"title"`
	Kind     string  `json:"kind"`
	Request  Request `json:"request"`
	Setup    Setup   `json:"setup"`
	Attempts int     `json:"attempts"`
	MaxPages int     `json:"max_pages"`
	Expect   struct {
		Assert []Assertion `json:"assert"`
	} `json:"expect"`
}

type Request struct {
	Method string         `json:"method"`
	Path   string         `json:"path"`
	Query  map[string]any `json:"query"`
}

type Setup struct {
	Control *control `json:"control"`
}

type Spec struct {
	Name  string `json:"name"`
	Setup Setup  `json:"setup"`
	Cases []Case `json:"cases"`
}

type Failure struct {
	Case   string `json:"case"`
	Reason string `json:"reason"`
}

type Report struct {
	Runner  string    `json:"runner"`
	Mutant  string    `json:"mutant,omitempty"`
	Total   int       `json:"total"`
	Passed  int       `json:"passed"`
	Failed  int       `json:"failed"`
	Failure []Failure `json:"failures"`
}

func main() {
	specPath := flag.String("spec", "../../spec/cases.json", "path to the contract spec")
	baseURL := flag.String("server", "http://127.0.0.1:8099", "base URL of the fixture server")
	mutant := flag.String("mutant", "", "run a deliberately broken client variant")
	only := flag.String("only", "", "run a single case id")
	verbose := flag.Bool("v", false, "print one line per case")
	flag.Parse()

	raw, err := os.ReadFile(*specPath)
	if err != nil {
		fmt.Fprintf(os.Stderr, "read spec: %v\n", err)
		os.Exit(2)
	}
	var spec Spec
	if err := json.Unmarshal(raw, &spec); err != nil {
		fmt.Fprintf(os.Stderr, "parse spec: %v\n", err)
		os.Exit(2)
	}

	if spec.Setup.Control != nil {
		applyControl(*baseURL, spec.Setup.Control)
	}
	c := NewClient(*baseURL, *mutant)
	rep := Report{Runner: "go", Mutant: *mutant, Failure: []Failure{}}
	for _, cs := range spec.Cases {
		if *only != "" && cs.ID != *only {
			continue
		}
		rep.Total++
		reasons := runCase(c, *baseURL, cs, spec.Setup.Control)
		if len(reasons) == 0 {
			rep.Passed++
			if *verbose {
				fmt.Printf("PASS %s\n", cs.ID)
			}
			continue
		}
		rep.Failed++
		rep.Failure = append(rep.Failure, Failure{Case: cs.ID, Reason: reasons[0]})
		if *verbose {
			fmt.Printf("FAIL %s: %s\n", cs.ID, reasons[0])
		}
	}
	enc := json.NewEncoder(os.Stdout)
	enc.SetIndent("", "  ")
	_ = enc.Encode(rep)
	if rep.Failed > 0 {
		os.Exit(1)
	}
}

func runCase(c *Client, baseURL string, cs Case, defaults *control) []string {
	// Every case starts from a known server state: the case's own control block if it
	// has one, otherwise the spec's default (counters reset, rate limiting off).
	ctl := cs.Setup.Control
	if ctl == nil {
		ctl = defaults
	}
	if ctl != nil {
		applyControl(baseURL, ctl)
	}
	var out Outcome
	switch cs.Kind {
	case "pagination":
		out = followPagination(c, cs)
	default:
		attempts := cs.Attempts
		if attempts < 1 {
			attempts = 1
		}
		for i := 0; i < attempts; i++ {
			out = dispatch(c, cs.Request)
		}
	}
	m := outcomeMap(out)
	var reasons []string
	for _, a := range cs.Expect.Assert {
		if r := checkAssertion(m, a); r != "" {
			reasons = append(reasons, r)
		}
	}
	return reasons
}

func dispatch(c *Client, r Request) Outcome {
	q := stringMap(r.Query)
	switch {
	case r.Path == "/search.json":
		return c.Search(q)
	case r.Path == "/search_archive.json":
		id := q["search_id"]
		delete(q, "search_id")
		return c.Archive(id, q)
	case len(r.Path) > 10 && r.Path[:10] == "/searches/":
		id := r.Path[len("/searches/"):]
		id = id[:len(id)-len(".json")]
		return c.SearchResource(id, q)
	}
	return Outcome{HTTPStatus: 0, ErrorKind: "transport"}
}

// stringMap turns the spec's query object into strings: a spec may write 10 or "10".
func stringMap(in map[string]any) map[string]string {
	out := make(map[string]string, len(in))
	for k, v := range in {
		switch t := v.(type) {
		case string:
			out[k] = t
		case json.Number:
			out[k] = t.String()
		case float64:
			out[k] = strconv.FormatFloat(t, 'f', -1, 64)
		case bool:
			out[k] = strconv.FormatBool(t)
		}
	}
	return out
}

func followPagination(c *Client, cs Case) Outcome {
	out := c.Search(stringMap(cs.Request.Query))
	positions := []any{}
	pages := 0
	next := ""
	if m, ok := out.Body.(map[string]any); ok {
		if p, ok := m["pagination"].(map[string]any); ok {
			if n, ok := p["next"].(string); ok {
				next = n
			}
		}
	}
	for _, item := range organic(out) {
		if m, ok := item.(map[string]any); ok {
			positions = append(positions, m["position"])
		}
	}
	pages = 1
	for pages < cs.MaxPages && next != "" {
		if c.Mutant == "pagination-offset" {
			// the broken client ignores the next link and asks for page one again
			out = c.Search(stringMap(cs.Request.Query))
		} else {
			out = c.SearchPage(next)
		}
		pages++
		for _, item := range organic(out) {
			if m, ok := item.(map[string]any); ok {
				positions = append(positions, m["position"])
			}
		}
		next = ""
		if m, ok := out.Body.(map[string]any); ok {
			if p, ok := m["pagination"].(map[string]any); ok {
				if n, ok := p["next"].(string); ok {
					next = n
				}
			}
		}
	}
	return Outcome{
		HTTPStatus: out.HTTPStatus,
		Headers:    out.Headers,
		Body:       out.Body,
		ErrorKind:  out.ErrorKind,
		Extra:      map[string]any{"pages": pages, "positions": positions},
	}
}

func organic(o Outcome) []any {
	if m, ok := o.Body.(map[string]any); ok {
		if list, ok := m["organic_results"].([]any); ok {
			return list
		}
	}
	return nil
}

// outcomeMap flattens the outcome into the map the assertion paths address. The
// pagination case stores its extra fields under the same retry_after_seconds slot,
// which the spec addresses directly.
func outcomeMap(o Outcome) map[string]any {
	headers := make(map[string]any, len(o.Headers))
	for k, v := range o.Headers {
		headers[k] = v
	}
	m := map[string]any{
		"http_status":         o.HTTPStatus,
		"headers":             headers,
		"body":                o.Body,
		"error_kind":          o.ErrorKind,
		"retry_after_seconds": o.RetryAfterSeconds,
	}
	for k, v := range o.Extra {
		m[k] = v
	}
	return m
}

type control struct {
	Reset          bool `json:"reset"`
	RateLimitAfter *int `json:"rate_limit_after"`
	LatencyMS      *int `json:"latency_ms"`
}

func applyControl(baseURL string, ctl *control) {
	body, _ := json.Marshal(ctl)
	req, err := http.NewRequest(http.MethodPost, baseURL+"/__control", bytes.NewReader(body))
	if err != nil {
		return
	}
	req.Header.Set("Content-Type", "application/json")
	resp, err := (&http.Client{Timeout: 5 * time.Second}).Do(req)
	if err == nil {
		resp.Body.Close()
	}
}
