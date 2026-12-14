# Project Constitution

**Version:** 1.0.0  
**Ratified:** 2026-12-14  
**Last amended:** 2026-12-14

## Core Principles

### 1. Solve the Real Problem Simply

Build only what the requirements and user outcomes justify. Prefer the least complex design that meets them; avoid speculative features, unnecessary dependencies, and abstractions without a demonstrated need. Keep unavoidable complexity behind clear boundaries. Record significant trade-offs and revisit them when the constraints change.

### 2. Make Correctness Clear

Treat requirements, contracts, and acceptance criteria as the source of truth for intended behavior. Code MUST communicate that behavior through clear names, cohesive responsibilities, explicit interfaces, and deliberate handling of invalid input and failure. Do not hide errors behind silent fallbacks or ambiguous success responses.

### 3. Design for Change and Maintainability

Keep related behavior together and limit coupling so a change can remain local. Prefer established project patterns over novel machinery. Leave touched code easier to understand than before; update relevant documentation and remove obsolete paths when changing behavior. Optimize for the people who will read, debug, and operate the system later.

### 4. Make Behavior Verifiable

Design components and workflows so their important behavior can be checked reliably and quickly. Changes MUST include appropriate verification, with tests focused on user-visible behavior, contracts, and likely regressions. Use unit, integration, and end-to-end checks at the boundaries where each provides useful confidence. Coverage is diagnostic, not a substitute for meaningful assertions.

### 5. Protect Security and Privacy by Design

Consider security and data handling during design, not as a final review. Apply least privilege, validate trust boundaries, minimize sensitive data collection and retention, and use maintained, well-reviewed security mechanisms rather than custom cryptography or authentication. Make security-relevant trade-offs explicit and address known risks before release.

### 6. Build for Reliability and Operability

Account for dependency failures, retries, timeouts, partial results, and recovery where relevant. Make important system behavior diagnosable through useful, contextual signals and actionable errors, without exposing secrets or unnecessary personal data. Evaluate health from the user's ability to complete key outcomes, not infrastructure metrics alone.

### 7. Optimize with Evidence

Prioritize correctness, clarity, and user outcomes before speculative optimization. Measure performance and resource use against real workloads or explicit targets; address demonstrated bottlenecks without sacrificing correctness or maintainability. Record material trade-offs among latency, throughput, cost, and complexity.

### 8. Deliver in Small, Reviewable Steps

Prefer incremental changes that can be understood, tested, and safely released. Automate repeatable checks in the project's delivery workflow. Review changes for behavior, tests, security, and operational impact. For data or interface changes, preserve compatibility where practical and provide a safe migration or rollback path when risk warrants it.

### 9. Keep Changelog 

Keep a changelog file on root directory  and a VERSION file also in root directory.

## Decision and Compliance

These principles guide product, architecture, implementation, testing, and operational decisions. They are not a mechanical checklist: apply them in context and make trade-offs explicit. When principles conflict, prioritize user safety and correctness, then choose the option with the clearest evidence, smallest justified complexity, and lowest long-term risk.

Contributors MUST follow applicable project standards and provide evidence that a change meets its acceptance criteria. Any exception to a MUST-level requirement MUST be documented with its rationale, risk, and, when temporary, a plan to resolve it. Reviewers SHOULD request that documentation before approving an exception.

## Governance

This constitution applies to all project work. Amend it through a reviewed change that explains the motivation and impact on existing standards. Increment the version according to the change's compatibility impact: PATCH for clarifications, MINOR for new compatible principles, and MAJOR for removals or materially incompatible requirements. Keep this document and any generated plans or templates consistent.

## Reference

Principles are informed by *Software Design Principles: An Illustrated Guide*, especially its treatment of simplicity, testability, security, observability, and development lifecycle trade-offs: [https://design-principles.info/](https://design-principles.info/).