// Executes the language neutral contract spec against the fixture server using the
// C# client in Client.cs.
using System.Text.Json;
using System.Text.Json.Nodes;
using Serpkit.Runner;

static class Program
{
    static string Arg(string name, string fallback)
    {
        var args = Environment.GetCommandLineArgs();
        var idx = Array.IndexOf(args, "-" + name);
        return idx >= 0 && idx + 1 < args.Length ? args[idx + 1] : fallback;
    }

    static (bool found, JsonNode? value) Resolve(JsonNode? root, string path)
    {
        var p = path.StartsWith("$") ? path[1..] : path;
        if (p.StartsWith('.')) p = p[1..];
        if (p.Length == 0) return (true, root);

        var tokens = p.Split(new[] { '.', '[', ']' }, StringSplitOptions.RemoveEmptyEntries);
        var cur = root;
        foreach (var token in tokens)
        {
            switch (cur)
            {
                case JsonArray arr:
                    if (!int.TryParse(token, out var i) || i < 0 || i >= arr.Count) return (false, null);
                    cur = arr[i];
                    break;
                case JsonObject obj:
                    if (!obj.TryGetPropertyValue(token, out var next)) return (false, null);
                    cur = next;
                    break;
                default:
                    return (false, null);
            }
        }
        return (true, cur);
    }

    static bool Equal(JsonNode? a, JsonNode? b)
    {
        if (a is null || b is null) return a is null && b is null;
        if (a is JsonValue va && b is JsonValue vb)
        {
            if (va.TryGetValue<JsonElement>(out var ea) && vb.TryGetValue<JsonElement>(out var eb))
            {
                if (ea.ValueKind == JsonValueKind.Number && eb.ValueKind == JsonValueKind.Number)
                    return ea.GetDouble() == eb.GetDouble();
                return ea.ValueKind == eb.ValueKind && ea.ToString() == eb.ToString();
            }
        }
        return JsonNode.DeepEquals(a, b);
    }

    static string? Check(JsonObject outcome, JsonObject assertion)
    {
        var path = assertion["path"]?.GetValue<string>() ?? "";
        var (found, value) = Resolve(outcome, path);

        if (assertion.TryGetPropertyValue("exists", out var existsNode) && existsNode is not null)
        {
            var want = existsNode.GetValue<bool>();
            if (want && !found) return $"{path}: expected the path to exist, it does not";
            if (!want && found) return $"{path}: expected the path to be absent, it is {value?.ToJsonString()}";
            return null;
        }
        if (!found) return $"{path}: path not present in the outcome";

        if (assertion.TryGetPropertyValue("eq", out var eq) && !Equal(value, eq))
            return $"{path}: expected {eq?.ToJsonString() ?? "null"}, got {value?.ToJsonString() ?? "null"}";
        if (assertion.TryGetPropertyValue("ne", out var ne) && Equal(value, ne))
            return $"{path}: expected a value other than {ne?.ToJsonString() ?? "null"}";
        if (assertion.TryGetPropertyValue("length", out var lenNode) && lenNode is not null)
        {
            var want = lenNode.GetValue<int>();
            var got = value switch
            {
                JsonArray arr => arr.Count,
                JsonObject obj => obj.Count,
                JsonValue v when v.TryGetValue<string>(out var s) => s.Length,
                _ => -1,
            };
            if (got != want) return $"{path}: expected length {want}, got {got}";
        }
        if (assertion.TryGetPropertyValue("contains", out var containsNode) && containsNode is not null)
        {
            var needle = containsNode.GetValue<string>();
            var s = value is JsonValue v && v.TryGetValue<string>(out var str) ? str : null;
            if (s is null || !s.Contains(needle, StringComparison.Ordinal))
                return $"{path}: {value?.ToJsonString()} does not contain \"{needle}\"";
        }
        if (assertion.TryGetPropertyValue("matches", out var matchNode) && matchNode is not null)
        {
            var pattern = matchNode.GetValue<string>();
            var s = value is JsonValue v && v.TryGetValue<string>(out var str) ? str : null;
            if (s is null || !System.Text.RegularExpressions.Regex.IsMatch(s, pattern))
                return $"{path}: {value?.ToJsonString()} does not match {pattern}";
        }
        return null;
    }

    static Dictionary<string, string> StringQuery(JsonNode? node)
    {
        var result = new Dictionary<string, string>();
        if (node is JsonObject obj)
        {
            foreach (var (k, v) in obj)
            {
                result[k] = v switch
                {
                    JsonValue val when val.TryGetValue<string>(out var s) => s,
                    JsonValue val when val.TryGetValue<double>(out var d) =>
                        d == Math.Floor(d) ? ((long)d).ToString() : d.ToString("R"),
                    JsonValue val when val.TryGetValue<bool>(out var b) => b.ToString().ToLowerInvariant(),
                    _ => "",
                };
            }
        }
        return result;
    }

