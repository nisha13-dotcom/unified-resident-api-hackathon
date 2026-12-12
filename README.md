# Problem 3 — No Wrong Door

## Data pack

### Contents

| File | What it is |
|:--|:--|
| `services/rest_service.py` | The Resident Index. A paginated JSON service. |
| `services/xml_service.py` | The Benefits Register. A legacy XML service. |
| `services/run_both.sh` | Starts both. |
| `services/_rest_data.json`, `services/_xml_data.json` | The data the services serve. You may read these, but your solution must go through the services. |

Python 3 standard library only. Nothing to install.

## Running them

### REST service

```bash
python3 services/rest_service.py --port 8081
XML service — Day 2

The Benefits Register now fails on roughly 40% of calls. This is an intentional dependency failure. The unified API must continue operating when XML is unavailable.

Start it with:

python3 services/xml_service.py --port 8082 --failure-rate 0.40
Unified API

Start the unified API separately:

python3 app.py

The unified API runs on port 8080.

Source 1 — Resident Index (REST, port 8081)
GET /residents?page=1&page_size=25     paginated list
GET /residents/<id>                    single record
GET /health

Returns JSON. Records look like:

{
  "id": "R-10234",
  "first_name": "Maria",
  "last_name": "Delgado",
  "date_of_birth": "1971-04-02",
  "address_line": "118 Cedar Ave",
  "city": "Northgate",
  "phone": "555-402-9911",
  "program_status": "Active",
  "last_contact": "2025-11-30"
}

The index is ordered by last_contact, which other processes update while you are paging.

Source 2 — Benefits Register (XML, port 8082)
GET /records                 all records
GET /records/<ref>           single record
GET /health                  (fast, does not fail)

Returns XML. Records look like:

<Record>
  <Ref>NO/2019/4234</Ref>
  <Name>DELGADO, Maria</Name>
  <Born>1971-04-02</Born>
  <Addr>118 Cedar Avenue</Addr>
  <Town>Northgate</Town>
  <BenefitCode>HSP-B</BenefitCode>
  <ReviewDue>2026-05-14</ReviewDue>
</Record>

This service is slow and it fails. Expect roughly 1.5 seconds per call and a 500 on a fraction of requests. Neither is a fault, neither is going to be fixed, and neither is a reason to wait for someone to look at it. Build for it.

/health is deliberately exempt from both behaviours, so you have one reliable way to tell "the service is up" from "the service failed this call".

If XML parsing fails strangely. xml.etree.ElementTree can import successfully and then raise "No module named expat" on every parse, if your Python was built without a working pyexpat. That is a broken interpreter, not a broken service. Try a different Python before losing time to it.

The two sources do not share a key

R-10234 and NO/2019/4234 are unrelated identifiers assigned by different systems at different times. Nothing in either record tells you they describe the same person.

The two sources also hold overlapping but different populations. Some people appear in both, some in only one. There is no field telling you which.

Identity matching across the two sources is a stretch goal, not part of the floor.

Day 2 — Degradation behavior

The Benefits Register was changed to fail on roughly 40% of calls.

The unified API is designed to continue operating when the XML dependency is temporarily unavailable.

When both sources are available, the response reports both sources as available.

When XML remains unavailable after the retry policy, the API returns the resident data obtained from REST and explicitly reports that the XML source is missing.

Example degraded-source information:

sources.rest: ok
sources.xml: unavailable
completeness: "1/2"
missing: ["xml"]

A human-readable warning explains that the benefits source was unavailable after retries while resident data remains available.

The API does not fabricate missing benefits data and does not present a partial result as a complete result.

Degradation policy
REST source unavailable

REST is the resident/base source. If REST cannot be obtained after its retry policy, the API does not invent resident data.

The response reports the REST source as unavailable and identifies the missing source to the caller.

XML source unavailable

XML is the benefits source. If XML fails after its retries, the API still returns the resident data obtained from REST.

The response reports:

sources.rest: ok
sources.xml: unavailable
completeness: "1/2"
missing: ["xml"]
XML transient failures

The XML client retries failed requests according to the implemented retry policy.

A circuit breaker prevents repeated calls to an unhealthy XML dependency.

Successful XML responses are cached for 60 seconds. The cache is used only while the entry is fresh; stale data is not silently presented as current data.

Duplicate records across pagination

The REST source is paginated and its ordering can change while paging.

The implementation handles duplicate records encountered across pagination boundaries so the final unified result does not contain the same source record twice.

Health checks

The source services expose health endpoints:

GET http://127.0.0.1:8081/health
GET http://127.0.0.1:8082/health

The unified API also exposes its health endpoint:

GET http://127.0.0.1:8080/health

The XML /health endpoint is deliberately reliable and does not use the normal XML failure behavior.

Testing the solution

Start the REST service:

python3 services/rest_service.py --port 8081

Start the XML service using the Day-2 failure rate:

python3 services/xml_service.py --port 8082 --failure-rate 0.40

Start the unified API:

python3 app.py
Normal path

Call the unified API when both dependencies are available and verify that data from both sources is returned.

The response should indicate that both sources are available and that the result is complete.

XML degraded path

Repeat the unified API request when the XML service produces a failure.

The unified API should retry the XML request according to its retry policy.

If XML remains unavailable, verify that:

sources.rest: ok
sources.xml: unavailable
completeness: "1/2"
missing: ["xml"]

Resident data should still be returned together with a clear warning.

Duplicate pagination path

Verify that records encountered across REST pagination boundaries are not duplicated in the final unified result.

Floor requirements

The implementation must satisfy the following floor requirements:

Graceful degradation

Partial data beats an error page.

If one source is unavailable, the API returns the useful data it has together with a clear indication of what is missing and why.

Retry-safe behavior

Dependency retries must not create duplicated results.

Duplicate-across-pages behavior

The unified result must not contain the same source record twice when records overlap across pagination boundaries.

Clean-clone operation

The project should run from a clean clone using the README instructions and Python 3 standard-library functionality.

What we deliberately do not do

We do not fabricate benefits data when XML is unavailable.

We do not silently turn a partial result into a complete-looking result.

We do not return a bare HTTP error when useful resident data is still available.

We do not attempt identity matching between the independent REST and XML identifiers because identity matching is explicitly a stretch goal rather than a floor requirement.

Submission requirements

The repository contains:

DECISIONS.md — documents the degradation policy and design decisions.
AI-USAGE.md — documents AI usage during development.

The repository should contain a running demo, real commit history, DECISIONS.md, and AI-USAGE.md.

Judging priorities

The implementation is designed around the judging priorities:

Problem-solving: handle the Day-2 change without unnecessarily rewriting everything.
Judgement and honesty: clearly document degradation behavior, limitations, and design decisions.
Technical capability: maintain an understandable implementation that another developer can pick up and extend.
Quality of implementation: run from a clean clone using the README and handle failure cases rather than only the happy path.
Innovation: only counts after the required floor capabilities are met.
Day-two change

The Benefits Register was changed to fail on roughly 40% of calls.

The existing integration was kept and strengthened with the implemented:

retry behavior;
circuit breaking;
60-second successful-response caching;
completeness reporting;
explicit missing-source reporting;
human-readable degradation warnings;
duplicate handling across pagination boundaries.
Future improvements

With more production time, additional automated tests could cover repeated XML failures, cache expiry, circuit recovery, and more pagination-boundary cases.

Structured metrics could also be added for dependency failure rate, retry counts, circuit state, cache usage, and degraded responses.

Reminder

A change to the requirements lands on day two. You will not be told what it is.
