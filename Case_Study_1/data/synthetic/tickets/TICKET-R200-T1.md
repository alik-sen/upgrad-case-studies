---
id: TICKET-R200-T1
source_type: ticket
product: R200
topic: ticket
doc_version: 2.3
date: 2025-09-01
tier: public
title: Slow upload speeds on gigabit line
status: current
error_codes: 
skus: NW-R200-EU,NW-R200-US
---
Subject: Slow upload speeds on gigabit line
Customer said: upload only 20 mbps hi support, slow upload speeds on gigabit line. any idea??
Agent notes: fw 2.1 default preset. checked logs, QoS was limiting upload to a legacy preset.
Resolution summary: Turn off QoS preset or set upload limit to 0 (unlimited) under Settings > QoS.
Product: NW-R200 Router | Status: resolved
