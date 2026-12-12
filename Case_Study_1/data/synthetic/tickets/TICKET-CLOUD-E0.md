---
id: TICKET-CLOUD-E0
source_type: ticket
product: CLOUD
topic: ticket
doc_version: 7.2
date: 2025-09-20
tier: public
title: Device offline in dashboard (C-501)
status: current
error_codes: C-501
skus: NW-CLOUD-STD,NW-CLOUD-PRO
---
Subject: Device offline in dashboard (C-501)
Customer said: the dashboard shows my device offline although it works locally!! tried restarting, no luck.
Agent notes: confirmed outbound port 8883 is blocked or the device clock is wrong.
Resolution summary: Allow outbound TCP port 8883. Check that NTP time sync is working on the device. Re-pair the device.
Product: NW-Cloud Dashboard | Status: resolved
