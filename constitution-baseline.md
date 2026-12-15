/speckit-constitution If `.specify/memory/constitution.md` already exists, preserve and merge project-specific principles while bumping the constitution's semantic version; otherwise, initialize version 1.0.0. Establish the following mandatory governance principles inspired by the software design trade-offs and system qualities in https://design-principles.info (Simplicity, Modularity, Security, Trust, Observability, Testability, Resiliency, Scalability, and Human Factors):

1. Microservices & Modular Architecture:
   - Design the system using a microservices architecture with clear bounded contexts, single-responsibility services, decoupled interfaces/contracts, and explicit inter-service communication boundaries.
   - Keep external integrations behind clean adapter/interface abstractions so implementations can evolve independently without breaking domain logic.

2. Local-to-Cloud Parity, Containers & Kubernetes:
   - Encapsulate every service in reproducible, production-hardened Docker containers.
   - Maintain Kubernetes manifests/charts (with health/liveness/readiness probes and resource limits) plus local orchestration (e.g., Docker Compose / local Kubernetes) so the entire system runs identically in local development and cloud production environments.
   - Maintain up-to-date, executable setup instructions in the root documentation enabling any developer to bootstrap and run the local environment reliably.

3. CI/CD & Production Readiness:
   - Maintain automated CI/CD pipelines covering formatting checks, linting, unit and integration tests, container image builds, and deployment readiness to production environments.
   - Maintain root `VERSION` (SemVer) and `CHANGELOG.md` files updated on every release.

4. Observability by Default:
   - Every service, API endpoint, and external integration MUST expose Prometheus-compatible `/metrics` tracking request count, latency histograms, and failure counts labeled by service, operation, dependency/provider, and status/error category, alongside structured logs.
   - Maintain versioned Grafana dashboards as code visualizing throughput, latency, error rates, and service health.

5. Actionable Failure Alerting:
   - Observability metrics MUST include versioned alert rules triggered when failure counts, error rates, or service outages cross configurable thresholds over defined windows (with anti-noise `for` durations / cooldowns).
   - Wire alerts to at least one zero-cost notification channel (e.g., SMTP email or free webhook/messaging service) configured exclusively via environment variables (never hardcoded secrets), accompanied by brief runbooks.

6. Automated Testing & Bug-Hunting Gate:
   - Every change MUST update existing tests and/or add new unit and integration tests.
   - Integration tests MUST exercise real application wiring (routing, config, serialization, error handling, and metric emission) using isolated test doubles or ephemeral containers (never consuming paid external API quotas in CI).
   - Every implementation change MUST include a dedicated bug-hunting pass checking edge cases, concurrency/race conditions, timeouts, boundary inputs, failure modes, and regressions before being considered done.

7. Code Standards, Documentation & PR Artifacts:
   - Code Formatting: All code MUST strictly adhere to the stack's standard automated formatter and linter rules.
   - Code Documentation: All public interfaces, service contracts, adapters, configuration schemas, and non-obvious logic MUST be fully documented with standard language docstrings/comments.
   - Release Architecture Documentation: Every release MUST include or update an architecture overview document (e.g., `docs/architecture/vX.Y.Z.md`) detailing services, data flows, external dependencies, and observability/alerting topology (using Mermaid diagrams where helpful).
   - Pull Request Artifacts: Every Pull Request MUST generate/include a clear, human-readable summary artifact detailing what changed, why, architectural impact, tests added/executed, and bug-check findings.