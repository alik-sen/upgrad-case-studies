---
id: TICKET-S50-T4
source_type: ticket
product: S50
topic: ticket
doc_version: 3.2
date: 2025-08-15
tier: public
title: NAS slow when copying many small files
status: current
error_codes: 
skus: NW-S50-4B,NW-S50-2B
---
Subject: NAS slow when copying many small files
Customer said: small file transfers slow hi support, nas slow when copying many small files. any idea??
Agent notes: performance tuning. checked logs, SMB signing enabled forces extra overhead.
Resolution summary: Disable SMB signing if the network is trusted; use SMB multichannel on 2.5 GbE.
Product: NW-S50 NAS | Status: resolved
