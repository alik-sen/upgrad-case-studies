---
id: MAN-R200-ERR-2.1
source_type: manual
product: R200
topic: err
doc_version: 2.1
date: 2024-03-01
tier: public
title: NW-R200 Router - Error codes and troubleshooting
status: superseded
error_codes: E-4021,E-4107,E-5230,E-5302,E-6015,E-6188
skus: NW-R200-EU,NW-R200-US
---
# NW-R200 Router - Error codes and troubleshooting
Document version: 2.1 | Date: 2024-03-01 | Applies to: NW-R200-EU, NW-R200-US

## About this chapter
This chapter is part of the official Northwind Devices product documentation. Read the whole chapter before starting. Screenshots may differ slightly depending on your region and the exact model. Northwind recommends keeping your product on the latest supported release at all times.

## Safety notice
Use only the power adapter supplied with the product. Do not expose the device to liquids or temperatures above 40 C. Do not open the housing; there are no user-serviceable parts inside. Dispose of the product according to local electronic waste regulations.

## Regulatory information
This product complies with the CE, FCC and RoHS directives. Operation is subject to the conditions that the device does not cause harmful interference. Changes not expressly approved by Northwind may void the user's authority to operate the equipment.

## Procedure and reference
### Error E-4021: WAN link not detected
Cause: the upstream modem is not in bridge mode or the WAN cable is faulty.
Resolution:
1. Power-cycle the modem for 30 seconds.
2. Set the modem to bridge mode.
3. Reconnect the cable to the blue WAN port and wait 2 minutes.

### Error E-4107: DHCP lease failure
Cause: the DHCP address pool is exhausted or corrupted.
Resolution:
1. Open Settings > Network > DHCP.
2. Set the pool to 192.168.8.100-192.168.8.199.
3. Save and reboot the router.

### Error E-5230: Wi-Fi radio overheated
Cause: blocked ventilation causes the radio to exceed 85 C.
Resolution:
1. Move the router to an open, ventilated spot.
2. Remove anything stacked on top.
3. Update to firmware 2.3, which enables thermal throttling.

### Error E-5302: Firmware signature invalid
Cause: the firmware image is corrupted or was downloaded from an unofficial source.
Resolution:
1. Re-download the image from the Northwind support portal.
2. Verify the SHA-256 checksum shown on the download page.
3. Upload it over a wired Ethernet connection.

### Error E-6015: Mesh node pairing timeout
Cause: the nodes are too far apart or pairing mode expired.
Resolution:
1. Place the new node within 3 metres of the main router.
2. Hold the WPS button for 3 seconds on both units.
3. Wait up to 120 seconds.

### Error E-6188: Admin lockout
Cause: five failed sign-in attempts trigger a temporary lockout.
Resolution:
1. Wait 5 minutes for the lockout to expire.
2. Sign in again with the correct password.
3. If the password is lost, perform a factory reset.

