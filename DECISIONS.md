# Decisions

## Degradation policy

The unified API never hides a missing source and never turns a partial result into a successful-looking complete result.

### REST source unavailable

REST is the resident/base source. If the REST source cannot be obtained after its retry policy, the API does not invent resident data. The response reports the REST source as unavailable and identifies the missing source to the caller.

### XML source unavailable

XML is the benefits source. If the XML source fails after its retries, the API still returns the resident data obtained from REST. The response reports:

- `sources.rest: ok`
- `sources.xml: unavailable`
- `completeness: "1/2"`
- `missing: ["xml"]`

It also includes a human-readable warning explaining that the benefits source was unavailable after retries and that resident data is still available.

### XML transient failures

The XML service is expected to fail intermittently. The client retries XML requests and uses a circuit breaker to avoid repeatedly calling an unhealthy dependency.

Successful XML responses are cached for 60 seconds. The cache is used only while the entry is fresh; stale data is not silently presented as current data.

### What we deliberately did not do

We did not fabricate benefits data when XML is unavailable. We did not return a bare HTTP error when useful resident data is still available. We also did not rewrite the existing service architecture just because the XML failure rate changed to 40%.

### Day-two change

The Benefits Register was changed to fail on roughly 40% of calls. The existing integration was kept and strengthened with retries, circuit breaking, caching, completeness reporting, and explicit degradation information.

### What I would do differently with more time

For a production system, I would add automated tests for repeated XML failures, cache expiry, circuit recovery, and duplicate records across pagination boundaries. I would also add structured metrics for dependency failure rate and degraded responses.
