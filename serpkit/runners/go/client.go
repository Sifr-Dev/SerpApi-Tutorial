package main

import (
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"strconv"
	"strings"
	"time"
)

// Outcome is what a client hands back to the spec runner. Every runner in every
// language produces this shape, so the spec can assert on it without knowing which
// language drove the request.
type Outcome struct {
	HTTPStatus        int               `json:"http_status"`
	Headers           map[string]string `json:"headers"`
	Body              any               `json:"body"`
	ErrorKind         string            `json:"error_kind"`
	RetryAfterSeconds any               `json:"retry_after_seconds"`
	Extra             map[string]any    `json:"-"`
}

// Client is the small SDK this runner tests: one method per endpoint, errors
// classified rather than returned raw.
type Client struct {
	BaseURL string
	HTTP    *http.Client
	Mutant  string
}

func NewClient(baseURL, mutant string) *Client {
	return &Client{
		BaseURL: strings.TrimRight(baseURL, "/"),
		HTTP:    &http.Client{Timeout: 10 * time.Second},
		Mutant:  mutant,
	}
}

func (c *Client) Search(q map[string]string) Outcome {
	return c.get("/search.json", q, nil)
}

func (c *Client) SearchPage(absURL string) Outcome {
	return c.get("", nil, &absURL)
}

func (c *Client) Archive(id string, q map[string]string) Outcome {
	params := map[string]string{"search_id": id}
	for k, v := range q {
		params[k] = v
	}
	return c.get("/search_archive.json", params, nil)
}

func (c *Client) SearchResource(id string, q map[string]string) Outcome {
	params := map[string]string{}
	for k, v := range q {
		params[k] = v
	}
	return c.get("/searches/"+id+".json", params, nil)
}

func (c *Client) get(path string, params map[string]string, absURL *string) Outcome {
	var target string
	if absURL != nil {
		target = *absURL
	} else {
		target = c.BaseURL + path + "?" + encodeQuery(params, c.Mutant == "double-encode")
	}
	resp, err := c.HTTP.Get(target)
	if err != nil {
		return Outcome{HTTPStatus: 0, Headers: map[string]string{}, ErrorKind: "transport"}
	}
	defer resp.Body.Close()
	raw, _ := io.ReadAll(resp.Body)

	body := any(nil)
	dec := json.NewDecoder(strings.NewReader(string(raw)))
	dec.UseNumber()
	if err := dec.Decode(&body); err != nil {
		body = map[string]any{"_unparsed": string(raw)}
	}
	if c.Mutant == "truncate-results" {
		if m, ok := body.(map[string]any); ok {
			if list, ok := m["organic_results"].([]any); ok && len(list) > 5 {
				m["organic_results"] = list[:5]
			}
		}
	}

	headers := map[string]string{}
	for k, v := range resp.Header {
		headers[strings.ToLower(k)] = strings.Join(v, ", ")
	}

	out := Outcome{
		HTTPStatus: resp.StatusCode,
		Headers:    headers,
		Body:       body,
		ErrorKind:  classify(resp.StatusCode),
	}
	if c.Mutant == "error-as-results" {
		out.ErrorKind = "ok"
	}
	if c.Mutant == "error-key-raises" {
		if m, ok := body.(map[string]any); ok {
			if _, hasErr := m["error"]; hasErr {
				out.ErrorKind = "bad_request"
			}
		}
	}
	if ra := resp.Header.Get("Retry-After"); ra != "" && c.Mutant != "no-retry-after" {
		if n, err := strconv.Atoi(strings.TrimSpace(ra)); err == nil {
			out.RetryAfterSeconds = n
		}
	}
	return out
}

func classify(status int) string {
	switch {
	case status >= 200 && status < 300:
		return "ok"
	case status == 400:
		return "bad_request"
	case status == 401:
		return "invalid_key"
	case status == 404, status == 410:
		return "not_found"
	case status == 429:
		return "rate_limited"
	case status >= 500:
		return "server_error"
	}
	return fmt.Sprintf("unexpected_%d", status)
}

// encodeQuery percent-encodes every value exactly once. The mutant escapes twice,
// which only shows up on a value that needs escaping at all: a space or non ASCII.
func encodeQuery(params map[string]string, doubleEncode bool) string {
	if doubleEncode {
		parts := make([]string, 0, len(params))
		for k, v := range params {
			parts = append(parts, url.QueryEscape(k)+"="+url.QueryEscape(url.QueryEscape(v)))
		}
		return strings.Join(parts, "&")
	}
	vals := url.Values{}
	for k, v := range params {
		vals.Set(k, v)
	}
	return vals.Encode()
}
