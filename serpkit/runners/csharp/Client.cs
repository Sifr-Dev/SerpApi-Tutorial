// The C# client under test: one method per endpoint, errors classified rather
// than thrown, plus the same five mutant switches the other runners carry.
using System.Text.Json.Nodes;

namespace Serpkit.Runner;

public sealed class Outcome
{
    public int HttpStatus { get; init; }
    public Dictionary<string, string> Headers { get; init; } = new();
    public JsonNode? Body { get; init; }
    public string ErrorKind { get; init; } = "transport";
    public int? RetryAfterSeconds { get; init; }
    public Dictionary<string, object?> Extra { get; init; } = new();

    public JsonObject ToJson()
    {
        var headers = new JsonObject();
        foreach (var (k, v) in Headers) headers[k.ToLowerInvariant()] = v;
        var obj = new JsonObject
        {
            ["http_status"] = HttpStatus,
            ["headers"] = headers,
            ["body"] = Body?.DeepClone(),
            ["error_kind"] = ErrorKind,
            ["retry_after_seconds"] = RetryAfterSeconds,
        };
        foreach (var (k, v) in Extra) obj[k] = v switch
        {
            int i => JsonValue.Create(i),
            List<int> list => new JsonArray(list.Select(x => (JsonNode?)JsonValue.Create(x)).ToArray()),
            _ => JsonValue.Create(v?.ToString()),
        };
        return obj;
    }
}

public static class Classifier
{
    public static string Classify(int status) => status switch
    {
        >= 200 and < 300 => "ok",
        400 => "bad_request",
        401 => "invalid_key",
        404 or 410 => "not_found",
        429 => "rate_limited",
        >= 500 and < 600 => "server_error",
        _ => $"unexpected_{status}",
    };
}

public sealed class Client
{
    private readonly HttpClient _http = new() { Timeout = TimeSpan.FromSeconds(10) };

    public string Server { get; }
    public string Mutant { get; }

    public Client(string server, string mutant)
    {
        Server = server.TrimEnd('/');
        Mutant = mutant;
    }

    public Outcome Search(Dictionary<string, string> query) =>
        Get($"{Server}/search.json?{Encode(query)}");

    public Outcome SearchPage(string absoluteUrl) => Get(absoluteUrl);

    public Outcome Archive(string id, Dictionary<string, string> query)
    {
        var all = new Dictionary<string, string>(query) { ["search_id"] = id };
        return Get($"{Server}/search_archive.json?{Encode(all)}");
    }

    public Outcome SearchResource(string id, Dictionary<string, string> query) =>
        Get($"{Server}/searches/{id}.json?{Encode(query)}");

    private string Encode(Dictionary<string, string> query)
    {
        if (Mutant == "double-encode")
        {
            // the broken client escapes twice, so the server decodes one layer and sees %20
            return string.Join("&", query.Select(kv =>
                $"{Uri.EscapeDataString(kv.Key)}={Uri.EscapeDataString(Uri.EscapeDataString(kv.Value))}"));
        }
        return string.Join("&", query.Select(kv =>
            $"{Uri.EscapeDataString(kv.Key)}={Uri.EscapeDataString(kv.Value)}"));
    }

    private Outcome Get(string url)
    {
        HttpResponseMessage response;
        string text;
        try
        {
            response = _http.GetAsync(url).GetAwaiter().GetResult();
            text = response.Content.ReadAsStringAsync().GetAwaiter().GetResult();
        }
        catch (Exception)
        {
            return new Outcome();
        }

        JsonNode? body;
        try
        {
            body = JsonNode.Parse(text);
        }
        catch (Exception)
        {
            body = new JsonObject { ["_unparsed"] = text };
        }

        if (Mutant == "truncate-results" && body is JsonObject obj &&
            obj["organic_results"] is JsonArray list && list.Count > 5)
        {
            while (list.Count > 5) list.RemoveAt(list.Count - 1);
        }

        var headers = new Dictionary<string, string>();
        foreach (var h in response.Headers) headers[h.Key.ToLowerInvariant()] = string.Join(", ", h.Value);
        foreach (var h in response.Content.Headers) headers[h.Key.ToLowerInvariant()] = string.Join(", ", h.Value);

        int? retry = null;
        if (Mutant != "no-retry-after" && response.Headers.TryGetValues("Retry-After", out var values))
        {
            var first = values.FirstOrDefault();
            if (int.TryParse(first?.Trim(), out var n)) retry = n;
        }

        var errorKind = Mutant == "error-as-results" ? "ok" : Classifier.Classify((int)response.StatusCode);
        if (Mutant == "error-key-raises" && body is JsonObject bo && bo.ContainsKey("error")) errorKind = "bad_request";

        return new Outcome
        {
            HttpStatus = (int)response.StatusCode,
            Headers = headers,
            Body = body,
            ErrorKind = errorKind,
            RetryAfterSeconds = retry,
        };
    }

    public static void ApplyControl(string server, JsonNode? control)
    {
        if (control is null) return;
        try
        {
            using var http = new HttpClient { Timeout = TimeSpan.FromSeconds(5) };
            var content = new StringContent(control.ToJsonString(), System.Text.Encoding.UTF8, "application/json");
            http.PostAsync($"{server.TrimEnd('/')}/__control", content).GetAwaiter().GetResult();
        }
        catch (Exception)
        {
            // the server may not be up yet; the first case reports the transport error
        }
    }
}
