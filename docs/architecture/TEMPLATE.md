# PodPost Architecture - vX.Y.Z

**Release baseline:** YYYY-MM-DD, when `VERSION` changed to `X.Y.Z` in commit `<sha>`.

Describe only what this release actually ships. Do not project later capabilities onto
this version; describe planned work in the next release's document instead. Earlier
release documents are historical records and are not rewritten when the system changes.

## Summary of changes

What this release adds, changes, or removes relative to the previous release, with a link
to the previous overview.

## Components and ownership

| Component | Responsibility |
|---|---|
| | |

State which service owns each datastore and contract, and which boundaries are internal.

## Data flows

A Mermaid sequence or flow diagram of the primary user workflow, followed by a short
description of validation, failure handling, and data retention along the path.

## Public and internal interfaces

Public routes, internal callbacks, message schemas, and operational endpoints, with links
to their versioned contracts.

## External dependencies

| Dependency | Used by | Purpose | Required? |
|---|---|---|---|
| | | | |

Include how credentials for each dependency are supplied.

## Deployment

How each service is packaged and deployed (images, Helm chart, local workflow), and how
environment-specific configuration and secrets are kept separate from images.

## Observability and alerting

- Metric families, label vocabulary, and where they are exposed.
- Dashboards and where they are versioned.
- Alert rules, thresholds, anti-noise settings, notification destinations, and runbooks.
- Signals that are intentionally not collected and why.

## Verification and release gates

Automated checks that must pass before this release is published.
