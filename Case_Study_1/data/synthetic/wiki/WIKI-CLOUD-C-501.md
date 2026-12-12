---
id: WIKI-CLOUD-C-501
source_type: wiki
product: CLOUD
topic: err
doc_version: 7.2
date: 2025-09-20
tier: public
title: C-501: Device offline in dashboard
status: current
error_codes: C-501
skus: NW-CLOUD-STD,NW-CLOUD-PRO
---
# C-501: Device offline in dashboard on the NW-Cloud Dashboard

## Symptoms
Customers report that the dashboard shows my device offline although it works locally.

## Likely cause
Outbound port 8883 is blocked or the device clock is wrong.

## How to fix
1. Allow outbound TCP port 8883.
2. Check that NTP time sync is working on the device.
3. Re-pair the device.

## Related
See the NW-Cloud Dashboard manual chapter on error codes (release 7.2).
