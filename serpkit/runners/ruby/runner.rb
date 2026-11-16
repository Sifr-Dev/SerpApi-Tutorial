#!/usr/bin/env ruby
# frozen_string_literal: true

# Executes the language neutral contract spec against the fixture server using the
# Ruby client in client.rb.
require "json"
require_relative "client"

module Assertions
  module_function

  def resolve(root, path)
    p = path.sub(/\A\$/, "").sub(/\A\./, "")
    return [true, root] if p.empty?

    cur = root
    p.scan(/[^.\[\]]+/).each do |token|
      case cur
      when Array
        idx = Integer(token, exception: false)
        return [false, nil] if idx.nil? || idx.negative? || idx >= cur.length

        cur = cur[idx]
      when Hash
        return [false, nil] unless cur.key?(token)

        cur = cur[token]
      else
        return [false, nil]
      end
    end
    [true, cur]
  end

  def check(outcome, assertion)
    path = assertion["path"]
    found, value = resolve(outcome, path)
    if assertion.key?("exists")
      if assertion["exists"] && !found
        return "#{path}: expected the path to exist, it does not"
      elsif !assertion["exists"] && found
        return "#{path}: expected the path to be absent, it is #{value.inspect}"
      end
      return nil
    end
    return "#{path}: path not present in the outcome" unless found

    if assertion.key?("eq") && value != assertion["eq"]
      return "#{path}: expected #{assertion['eq'].inspect}, got #{value.inspect}"
    end
    if assertion.key?("ne") && value == assertion["ne"]
      return "#{path}: expected a value other than #{assertion['ne'].inspect}"
    end
    if assertion.key?("length")
      len = value.respond_to?(:length) ? value.length : nil
      return "#{path}: expected length #{assertion['length']}, got #{len.inspect}" if len != assertion["length"]
    end
    if assertion.key?("contains") && !(value.is_a?(String) && value.include?(assertion["contains"]))
      return "#{path}: #{value.inspect} does not contain #{assertion['contains'].inspect}"
    end
    if assertion.key?("matches")
      pattern = Regexp.new(assertion["matches"])
      unless value.is_a?(String) && pattern.match?(value)
        return "#{path}: #{value.inspect} does not match #{assertion['matches']}"
      end
    end
    nil
  end
end

def flag(name, fallback)
  idx = ARGV.index("-#{name}")
  idx ? ARGV[idx + 1] : fallback
end

def stringify(query)
  (query || {}).transform_values(&:to_s)
end

def dispatch(client, request)
  query = stringify(request["query"])
  path = request["path"]
  case path
  when "/search.json"
    client.search(query)
  when "/search_archive.json"
    id = query.delete("search_id").to_s
    client.archive(id, query)
  else
    m = path.match(%r{\A/searches/(.+)\.json\z})
    return Outcome.new(http_status: 0) unless m

    client.search_resource(m[1], query)
  end
end

def next_link(outcome)
  body = outcome.body
  return nil unless body.is_a?(Hash)

  pagination = body["pagination"]
  pagination.is_a?(Hash) ? pagination["next"] : nil
end

def follow_pagination(client, kase)
  out = client.search(stringify(kase["request"]["query"]))
  positions = []
  collect = lambda do |o|
    body = o.body
    next unless body.is_a?(Hash)

    (body["organic_results"] || []).each { |item| positions << item["position"] }
  end
  collect.call(out)
  pages = 1
  link = next_link(out)
  while pages < (kase["max_pages"] || 1) && link
    out = client.mutant == "pagination-offset" ? client.search(stringify(kase["request"]["query"])) : client.search_page(link)
    pages += 1
    collect.call(out)
    link = next_link(out)
  end
  Outcome.new(
    http_status: out.http_status,
    headers: out.headers,
    body: out.body,
    error_kind: out.error_kind,
    retry_after_seconds: out.retry_after_seconds,
    extra: { "pages" => pages, "positions" => positions }
  )
end

spec_path = flag("spec", File.expand_path("../../spec/cases.json", __dir__))
server = flag("server", "http://127.0.0.1:8099")
mutant = flag("mutant", "")
only = flag("only", "")
verbose = ARGV.include?("-v")

spec = JSON.parse(File.read(spec_path))
default_control = spec.dig("setup", "control")
apply_control(server, default_control) if default_control

client = Client.new(server, mutant)
total = 0
passed = 0
failures = []

spec["cases"].each do |kase|
  next if !only.empty? && kase["id"] != only

  total += 1
  control = kase.dig("setup", "control") || default_control
  apply_control(server, control) if control

  outcome = if kase["kind"] == "pagination"
              follow_pagination(client, kase)
            else
              last = dispatch(client, kase["request"])
              ((kase["attempts"] || 1) - 1).times { last = dispatch(client, kase["request"]) }
              last
            end

  reasons = kase["expect"]["assert"].map { |a| Assertions.check(outcome.to_h, a) }.compact
  if reasons.empty?
    passed += 1
    puts "PASS #{kase['id']}" if verbose
  else
    failures << { "case" => kase["id"], "reason" => reasons.first }
    puts "FAIL #{kase['id']}: #{reasons.first}" if verbose
  end
end

report = { "runner" => "ruby", "total" => total, "passed" => passed, "failed" => failures.length,
           "failures" => failures }
report["mutant"] = mutant unless mutant.empty?
puts JSON.pretty_generate(report)
exit(failures.empty? ? 0 : 1)
