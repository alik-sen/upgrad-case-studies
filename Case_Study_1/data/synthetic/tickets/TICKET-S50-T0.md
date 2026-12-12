---
id: TICKET-S50-T0
source_type: ticket
product: S50
topic: ticket
doc_version: 3.2
date: 2025-08-15
tier: public
title: NAS disks never spin down
status: current
error_codes: 
skus: NW-S50-4B,NW-S50-2B
---
Subject: NAS disks never spin down
Customer said: disks stay spinning all day hi support, nas disks never spin down. any idea??
Agent notes: noisy NAS in bedroom. checked logs, Indexing service wakes the disks every few minutes.
Resolution summary: Disable media indexing for shares that are rarely used and set HDD hibernation to 20 minutes.
Product: NW-S50 NAS | Status: resolved
