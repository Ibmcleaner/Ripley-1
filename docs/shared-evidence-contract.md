# Shared evidence contract (PB-1-02)

Design only. Robert’s reply “aproved” on 2026-12-26 at 6:08 PM Central covered this design (Approval 2) and ADR-019 (Approval 1) as merged in PR #96. No migration or change to an accepted Worker is authorized here.

## One identity and one clock model

Use one versioned game reference across consumers. Bind the source namespace and source game key to the schedule receipt, its hash and row locator, competition, season, season type, week, teams, scheduled kickoff and association-rule version. Keep the original source key alongside any later approved cross-source mapping. A team pair or date alone cannot establish identity. Revised schedules create new references. Ambiguous associations stay unresolved.

A request names that game, a namespaced subject, reporting period, explicit field and evaluation cutoff. Record evaluation time separately. Use offset-bearing instants and compare in UTC. Preserve the original timestamp literal. Source time means when the source says the observation was made. Retrieval time means when it was obtained. A local import time or filesystem time cannot fill either field. A missing source time stays unknown. Match the requested period before checking a literal. Retain source and retrieval times separately even when equal.

## Public game reference

Sprint 2 applies the interface to the public injury loop alone. The package links the schedule capture and row position to the public schedule namespace and the fields `game_id`, `season`, `game_type`, `week`, `gameday`, `weekday`, `gametime`, `away_team` and `home_team`. Its public-injury-v1 request carries the unique game key and a season, game type and week period. The linked package binds the schedule digest, teams, original Eastern literal and UTC cutoff. The subject is an opaque digest of the source identifier in its own namespace. Source time remains unknown. Neither Availability nor History migrates.

## One observation and evidence interface

An observation binds the request to the literal fact or an absent value, uncertainty in words, source identity and location, both times, receipt ID and hash, byte digest, exact field or row locator, conflict references, disposition and reason. The original artifact preserves unsupported wording. Dataset membership binds the full evidence set, including contradictory material. Membership supplies no time or trust guarantee.

A history request supplies an explicit immutable membership, game reference, cutoff, evaluation time and versioned admissibility policy. Return the observations, all examined references, per-reference admission or exclusion reasons, association evidence and the policy identity. Retain separate revisions, including earlier values, and preserve ties. Selection requires an approved policy. A new reading cannot silently replace a prior one. A consumer may request a single report as the one-member history case only when all its existing bundle requirements are met.

## Reuse and migration boundaries

| Existing component | Already available | Later work requiring review |
| --- | --- | --- |
| Schedule adapter and partition assembler | `sportsdataio_schedule_adapter.py` resolves a namespaced game ID against a schedule snapshot and records association provenance. `sportsdataio_partition_assembler.py` binds partition and evaluation context. | Extract the provider-neutral reference and explicit mapping proof. Preserve cancellation, ambiguity and timing refusals. |
| Availability Worker | `player_availability_hosting.py` binds acquisition evidence, exact artifact references and a selected game to cutoff and evaluation times. | Translate the current bundle into the shared view without relaxing its capture count, dependency or evidence-policy checks. |
| History Worker | `sportsdataio_history_assembler.py` checks common scope, schedule, rule and times, orders receipts and records examined captures under an explicit policy. | Project the existing history into immutable observation references. Preserve the existing latest-admitted capture result under its own policy. It grants no precedence to an agent revision. |
| Agent loop | Sprint 1 keeps fictional labels. The [public-game path](public-game.md) binds each request to the schedule-backed reference above. | Any other consumer or source requires separate review. |
| Later collectors | No live ingestion in this proposal. | Each maps its own field and source locator into the same request and observation shape. Require approved vocabulary and source policy first. |

Before migration, compare both representations on fictional schedules, missing timestamps, changed membership, wrong periods, conflicts and same-day revisions. Require equal existing decisions and refusal reasons, deterministic replay, independent review and owner approval. This document supplies no domain ranking or scoring rule.