    static Outcome Dispatch(Client client, JsonObject request)
    {
        var path = request["path"]?.GetValue<string>() ?? "";
        var query = StringQuery(request["query"]);
        if (path == "/search.json") return client.Search(query);
        if (path == "/search_archive.json")
        {
            var id = query.TryGetValue("search_id", out var v) ? v : "";
            query.Remove("search_id");
            return client.Archive(id, query);
        }
        var m = System.Text.RegularExpressions.Regex.Match(path, @"^/searches/(.+)\.json$");
        if (m.Success) return client.SearchResource(m.Groups[1].Value, query);
        return new Outcome();
    }

    static Outcome FollowPagination(Client client, JsonObject kase)
    {
        var query = StringQuery(kase["request"]?["query"]);
        var max = kase["max_pages"]?.GetValue<int>() ?? 1;
        var outNow = client.Search(query);
        var positions = new List<int>();
        void Collect(Outcome o)
        {
            if (o.Body?["organic_results"] is JsonArray items)
            {
                foreach (var item in items)
                {
                    if (item?["position"] is JsonValue pos && pos.TryGetValue<int>(out var n)) positions.Add(n);
                }
            }
        }
        string? NextOf(Outcome o) => o.Body?["pagination"]?["next"]?.GetValue<string>();
        Collect(outNow);
        var pages = 1;
        var next = NextOf(outNow);
        while (pages < max && next is not null)
        {
            outNow = client.Mutant == "pagination-offset" ? client.Search(query) : client.SearchPage(next);
            pages += 1;
            Collect(outNow);
            next = NextOf(outNow);
        }
        return new Outcome
        {
            HttpStatus = outNow.HttpStatus,
            Headers = outNow.Headers,
            Body = outNow.Body,
            ErrorKind = outNow.ErrorKind,
            RetryAfterSeconds = outNow.RetryAfterSeconds,
            Extra = new Dictionary<string, object?> { ["pages"] = pages, ["positions"] = positions },
        };
    }

    static int Main()
    {
        var specPath = Arg("spec", Path.Combine("..", "..", "spec", "cases.json"));
        var server = Arg("server", "http://127.0.0.1:8099");
        var mutant = Arg("mutant", "");
        var only = Arg("only", "");
        var verbose = Environment.GetCommandLineArgs().Contains("-v");

        var spec = JsonNode.Parse(File.ReadAllText(specPath))!.AsObject();
        var defaultControl = spec["setup"]?["control"];
        Client.ApplyControl(server, defaultControl);

        var client = new Client(server, mutant);
        var total = 0;
        var passed = 0;
        var failures = new List<JsonObject>();

        foreach (var node in spec["cases"]!.AsArray())
        {
            var kase = node!.AsObject();
            var id = kase["id"]!.GetValue<string>();
            if (only.Length > 0 && id != only) continue;

            total += 1;
            Client.ApplyControl(server, kase["setup"]?["control"] ?? defaultControl);

            var kind = kase["kind"]?.GetValue<string>() ?? "request";
            Outcome outcome;
            if (kind == "pagination")
            {
                outcome = FollowPagination(client, kase);
            }
            else
            {
                var attempts = kase["attempts"]?.GetValue<int>() ?? 1;
                outcome = Dispatch(client, kase["request"]!.AsObject());
                for (var i = 1; i < attempts; i++) outcome = Dispatch(client, kase["request"]!.AsObject());
            }

            var asJson = outcome.ToJson();
            var reasons = new List<string>();
            foreach (var a in kase["expect"]!["assert"]!.AsArray())
            {
                var reason = Check(asJson, a!.AsObject());
                if (reason is not null) reasons.Add(reason);
            }

            if (reasons.Count == 0)
            {
                passed += 1;
                if (verbose) Console.WriteLine($"PASS {id}");
            }
            else
            {
                if (verbose) Console.WriteLine($"FAIL {id}: {reasons[0]}");
                failures.Add(new JsonObject { ["case"] = id, ["reason"] = reasons[0] });
            }
        }

        var report = new JsonObject
        {
            ["runner"] = "csharp",
            ["total"] = total,
            ["passed"] = passed,
            ["failed"] = failures.Count,
            ["failures"] = new JsonArray(failures.Select(f => (JsonNode)f).ToArray()),
        };
        if (mutant.Length > 0) report["mutant"] = mutant;
        Console.WriteLine(report.ToJsonString(new JsonSerializerOptions { WriteIndented = true }));
        return failures.Count == 0 ? 0 : 1;
    }
}
