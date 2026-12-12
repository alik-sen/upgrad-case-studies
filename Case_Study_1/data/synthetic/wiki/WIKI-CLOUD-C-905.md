---
id: WIKI-CLOUD-C-905
source_type: wiki
product: CLOUD
topic: err
doc_version: 7.2
date: 2025-09-20
tier: public
title: C-905: API rate limit exceeded
status: current
error_codes: C-905
skus: NW-CLOUD-STD,NW-CLOUD-PRO
---
# C-905: API rate limit exceeded on the NW-Cloud Dashboard

## Symptoms
Customers report that my script gets 429 too many requests.

## Likely cause
The API allows 100 requests per minute per key.

## How to fix
1. Slow requests below 100 per minute.
2. Retry with exponential backoff.

## Related
See the NW-Cloud Dashboard manual chapter on error codes (release 7.2).
