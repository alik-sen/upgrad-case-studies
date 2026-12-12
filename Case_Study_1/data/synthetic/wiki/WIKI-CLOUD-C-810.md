---
id: WIKI-CLOUD-C-810
source_type: wiki
product: CLOUD
topic: err
doc_version: 7.2
date: 2025-09-20
tier: public
title: C-810: SSO login loop
status: current
error_codes: C-810
skus: NW-CLOUD-STD,NW-CLOUD-PRO
---
# C-810: SSO login loop on the NW-Cloud Dashboard

## Symptoms
Customers report that the company login keeps looping back to the sign-in page.

## Likely cause
SAML clock skew or a wrong ACS URL.

## How to fix
1. Make sure the identity provider clock is within 2 minutes of real time.
2. Verify the ACS URL in the SSO settings matches the identity provider.

## Related
See the NW-Cloud Dashboard manual chapter on error codes (release 7.2).
