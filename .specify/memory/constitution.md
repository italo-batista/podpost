<!--
Sync Impact Report
Version change: 2.0.0 -> 2.1.0
Modified principles:
- 3. Make Correctness Clear and Code Documented (documentation requirements clarified)
- 5. Make Behavior Verifiable (tests required for every behavior change)
- 9. Make Local Development Reproducible (executable local and development workflow)
- 10. Package and Deploy with Docker and Kubernetes (local and cloud workflow clarified)
- 11. Automate Delivery and Production Readiness (PR artifact requirement added)
- 13. Deliver in Small, Reviewable Steps (bug-focused review requirement added)
Added sections:
- Additional Constraints
- Development Workflow
Removed sections:
- Decision and Compliance (requirements incorporated into Governance)
Follow-up TODOs: None
-->

# Project Constitution

## Core Principles

### 1. Solve the Real Problem Simply

Build only what the requirements and user outcomes justify. Prefer the least complex design
that meets them; avoid speculative features, unnecessary dependencies, and abstractions without
a demonstrated need. Keep unavoidable complexity behind clear boundaries. Record significant
trade-offs and revisit them when the constraints change. Apply this principle within the
required microservices architecture: do not split cohesive behavior into services without a
clear domain or operational boundary.

### 2. Use Microservices with Clear Ownership

Applications MUST use independently deployable services organized around cohesive business
capabilities. Each service MUST have an explicit owner, documented API and data ownership, and
a defined failure boundary. Services MUST NOT share private implementation details or write
directly to another service's datastore; cross-service communication MUST use documented
contracts. Keep contracts backward-compatible where practical and test them so services can
evolve and deploy independently.

### 3. Make Correctness Clear and Code Documented

Treat requirements, contracts, and acceptance criteria as the source of truth for intended
behavior. Code MUST communicate that behavior through clear names, cohesive responsibilities,
explicit interfaces, and deliberate handling of invalid input and failure. Do not hide errors
behind silent fallbacks or ambiguous success responses.

All code MUST be documented sufficiently to use, change, test, and operate it safely. Document
public and inter-service APIs, service boundaries, configuration, setup and run commands, and
non-obvious business rules or design decisions. Keep documentation accurate as behavior changes.
Comments SHOULD explain intent, constraints, or rationale rather than restate readable code.

### 4. Design for Change and Maintainability

Keep related behavior together and limit coupling so a change can remain local. Prefer
established project patterns over novel machinery. Leave touched code easier to understand than
before; update relevant documentation and remove obsolete paths when changing behavior.
Optimize for the people who will read, debug, and operate the system later.

### 5. Make Behavior Verifiable

Every change that alters behavior MUST include appropriate automated verification: update
existing tests or add focused tests for the changed behavior and likely regressions. Tests MUST
focus on user-visible behavior, service contracts, and failure cases at the boundaries where
unit, integration, contract, or end-to-end checks provide useful confidence. Coverage is
diagnostic, not a substitute for meaningful assertions.

### 6. Protect Security and Privacy by Design

Consider security and data handling during design, not as a final review. Apply least privilege,
validate trust boundaries, minimize sensitive data collection and retention, and use maintained,
well-reviewed security mechanisms rather than custom cryptography or authentication. Make
security-relevant trade-offs explicit and address known risks before release.

### 7. Build for Reliability and Operability

Account for dependency failures, retries, timeouts, partial results, and recovery where relevant.
Make important system behavior diagnosable through useful, contextual signals and actionable
errors, without exposing secrets or unnecessary personal data. Evaluate health from the user's
ability to complete key outcomes, not infrastructure metrics alone.

### 8. Optimize with Evidence

Prioritize correctness, clarity, and user outcomes before speculative optimization. Measure
performance and resource use against real workloads or explicit targets; address demonstrated
bottlenecks without sacrificing correctness or maintainability. Record material trade-offs
among latency, throughput, cost, and complexity.

### 9. Make Local Development Reproducible

