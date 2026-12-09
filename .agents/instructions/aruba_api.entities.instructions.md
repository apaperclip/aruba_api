---
name: "Aruba API entities and their devices"
description: "Where this integration describes its controller, access point and client devices"
applyTo: "custom_components/**/binary_sensor/**/*.py, custom_components/**/device_tracker/**/*.py, custom_components/**/sensor/**/*.py, custom_components/**/entity/**/*.py, custom_components/**/entity_utils/**/*.py"
paths:
  - "custom_components/**/binary_sensor/**/*.py"
  - "custom_components/**/device_tracker/**/*.py"
  - "custom_components/**/sensor/**/*.py"
  - "custom_components/**/entity/**/*.py"
  - "custom_components/**/entity_utils/**/*.py"
---

# Aruba API entity instructions

Adds to `blueprint.entities` and `haci.entities`; it does not repeat them.

## Traps

- **An entity never describes a device, or names itself, from data it does not have now.** Controller and access
  point entities link by identifier only; `utils/device_registry.update_devices` describes those devices from the
  current poll. Client entities use `entity_utils.device_info.client_device_info`. A name placeholder for an absent
  access point comes from its device's last name in the registry. An entity restored for an offline access point or
  client otherwise shows `None`, the MAC or the serial where the user saw a name.
