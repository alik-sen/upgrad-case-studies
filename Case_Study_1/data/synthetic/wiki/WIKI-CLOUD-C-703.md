---
id: WIKI-CLOUD-C-703
source_type: wiki
product: CLOUD
topic: err
doc_version: 7.2
date: 2025-09-20
tier: public
title: C-703: Report export timeout
status: current
error_codes: C-703
skus: NW-CLOUD-STD,NW-CLOUD-PRO
---
# C-703: Report export timeout on the NW-Cloud Dashboard

## Symptoms
Customers report that my CSV export just hangs and never downloads.

## Likely cause
The requested date range is too large.

## How to fix
1. Limit the range to 90 days.
2. Export large histories in several batches.

## Related
See the NW-Cloud Dashboard manual chapter on error codes (release 7.2).
