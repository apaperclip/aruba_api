# Reference

Setup and options are in [Getting started](GETTING_STARTED.md). This page lists what the integration provides, how it
gets its data, what it cannot do, and how to fix common problems.

## Entities

Entity names below are as shown in Home Assistant; each one is prefixed with its device's name.

### Virtual controller

The device named after the cluster.

| Entity                           | Type          | Description                                                                                                                                    |
| -------------------------------- | ------------- | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| Connected                        | Binary sensor | Whether the last poll of the REST API succeeded. Stays available when the controller cannot be reached, so you can automate on it. Diagnostic. |
| Connected clients                | Sensor        | Wireless clients in the whole cluster.                                                                                                         |
| Access points                    | Sensor        | Access points in the cluster. Diagnostic.                                                                                                      |
| Master access point              | Sensor        | Name of the access point that is currently the master. Diagnostic.                                                                             |
| Master IP address                | Sensor        | IP address of the current master access point — not the virtual controller's address. Diagnostic.                                              |
| _Access point_ connected clients | Sensor        | One per access point: its client count, repeated on the controller so every count is on one device page.                                       |

### Each access point

| Entity            | Type          | Description                                                                                          |
| ----------------- | ------------- | ---------------------------------------------------------------------------------------------------- |
| Connected         | Binary sensor | Whether the access point was in the last poll. An access point that goes offline stays, showing off. |
| Master            | Binary sensor | Whether it is the cluster's master. Diagnostic.                                                      |
| Connected clients | Sensor        | Wireless clients on this access point.                                                               |
| IP address        | Sensor        | Its IP address. Diagnostic.                                                                          |

### Each selected client

Only for the clients chosen under [Clients to track](GETTING_STARTED.md#configuration-options). Disabled by default:
enable the ones you need on the client's device page.

| Entity                  | Type           | Description                                                                                                                                     |
| ----------------------- | -------------- | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| _Client_                | Device tracker | **Home** while the client is connected to the cluster, **Away** when it is not. Carries its IP address, hostname and MAC address as attributes. |
| IP address              | Sensor         | The client's IP address. Diagnostic.                                                                                                            |
| Associated access point | Sensor         | The access point the client is connected to. Diagnostic.                                                                                        |

### Unavailable or unknown

- **Unavailable**: the last poll failed all three attempts, or the access point or client is not in it any more.
- **Unknown**: the poll succeeded, but the controller did not report that value this time.

## Data updates

The integration polls the virtual controller every 30 seconds. Each poll runs `show aps`, `show client debug`,
`show summary` and `show version` over the REST API in one session, which it keeps between polls. The integration only
reads — it never changes the cluster's configuration.

A poll that fails for a reason that can be gone a moment later — the connection, a rejected session, a master failover,
an answer the integration cannot read — is tried again after 5 seconds, and once more after another 15 seconds, with a
fresh session where the session may be at fault. Short outages, such as an access point renewing its address, are
covered that way without anything changing in Home Assistant.

Only a poll that fails all three attempts makes the entities unavailable; Home Assistant logs it once, then once more
when it recovers. When the controller rejects the credentials, Home Assistant asks you to reauthenticate straight away.

## Known limitations

- **No discovery.** Add the cluster by hand; Home Assistant does not find it on the network.
- **No YAML.** Setup is from the UI only; an `aruba` entry under `device_tracker:` in `configuration.yaml` is not
  imported.
- **Access points have no MAC address link.** Aruba Instant 8.6 does not report access point MAC addresses in
  `show aps`, so access point devices are identified by serial number and are not linked to the same hardware in other
  integrations.
- **An access point that is gone for good stays** as a device that shows **Connected** off, because the integration
  cannot tell a switched-off access point from a removed one. Delete it from its device page; see
  [Removing an access point](#removing-an-access-point).
- **Renaming an access point on the controller** renames its device on the next poll, but its client count on the
  controller device keeps the old name until the integration is reloaded.
- **Replacing every access point at once** while Home Assistant is not running makes the cluster look new: reconfigure
  and reauthenticate refuse it as a different cluster. Remove the entry and add it again. Replacing them one by one is
  followed automatically.
- **The client list in the options** only holds clients seen since setup.

## Removing an access point

An access point that has left the cluster can be deleted: open its device page, select the three-dot menu, then
**Delete**. Its entities and its client count on the controller device go with it; its clients move to the access point
they are connected to now. Access points that are still in the cluster, the controller and client devices cannot be
deleted this way — clients are removed by clearing them in the options.

## Troubleshooting

### "The REST API is not enabled on the controller"

The cluster does not accept REST requests. Run `allow-rest-api` on the master access point, as described under
[Prerequisites](GETTING_STARTED.md#prerequisites).

### "Connect to the Aruba Instant master AP or virtual controller address"

The address belongs to an access point that is not the master. Use the virtual controller IP address, or the current
master's address shown by the **Master IP address** sensor.

### "Failed to connect"

Home Assistant cannot reach the controller over HTTPS. Check the address and port (4343 by default), and that a
firewall or VLAN does not block Home Assistant. If the controller uses its factory certificate, turn off
**Verify SSL certificate** under **Reconfigure**.

### "The controller returned malformed or unsupported command output"

The controller answered, but in a format the integration cannot read, or without any access point serial numbers to
identify the cluster by. Please [open an issue](https://github.com/apaperclip/aruba_api/issues) with the firmware
version and the integration's diagnostics.

### Two Aruba setups share access points

A repair under **Settings** → **System** → **Repairs** says two entries reach the same cluster. It appears after the
access point that identified one entry left the cluster, when another entry already uses one of the access points that
remain — usually because the same cluster was added twice. Delete the entry you do not need; the repair clears itself
on the next poll.

### Debug logging

Add to `configuration.yaml` and restart Home Assistant:

```yaml
logger:
  default: warning
  logs:
    custom_components.aruba_api: debug
    aioarubainstant: debug
```

Or enable debug logging for the integration from its entry in **Settings** → **Devices & services**.

### Diagnostics

Download them from the integration's entry: three-dot menu → **Download diagnostics**. Credentials, addresses, names,
MAC addresses and serial numbers are redacted.

## Related documentation

- [Getting started](GETTING_STARTED.md)
- [Examples](EXAMPLES.md)
