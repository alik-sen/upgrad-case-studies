---
id: MAN-CLOUD-ERR-6.9
source_type: manual
product: CLOUD
topic: err
doc_version: 6.9
date: 2024-04-05
tier: public
title: NW-Cloud Dashboard - Error codes and troubleshooting
status: superseded
error_codes: C-501,C-512,C-620,C-703,C-810,C-905
skus: NW-CLOUD-STD,NW-CLOUD-PRO
---
# NW-Cloud Dashboard - Error codes and troubleshooting
Document version: 6.9 | Date: 2024-04-05 | Applies to: NW-CLOUD-STD, NW-CLOUD-PRO

## About this chapter
This chapter is part of the official Northwind Devices product documentation. Read the whole chapter before starting. Screenshots may differ slightly depending on your region and the exact model. Northwind recommends keeping your product on the latest supported release at all times.

## Safety notice
Use only the power adapter supplied with the product. Do not expose the device to liquids or temperatures above 40 C. Do not open the housing; there are no user-serviceable parts inside. Dispose of the product according to local electronic waste regulations.

## Regulatory information
This product complies with the CE, FCC and RoHS directives. Operation is subject to the conditions that the device does not cause harmful interference. Changes not expressly approved by Northwind may void the user's authority to operate the equipment.

## Procedure and reference
### Error C-501: Device offline in dashboard
Cause: outbound port 8883 is blocked or the device clock is wrong.
Resolution:
1. Allow outbound TCP port 8883.
2. Check that NTP time sync is working on the device.
3. Re-pair the device.

### Error C-512: Pairing code expired
Cause: pairing codes are only valid for a short time.
Resolution:
1. Generate a new pairing code in Devices > Add device.
2. Enter it on the device within 30 minutes.

### Error C-620: Alert rule limit reached
Cause: the plan limits the number of alert rules.
Resolution:
1. Delete unused rules in Alerts > Rules.
2. The Standard plan allows 10 rules; upgrade to Pro for more.

### Error C-703: Report export timeout
Cause: the requested date range is too large.
Resolution:
1. Limit the range to 90 days.
2. Export large histories in several batches.

### Error C-810: SSO login loop
Cause: SAML clock skew or a wrong ACS URL.
Resolution:
1. Make sure the identity provider clock is within 2 minutes of real time.
2. Verify the ACS URL in the SSO settings matches the identity provider.

### Error C-905: API rate limit exceeded
Cause: the API allows 100 requests per minute per key.
Resolution:
1. Slow requests below 100 per minute.
2. Retry with exponential backoff.

