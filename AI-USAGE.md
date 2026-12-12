# AI Usage

AI assistance was used during development as an implementation and review aid.

## How AI was used

- Helped explain the existing Python code and service flow.
- Suggested implementation approaches for retries, XML caching, circuit breaking, and completeness reporting.
- Helped debug indentation, terminal commands, service startup, and runtime behavior.
- Helped draft and review documentation and demo checks.
- Helped reason about the 40% XML failure scenario and test strategy.

## What was verified by the developer

The implementation was run locally against the provided mock REST and XML services. The developer checked the normal `2/2` response and the degraded `1/2` response with XML unavailable, including the missing-source information and human-readable warning.

The final XML service was also run with the challenge-required 40% failure rate.

AI-generated suggestions were reviewed and tested before being kept in the repository.
