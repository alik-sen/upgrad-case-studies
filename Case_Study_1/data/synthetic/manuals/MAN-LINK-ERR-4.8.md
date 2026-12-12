---
id: MAN-LINK-ERR-4.8
source_type: manual
product: LINK
topic: err
doc_version: 4.8
date: 2024-05-20
tier: public
title: NW-Link Mobile App - Error codes and troubleshooting
status: superseded
error_codes: L-1001,L-1042,L-2010,L-2203,L-3005,L-3150
skus: NW-LINK-IOS,NW-LINK-AND
---
# NW-Link Mobile App - Error codes and troubleshooting
Document version: 4.8 | Date: 2024-05-20 | Applies to: NW-LINK-IOS, NW-LINK-AND

## About this chapter
This chapter is part of the official Northwind Devices product documentation. Read the whole chapter before starting. Screenshots may differ slightly depending on your region and the exact model. Northwind recommends keeping your product on the latest supported release at all times.

## Safety notice
Use only the power adapter supplied with the product. Do not expose the device to liquids or temperatures above 40 C. Do not open the housing; there are no user-serviceable parts inside. Dispose of the product according to local electronic waste regulations.

## Regulatory information
This product complies with the CE, FCC and RoHS directives. Operation is subject to the conditions that the device does not cause harmful interference. Changes not expressly approved by Northwind may void the user's authority to operate the equipment.

## Procedure and reference
### Error L-1001: Sign-in token expired
Cause: the session token expired because the phone clock is wrong or the app is outdated.
Resolution:
1. Update the app to the latest version.
2. Enable automatic date and time on the phone.
3. Sign in again.

### Error L-1042: Device not found on local network
Cause: the phone is on a different network, a VPN is active, or local network permission is off.
Resolution:
1. Connect the phone to the same Wi-Fi as the router.
2. Turn off any VPN.
3. On iOS allow the Local Network permission for the app.

### Error L-2010: Sync stalled
Cause: a corrupt item blocks the sync queue.
Resolution:
1. Open Settings > Sync > Reset sync queue.
2. Clear the app cache.
3. Keep the app in the foreground until it finishes.

### Error L-2203: Push notifications missing
Cause: notifications are disabled by the OS or the push token is stale.
Resolution:
1. Enable notifications for the app in OS settings.
2. Exempt the app from battery optimization.
3. Sign out and in to re-register the push token.

### Error L-3005: Config import rejected
Cause: the config file is for a different product or a newer app version.
Resolution:
1. Use a file exported from the same product.
2. Export again from an app version equal or older than the importing app.
3. Retry the import.

### Error L-3150: Biometric unlock loop
Cause: the biometric enrollment is out of sync with the app.
Resolution:
1. Open Settings > Security and disable biometric unlock.
2. Restart the app.
3. Enable biometric unlock again.

