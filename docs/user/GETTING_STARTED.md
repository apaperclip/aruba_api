# Getting Started with Aruba API

Aruba API connects Home Assistant to an [Aruba Instant](https://www.arubanetworks.com/products/wireless/access-points/instant-access-points/)
Wi-Fi cluster through the REST API of its virtual controller. It shows each access point as a device, reports how many
clients each one serves, and tracks the presence of the wireless clients you choose.

## Supported devices

Aruba Instant (IAP) clusters whose virtual controller offers the REST API.

Tested with:

| Firmware         | Access points  |
| ---------------- | -------------- |
| ArubaOS 8.6.0.25 | AP-315, AP-215 |

Other Aruba Instant firmware that offers `allow-rest-api` is expected to work, but has not been tested.

## Unsupported devices

- Access points managed by an Aruba Mobility Controller or Aruba Central in controller mode — they have no Instant
  virtual controller to ask.
- AOS-CX and AOS-S switches.

## Prerequisites

- Home Assistant 2026.11.0 or newer.
- Home Assistant can reach the virtual controller over HTTPS, by default on port 4343.

1. **Enable the REST API** on the cluster. On the master access point's command line:

   ```text
   configure terminal
   allow-rest-api
   exit
   commit apply
   ```

2. **Note the address to connect to**: the virtual controller IP address (VC IP) if the cluster has one, otherwise the
   master access point's IP address. The REST API answers only on the master.
3. **Have an administrator account** for the cluster. The integration only reads, but it has not been tested with a
   read-only account.

## Installation

### Via the Marketplace (recommended)

1. Go to **Settings** → **Marketplace**
2. Add this repository as a custom repository: `https://github.com/apaperclip/aruba_api`, category "Integration". The
   Marketplace asks you to connect a GitHub account for repositories outside its catalog.
3. Open "Aruba API" and click "Download"

A restart is not needed for the first installation; updates and removal ask for one.

### Manual Installation

1. Download the latest release from the [releases page](https://github.com/apaperclip/aruba_api/releases)
2. Extract the `aruba_api` folder from the archive
3. Copy it to `custom_components/aruba_api/` in your Home Assistant configuration directory
4. Restart Home Assistant

## Configuration

1. Go to **Settings** → **Devices & services**.
2. Select **Add integration** and search for **Aruba API**.
3. Fill in the form:

| Field                  | Description                                                                                                                                                       |
| ---------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Host                   | The virtual controller or master access point: an IP address, a hostname, or an HTTPS URL. A port in the URL (`https://192.0.2.1:4343`) overrides the Port field. |
| Port                   | The HTTPS port of the REST API. The default is 4343.                                                                                                              |
| Username               | The administrator account.                                                                                                                                        |
| Password               | Its password.                                                                                                                                                     |
| Verify SSL certificate | Check the controller's TLS certificate. Turn it off only when the controller uses a certificate Home Assistant cannot trust, such as the factory one.             |

The integration connects once to check the settings before it saves them. It names the entry after the cluster, which
you can rename at any time.

Adding the same cluster twice — even under a different address — is refused: the integration recognises a cluster by
the serial numbers of its access points.

## Configuration options

After setup, select **Configure** on the integration's entry:

| Option           | Description                                                                                                                                                                                                              |
| ---------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Clients to track | The wireless clients that get a device in Home Assistant. The list holds every client the integration has seen since setup, named clients first, offline ones marked. Clearing a client removes its device and entities. |

To change the host, port or TLS verification later, use **Reconfigure** on the same menu. New credentials go through
**Reauthenticate**, which Home Assistant offers by itself when the controller rejects the stored ones.

## What gets created

- **The virtual controller** — one device named after the cluster.
- **One device per access point**, reached through the virtual controller.
- **One device per selected client**, reached through the access point it is connected to.

On the integration's page the devices sit in two groups under the entry: **Cluster & access points** and
**Wi-Fi clients**. Deleting a group from its three-dot menu deletes its devices and entities; reloading the integration
creates the group again with the devices it currently finds, but names and settings you gave them are gone.

Every entity is listed in the [reference](CONFIGURATION.md#entities). Client device trackers start disabled: enable the
ones you want under the client's device page.

## Removing the integration

1. Go to **Settings** → **Devices & services** and select **Aruba API**.
2. Next to the entry, select the three-dot menu, then **Delete**.
3. To remove the files too, delete the integration in the **Marketplace**, or remove `custom_components/aruba_api/`
   if you installed it manually, and restart Home Assistant.
4. Optionally turn the REST API off again on the master access point (`no allow-rest-api`, then `commit apply`).

## Next steps

- [Reference](CONFIGURATION.md) — entities, data updates, known limitations, troubleshooting
- [Examples](EXAMPLES.md) — automations and dashboard cards

## Support

- **Issues**: [GitHub Issues](https://github.com/apaperclip/aruba_api/issues)
- **Discussions**: [GitHub Discussions](https://github.com/apaperclip/aruba_api/discussions)
