---
id: 20261206-rolling-ap-mac-unique-id
status: accepted
rule: .agents/instructions/aruba_api.config_flow.instructions.md
---

# Identify a cluster by a rolling access point MAC

## Context

An Aruba Instant cluster has no permanent cluster-wide identifier that `aioarubainstant` exposes: `show summary`
reports a name, a VC IP and the current master, all of which the user sets or the cluster re-elects. The individual
access points have permanent MACs, but any one of them can be replaced, and the master role moves on failover.

## Decision

The config entry unique ID is the `format_mac()` MAC of an access point in the cluster — the master's at setup. After
each successful poll the coordinator builds the set of AP MACs; once the stored MAC has been missing from it for about
ten consecutive polls, it moves the unique ID to the current master's MAC (else the lowest), silently. If that MAC
already belongs to another entry it does not move and raises a non-fixable repair issue instead.

The same set decides "same cluster": the user flow aborts `already_configured` when any existing entry's unique ID is
in it, and reauth and reconfigure abort `unique_id_mismatch` when the entry's is not.

No entity unique ID derives from the config entry unique ID; they use `entry.entry_id`, so a move never touches an
entity.

## Considered options

**VC IP or host** — the original scheme. Rejected: an address, changeable, and possibly unset or `0.0.0.0`.

**Cluster name** — rejected: user-chosen, optional, and a rename blocks reauth and reconfigure.

**Fixed master MAC** — rejected: replacing that one access point strands the entry.

**A repair for every move** — rejected: the poll already proved it is the same cluster; the user could only confirm.

## Consequences

Replacing every access point at once while Home Assistant is not polling is not detected as the same cluster.
