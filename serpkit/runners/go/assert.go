package main

import (
	"encoding/json"
	"fmt"
	"regexp"
	"strconv"
	"strings"
)

// resolve walks a path such as $.body.organic_results[0].position over a decoded
// JSON value.
func resolve(root any, path string) (any, bool) {
	p := strings.TrimPrefix(path, "$")
	p = strings.TrimPrefix(p, ".")
	if p == "" {
		return root, true
	}
	cur := root
	for _, seg := range splitPath(p) {
		if seg == "" {
			continue
		}
		switch v := cur.(type) {
		case map[string]any:
			next, ok := v[seg]
			if !ok {
				return nil, false
			}
			cur = next
		case []any:
			idx, err := strconv.Atoi(seg)
			if err != nil || idx < 0 || idx >= len(v) {
				return nil, false
			}
			cur = v[idx]
		default:
			return nil, false
		}
	}
	return cur, true
}

func splitPath(p string) []string {
	var out []string
	var b strings.Builder
	for i := 0; i < len(p); i++ {
		switch p[i] {
		case '.':
			out = append(out, b.String())
			b.Reset()
		case '[':
			out = append(out, b.String())
			b.Reset()
		case ']':
			// the index was accumulated into b, flush it
			out = append(out, b.String())
			b.Reset()
		default:
			b.WriteByte(p[i])
		}
	}
	out = append(out, b.String())
	return out
}

func asFloat(v any) (float64, bool) {
	switch n := v.(type) {
	case float64:
		return n, true
	case json.Number:
		f, err := n.Float64()
		return f, err == nil
	case int:
		return float64(n), true
	case int64:
		return float64(n), true
	}
	return 0, false
}

func equal(a, b any) bool {
	if a == nil || b == nil {
		return a == nil && b == nil
	}
	if fa, ok := asFloat(a); ok {
		if fb, ok := asFloat(b); ok {
			return fa == fb
		}
	}
	switch av := a.(type) {
	case string:
		bv, ok := b.(string)
		return ok && av == bv
	case bool:
		bv, ok := b.(bool)
		return ok && av == bv
	}
	ab, _ := json.Marshal(a)
	bb, _ := json.Marshal(b)
	return string(ab) == string(bb)
}

func lengthOf(v any) (int, bool) {
	switch t := v.(type) {
	case []any:
		return len(t), true
	case map[string]any:
		return len(t), true
	case string:
		return len([]rune(t)), true
	}
	return 0, false
}

// checkAssertion returns "" when it passes, and a human readable reason otherwise.
func checkAssertion(out map[string]any, a Assertion) string {
	got, found := resolve(out, a.Path)
	if a.Exists != nil {
		if *a.Exists && !found {
			return fmt.Sprintf("%s: expected the path to exist, it does not", a.Path)
		}
		if !*a.Exists && found {
			return fmt.Sprintf("%s: expected the path to be absent, it is %v", a.Path, got)
		}
		return ""
	}
	if !found {
		return fmt.Sprintf("%s: path not present in the outcome", a.Path)
	}
	if a.Eq != nil {
		if !equal(got, a.Eq) {
			return fmt.Sprintf("%s: expected %v, got %v", a.Path, a.Eq, got)
		}
	}
	if a.Ne != nil {
		if equal(got, a.Ne) {
			return fmt.Sprintf("%s: expected a value other than %v", a.Path, a.Ne)
		}
	}
	if a.Length != nil {
		n, ok := lengthOf(got)
		if !ok {
			return fmt.Sprintf("%s: value has no length (%T)", a.Path, got)
		}
		if n != *a.Length {
			return fmt.Sprintf("%s: expected length %d, got %d", a.Path, *a.Length, n)
		}
	}
	if a.Contains != "" {
		s, ok := got.(string)
		if !ok {
			return fmt.Sprintf("%s: contains needs a string, got %T", a.Path, got)
		}
		if !strings.Contains(s, a.Contains) {
			return fmt.Sprintf("%s: %q does not contain %q", a.Path, s, a.Contains)
		}
	}
	if a.Matches != "" {
		s, ok := got.(string)
		if !ok {
			return fmt.Sprintf("%s: matches needs a string, got %T", a.Path, got)
		}
		re, err := regexp.Compile(a.Matches)
		if err != nil {
			return fmt.Sprintf("%s: bad pattern %q", a.Path, a.Matches)
		}
		if !re.MatchString(s) {
			return fmt.Sprintf("%s: %q does not match %q", a.Path, s, a.Matches)
		}
	}
	return ""
}
