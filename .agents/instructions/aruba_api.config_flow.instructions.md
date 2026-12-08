---
name: "Aruba API config flow and cluster identity"
description: "How this integration identifies an Aruba Instant cluster across the config flow and the coordinator"
applyTo: "custom_components/**/config_flow_handler/**/*.py, custom_components/**/config_flow.py, custom_components/**/coordinator/**/*.py, custom_components/**/coordinator.py"
paths:
  - "custom_components/**/config_flow_handler/**/*.py"
  - "custom_components/**/config_flow.py"
  - "custom_components/**/coordinator/**/*.py"
  - "custom_components/**/coordinator.py"
---

# Aruba API config flow instructions

Adds to `blueprint.config_flow` and `blueprint.coordinator`; it does not repeat them.

## Traps

- **The config entry unique ID is an access point serial, and "same cluster" means membership, not equality.** Check
  whether the stored ID is among the snapshot's access point serials — never compare it with the current master,
  which moves on failover, and never use a MAC: `show aps` does not report one. The coordinator moves the ID after
  ~10 polls without it, and never onto another entry's ID.
- **Never build an entity unique ID from the config entry unique ID.** It moves; entities use `entry.entry_id`.

Source: docs/development/decisions/20261208-rolling-ap-serial-unique-id.md
