---
id: TICKET-CLOUD-E5
source_type: ticket
product: CLOUD
topic: ticket
doc_version: 7.2
date: 2025-09-20
tier: public
title: API rate limit exceeded (C-905)
status: current
error_codes: C-905
skus: NW-CLOUD-STD,NW-CLOUD-PRO
---
Subject: API rate limit exceeded (C-905)
Customer said: my script gets 429 too many requests!! tried restarting, no luck.
Agent notes: confirmed the API allows 100 requests per minute per key.
Resolution summary: Slow requests below 100 per minute. Retry with exponential backoff.
Product: NW-Cloud Dashboard | Status: resolved
