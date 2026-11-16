# frozen_string_literal: true

# The Ruby client under test: one method per endpoint, errors classified rather
# than raised, plus the same five mutant switches the other runners carry.
require "net/http"
require "json"
require "uri"

class Outcome
  attr_reader :http_status, :headers, :body, :error_kind, :retry_after_seconds, :extra

  def initialize(http_status:, headers: {}, body: nil, error_kind: "transport",
                 retry_after_seconds: nil, extra: {})
    @http_status = http_status
    @headers = headers
    @body = body
    @error_kind = error_kind
    @retry_after_seconds = retry_after_seconds
    @extra = extra
  end

  def to_h
    {
      "http_status" => @http_status,
      "headers" => @headers,
      "body" => @body,
      "error_kind" => @error_kind,
      "retry_after_seconds" => @retry_after_seconds
    }.merge(@extra)
  end
end

module Classify
  module_function

  def call(status)
    case status
    when 200..299 then "ok"
    when 400 then "bad_request"
    when 401 then "invalid_key"
    when 404, 410 then "not_found"
    when 429 then "rate_limited"
    when 500..599 then "server_error"
    else "unexpected_#{status}"
    end
  end
end

class Client
  attr_reader :mutant

  def initialize(base_url, mutant = "")
    @base_url = base_url.sub(%r{/+\z}, "")
    @mutant = mutant
  end

  def search(query)
    get("#{@base_url}/search.json?#{encode(query)}")
  end

  def search_page(abs_url)
    get(abs_url)
  end

  def archive(id, query)
    get("#{@base_url}/search_archive.json?#{encode(query.merge('search_id' => id))}")
  end

  def search_resource(id, query)
    get("#{@base_url}/searches/#{id}.json?#{encode(query)}")
  end

  private

  def encode(query)
    if @mutant == "double-encode"
      # the broken client escapes twice, so the server decodes one layer and sees %20
      query.map { |k, v| "#{escape(k)}=#{escape(escape(v))}" }.join("&")
    else
      URI.encode_www_form(query)
    end
  end

  def escape(value)
    URI.encode_www_form_component(value.to_s)
  end

  def get(url)
    uri = URI.parse(url)
    response = Net::HTTP.start(uri.host, uri.port, open_timeout: 5, read_timeout: 10) do |http|
      http.request(Net::HTTP::Get.new(uri.request_uri))
    end
    body = begin
      JSON.parse(response.body)
    rescue JSON::ParserError
      { "_unparsed" => response.body }
    end
    if @mutant == "truncate-results" && body.is_a?(Hash) && body["organic_results"].is_a?(Array)
      body["organic_results"] = body["organic_results"].first(5)
    end
    headers = {}
    response.each_header { |k, v| headers[k.downcase] = v }
    kind = @mutant == "error-as-results" ? "ok" : Classify.call(response.code.to_i)
    kind = "bad_request" if @mutant == "error-key-raises" && body.is_a?(Hash) && body.key?("error")
    Outcome.new(
      http_status: response.code.to_i,
      headers: headers,
      body: body,
      error_kind: kind,
      retry_after_seconds: retry_after(headers)
    )
  rescue StandardError
    Outcome.new(http_status: 0)
  end

  def retry_after(headers)
    return nil if @mutant == "no-retry-after"

    value = headers["retry-after"]
    value ? value.strip.to_i : nil
  end
end

def apply_control(base_url, control)
  uri = URI.parse("#{base_url.sub(%r{/+\z}, '')}/__control")
  Net::HTTP.start(uri.host, uri.port, open_timeout: 5, read_timeout: 5) do |http|
    req = Net::HTTP::Post.new(uri.request_uri, "Content-Type" => "application/json")
    req.body = JSON.generate(control)
    http.request(req)
  end
rescue StandardError
  nil
end
