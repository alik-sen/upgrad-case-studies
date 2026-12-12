---
id: MAN-S50-ERR-3.2
source_type: manual
product: S50
topic: err
doc_version: 3.2
date: 2025-08-15
tier: public
title: NW-S50 NAS - Error codes and troubleshooting
status: current
error_codes: E-7010,E-7044,E-7120,E-7305,E-7411,E-7502
skus: NW-S50-4B,NW-S50-2B
---
# NW-S50 NAS - Error codes and troubleshooting
Document version: 3.2 | Date: 2025-08-15 | Applies to: NW-S50-4B, NW-S50-2B

## About this chapter
This chapter is part of the official Northwind Devices product documentation. Read the whole chapter before starting. Screenshots may differ slightly depending on your region and the exact model. Northwind recommends keeping your product on the latest supported release at all times.

## Safety notice
Use only the power adapter supplied with the product. Do not expose the device to liquids or temperatures above 40 C. Do not open the housing; there are no user-serviceable parts inside. Dispose of the product according to local electronic waste regulations.

## Regulatory information
This product complies with the CE, FCC and RoHS directives. Operation is subject to the conditions that the device does not cause harmful interference. Changes not expressly approved by Northwind may void the user's authority to operate the equipment.

## Procedure and reference
### Error E-7010: Drive not recognized
Cause: the drive is not seated or is not on the supported drive list.
Resolution:
1. Power down and reseat the drive in its bay.
2. Check the model against the supported drive list.
3. Run the SMART test from Storage > Disks.

### Error E-7044: RAID degraded
Cause: one member drive has failed.
Resolution:
1. Identify the failed drive by its red bay light.
2. Insert a replacement of equal or larger size in the same bay.
3. The rebuild starts automatically and takes about 1 hour per TB; do not power off.

### Error E-7120: Volume mount failure after power loss
Cause: the file system was not cleanly unmounted.
Resolution:
1. Open Storage > Maintenance.
2. Choose Check File System on the offline volume.
3. Remount the volume when the check completes.

### Error E-7305: SMB share unreachable
Cause: SMB3 is disabled or port 445 is blocked.
Resolution:
1. Enable SMB3 under Services > File Sharing.
2. Allow port 445 in the firewall.
3. Reset the share permissions.

### Error E-7411: Snapshot quota exceeded
Cause: snapshot retention is larger than the reserved quota.
Resolution:
1. Open Snapshots and delete the oldest snapshots.
2. Set the retention policy to 14 days.
3. Increase the quota if needed.

### Error E-7502: Fan failure
Cause: the fan module is blocked or has failed.
Resolution:
1. Clean the vents with compressed air.
2. If the alarm persists, replace the fan module (SKU NW-S50-FAN).
3. Power on and confirm the alarm cleared.

