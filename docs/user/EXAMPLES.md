# Examples

Automations and dashboard cards built on Aruba API. The entity IDs assume a cluster named **Office**, an access point
named **lobby** and a tracked client named **phone** — replace them with yours, which you find on each device page.

Client device trackers start disabled; enable the phone's tracker on its device page first.

## Automations

### Notify when a phone leaves home

Presence from Wi-Fi: the phone counts as away once it has been off the cluster for ten minutes, which rides out short
drops when it sleeps.

```yaml
alias: Phone left home
triggers:
  - trigger: state
    entity_id: device_tracker.phone
    from: home
    to: not_home
    for:
      minutes: 10
actions:
  - action: notify.notify
    data:
      message: "The phone left home."
```

### Alert when an access point goes offline

```yaml
alias: Access point offline
triggers:
  - trigger: state
    entity_id: binary_sensor.lobby_connected
    from: "on"
    to: "off"
    for:
      minutes: 2
actions:
  - action: notify.notify
    data:
      message: "The lobby access point dropped out of the Wi-Fi cluster."
```

### Alert when Home Assistant loses the controller

The controller's **Connected** sensor stays available when the REST API stops answering, so it can trigger on that.

```yaml
alias: Aruba controller unreachable
triggers:
  - trigger: state
    entity_id: binary_sensor.office_connected
    to: "off"
    for:
      minutes: 5
actions:
  - action: persistent_notification.create
    data:
      title: Aruba controller unreachable
      message: "Home Assistant has not reached the Aruba virtual controller for five minutes."
```

### Tell someone when the master changes

A master failover is normal, but a frequent one points at a flaky access point.

```yaml
alias: Aruba master changed
triggers:
  - trigger: state
    entity_id: sensor.office_master_access_point
conditions:
  - condition: template
    value_template: "{{ trigger.from_state.state not in ['unknown', 'unavailable'] }}"
actions:
  - action: notify.notify
    data:
      message: "The Aruba master moved from {{ trigger.from_state.state }} to {{ trigger.to_state.state }}."
```

## Dashboard cards

### Clients per access point

The controller device carries every access point's client count, so one card shows them all:

```yaml
type: entities
title: Wi-Fi clients
entities:
  - entity: sensor.office_connected_clients
    name: Whole cluster
  - entity: sensor.office_lobby_connected_clients
    name: Lobby
```

### Client count history

```yaml
type: history-graph
title: Wi-Fi clients today
hours_to_show: 24
entities:
  - sensor.office_connected_clients
```

### Who is home

```yaml
type: glance
title: Presence
entities:
  - device_tracker.phone
```

## Related documentation

- [Getting started](GETTING_STARTED.md)
- [Reference](CONFIGURATION.md)
