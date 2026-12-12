---
id: TICKET-S50-E3
source_type: ticket
product: S50
topic: ticket
doc_version: 3.2
date: 2025-08-15
tier: public
title: SMB share unreachable (E-7305)
status: current
error_codes: E-7305
skus: NW-S50-4B,NW-S50-2B
---
Subject: SMB share unreachable (E-7305)
Customer said: windows cannot open my shared folder on the NAS!! tried restarting, no luck.
Agent notes: confirmed SMB3 is disabled or port 445 is blocked.
Resolution summary: Enable SMB3 under Services > File Sharing. Allow port 445 in the firewall. Reset the share permissions.
Product: NW-S50 NAS | Status: resolved
