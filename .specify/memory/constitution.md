# Project Constitution

**Version:** 2.0.0
**Ratified:** 2026-12-14
**Last amended:** 2026-12-14

## Core Principles

### 1. Solve the Real Problem Simply

Build only what the requirements and user outcomes justify. Prefer the least complex design that meets them; avoid speculative features, unnecessary dependencies, and abstractions without a demonstrated need. Keep unavoidable complexity behind clear boundaries. Record significant trade-offs and revisit them when the constraints change. Apply this principle within the required microservices architecture: do not split cohesive behavior into services without a clear domain or operational boundary.

### 2. Use Microservices with Clear Ownership

Applications MUST use independently deployable services organized around cohesive business capabilities. Each service MUST have an explicit owner, documented API and data ownership, and a defined failure boundary. Services MUST NOT share private implementation details or write directly to another service's datastore; cross-service communication MUST use documented contracts. Keep contracts backward-compatible where practical and test them so services can evolve and deploy independently.

### 3. Make Correctness Clear and Code Documented

Treat requirements, contracts, and acceptance criteria as the source of truth for intended behavior. Code MUST communicate that behavior through clear names, cohesive responsibilities, explicit interfaces, and deliberate handling of invalid input and failure. Do not hide errors behind silent fallbacks or ambiguous success responses.

All code MUST be documented to the level needed to use, change, test, and operate it safely. Document public APIs, service boundaries, configuration, setup and run commands, and non-obvious business rules or design decisions. Keep documentation accurate as behavior changes. Comments SHOULD explain intent, constraints, or rationale rather than restate what readable code already says.

### 4. Design for Change and Maintainability

Keep related behavior together and limit coupling so a change can remain local. Prefer established project patterns over novel machinery. Leave touched code easier to understand than before; update relevant documentation and remove obsolete paths when changing behavior. Optimize for the people who will read, debug, and operate the system later.

### 5. Make Behavior Verifiable

Design components and workflows so their important behavior can be checked reliably and quickly. Changes MUST include appropriate verification, with tests focused on user-visible behavior, service contracts, and likely regressions. Use unit, integration, contract, and end-to-end checks at the boundaries where each provides useful confidence. Coverage is diagnostic, not a substitute for meaningful assertions.

### 6. Protect Security and Privacy by Design

Consider security and data handling during design, not as a final review. Apply least privilege, validate trust boundaries, minimize sensitive data collection and retention, and use maintained, well-reviewed security mechanisms rather than custom cryptography or authentication. Make security-relevant trade-offs explicit and address known risks before release.

### 7. Build for Reliability and Operability

Account for dependency failures, retries, timeouts, partial results, and recovery where relevant. Make important system behavior diagnosable through useful, contextual signals and actionable errors, without exposing secrets or unnecessary personal data. Evaluate health from the user's ability to complete key outcomes, not infrastructure metrics alone.

### 8. Optimize with Evidence

Prioritize correctness, clarity, and user outcomes before speculative optimization. Measure performance and resource use against real workloads or explicit targets; address demonstrated bottlenecks without sacrificing correctness or maintainability. Record material trade-offs among latency, throughput, cost, and complexity.

### 9. Make Local Development Reproducible

The root `README.md` MUST provide, or link directly to, complete and executable instructions for prerequisites, configuration, starting and stopping the application locally, running tests, and diagnosing common setup failures. Document a development environment that contributors can reproduce without relying on undocumented personal machine state. Never require committing secrets; provide safe examples and explain how required configuration is supplied.

### 10. Package and Deploy with Docker and Kubernetes

Every application service MUST be built and distributed as a Docker-compatible container image. Provide Kubernetes deployment configuration for local and cloud environments, with environment-specific settings kept separate from the application image. The documented local workflow MUST let contributors run the application using containers and Kubernetes; cloud deployment MUST use the same versioned service images. Include health/readiness behavior, resource configuration, secrets handling, and safe rollout or rollback procedures appropriate to each service.

### 11. Automate Delivery and Production Readiness

Maintain a CI/CD pipeline that builds, verifies, and packages every change and can promote a versioned release to production. CI MUST run applicable formatting, static analysis, tests, dependency/security checks, and container builds. A production deployment MUST be gated on required checks and readiness criteria, report its outcome, and support safe rollback. Keep deployment configuration and operational steps version-controlled and documented.

### 12. Maintain Release Metadata

The project root MUST contain `CHANGELOG.md` and `VERSION`. Record meaningful user-facing changes in the changelog and update the version according to the project's versioning policy for every release. CI MUST verify that release metadata is present and consistent before publishing an artifact. Do not claim a release or publish an image under a version that disagrees with `VERSION`.

### 13. Deliver in Small, Reviewable Steps

Prefer incremental changes that can be understood, tested, and safely released. Review changes for behavior, tests, documentation, security, and operational impact. For data or interface changes, preserve compatibility where practical and provide a safe migration or rollback path when risk warrants it.

## Decision and Compliance

These principles guide product, architecture, implementation, testing, delivery, and operational decisions. They are not a mechanical checklist: apply them in context and make trade-offs explicit. When principles conflict, prioritize user safety and correctness, then choose the option with the clearest evidence, smallest justified complexity, and lowest long-term risk.

Contributors MUST follow applicable project standards and provide evidence that a change meets its acceptance criteria. Any exception to a MUST-level requirement MUST be documented with its rationale, risk, and, when temporary, a plan to resolve it. Reviewers SHOULD request that documentation before approving an exception.

## Governance

This constitution applies to all project work. Amend it through a reviewed change that explains the motivation and impact on existing standards. Increment the version according to the change's compatibility impact: PATCH for clarifications, MINOR for new compatible principles, and MAJOR for removals or materially incompatible requirements. Keep this document and any generated plans or templates consistent.

## Reference

Principles are informed by *Software Design Principles: An Illustrated Guide*, especially its treatment of simplicity, testability, security, observability, and development lifecycle trade-offs: <https://design-principles.info/>.