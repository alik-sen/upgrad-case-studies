---
id: WIKI-LINK-L-2203
source_type: wiki
product: LINK
topic: err
doc_version: 5.1
date: 2025-10-01
tier: public
title: L-2203: Push notifications missing
status: current
error_codes: L-2203
skus: NW-LINK-IOS,NW-LINK-AND
---
# L-2203: Push notifications missing on the NW-Link Mobile App

## Symptoms
Customers report that I never get alerts on my phone.

## Likely cause
Notifications are disabled by the OS or the push token is stale.

## How to fix
1. Enable notifications for the app in OS settings.
2. Exempt the app from battery optimization.
3. Sign out and in to re-register the push token.

## Related
See the NW-Link Mobile App manual chapter on error codes (release 5.1).