The root `README.md` MUST provide, or link directly to, complete and executable instructions for
prerequisites, configuration, starting and stopping the application locally, running tests, and
diagnosing common setup failures. Contributors MUST be able to reproduce the documented local
development environment without relying on undocumented personal machine state. Instructions
MUST identify the commands to start, verify, and stop the environment. Never require committing
secrets; provide safe examples and explain how required configuration is supplied.

### 10. Package and Deploy with Docker and Kubernetes

Every application service MUST be built and distributed as a Docker-compatible container image.
Provide Kubernetes deployment configuration for local development and cloud environments, with
environment-specific settings kept separate from the application image. The documented local
workflow MUST let contributors run the application using containers and Kubernetes; cloud
deployment MUST use the same versioned service images. Include health/readiness behavior,
resource configuration, secrets handling, and safe rollout or rollback procedures appropriate
to each service.

### 11. Automate Delivery and Production Readiness

Maintain a CI/CD pipeline that builds, verifies, and packages every change and can promote a
versioned release to production. CI MUST run applicable formatting, static analysis, tests,
dependency/security checks, and container builds. Every pull request MUST produce and attach a
human-readable artifact summarizing its changes, affected areas, verification results, and
relevant risks or operational notes. A production deployment MUST be gated on required checks
and readiness criteria, report its outcome, and support safe rollback. Keep deployment
configuration and operational steps version-controlled and documented.

### 12. Maintain Release Metadata

The project root MUST contain `CHANGELOG.md` and `VERSION`. Record meaningful user-facing
changes in the changelog and update the version according to the project's versioning policy
for every release. CI MUST verify that release metadata is present and consistent before
publishing an artifact. Do not claim a release or publish an image under a version that
disagrees with `VERSION`.

### 13. Deliver in Small, Reviewable Steps

Prefer incremental changes that can be understood, tested, and safely released. Every change
MUST receive review for correctness, regressions, likely implementation bugs, tests,
documentation, security, and operational impact. Reviewers MUST inspect affected behavior and
failure paths rather than treating passing tests as proof that no bugs exist. For data or
interface changes, preserve compatibility where practical and provide a safe migration or
rollback path when risk warrants it.

## Additional Constraints

- The root `CHANGELOG.md` and `VERSION` are maintained project artifacts, not generated
  substitutes for release approval.
- Local and cloud deployments MUST use the same versioned service images; environment-specific
  configuration and secrets MUST remain outside those images.
- Pull-request overview artifacts MUST be readable without requiring reviewers to interpret raw
  build logs. They MUST accurately distinguish passed, failed, and skipped verification.

## Development Workflow

- Changes MUST be delivered through pull requests with the required readable overview artifact.
- Before merge, CI MUST run the checks relevant to changed services and their contracts. A
  behavior change without updated or new appropriate tests MUST NOT be considered complete.
- Contributors and reviewers MUST examine the implementation for likely bugs, including
  boundary conditions, error handling, and regressions in adjacent behavior.
- The repository's root `README.md` MUST be the entry point to reproducible local development
  and operations instructions, including how to configure, start, verify, and stop the
  containerized Kubernetes environment.
- Production promotion MUST use verified versioned images, readiness gates, and a documented
  rollback path.

## Governance

This constitution applies to all project work and supersedes conflicting local conventions.
Amend it through a reviewed change that explains the motivation, impact, and compatibility of
the amendment. Increment the version according to semantic versioning: PATCH for clarifications
and non-semantic refinements, MINOR for new compatible principles or material compatible
expansion, and MAJOR for removals or materially incompatible governance changes. Keep this
document and generated plans or templates consistent.

Pull requests MUST demonstrate compliance with applicable principles and acceptance criteria.
Reviewers MUST request a documented exception before approval when a MUST-level requirement is
not met. An exception MUST state its rationale, risk, and, when temporary, a bounded plan to
resolve it. Review MUST consider correctness, security, privacy, tests, documentation, and
operational impact.

**Version**: 2.1.0 | **Ratified**: 2026-12-14 | **Last Amended**: 2026-12-14

## Reference

Principles are informed by *Software Design Principles: An Illustrated Guide*:
<https://design-principles.info/>.
