---
id: 20261208-rolling-ap-serial-unique-id
status: accepted
supersedes: 20261206-rolling-ap-mac-unique-id
rule: .agents/instructions/aruba_api.config_flow.instructions.md
---

# Identify a cluster and its access points by serial number

## Context

The superseded record keyed the cluster on an access point MAC. Real output from an ArubaOS 8.6.0.25 controller
showed that `show aps` has no MAC column, so `aioarubainstant` reports no access point MAC at all: the integration
could not be set up. Access point keys also fell back from MAC to serial, so they would change the day a MAC became
available, and every access point entity's unique ID with them. The serial number is in `show aps` and bound to
the hardware.

## Decision

Access points are keyed by serial number, always (`serial:<serial>`), whether or not a MAC is reported.

The config entry unique ID is the serial of an access point in the cluster — the master's at setup, else the lowest.
"Same cluster" means membership: adding a cluster aborts `already_configured` when any existing entry's unique ID is
among its serials, and reauth and reconfigure abort `unique_id_mismatch` when the entry's is not. After about ten
consecutive successful polls without the stored serial, the coordinator moves the unique ID to the current master's
serial (else the lowest), silently. When another entry's unique ID is among the cluster's serials it does not move
and raises a non-fixable repair issue instead.

No entity unique ID derives from the config entry unique ID; they use `entry.entry_id`.

## Considered options

**Access point MAC** — the superseded choice: not reported by `show aps` on current firmware.

**Fix the library first, then keep the MAC** — would make setup wait for an `aioarubainstant` release and depend on
the summary's access point table on every firmware. A MAC remains useful as a device connection, not as identity.

## Consequences

Replacing every access point at once while Home Assistant is not polling is not detected as the same cluster.
