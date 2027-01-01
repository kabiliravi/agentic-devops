---
name: mongodb
description: "Browse MongoDB databases, run reviewed MongoDB JSON batches, inspect metadata, back up and restore data, or set up a development server."
---

# MongoDB

## When to use

Use for an authorized MongoDB connection or a reviewed development installation.

Choose J for direct local browsing or select SSH for a remote client. Use J in a collection grid for JSON filters, export and reviewed import by _id.

## Prerequisites

Python 3.10+, a trusted PATH and PyMongo 4.8+ for data access. Check mongodump and mongorestore for backups.
Use verified TLS for remote database access. Check the [setup plan](references/plan.md).

## Inputs to gather

Review the client host, database endpoint, port, user, target environment and intended scope.
Ask for passwords only in the hidden terminal prompt.

## Steps

Run `python -B scripts/cli.py`. Follow the [walkthrough](README.md#walk-through-the-task).
B opens databases and collections. M opens server setup in the main menu.
Use read-only access first. Review every requested write and confirm the target before RUN.
Back up before restore or destructive changes. Do not send data or credentials to AI.

## Verification

Check the service, database list, metadata and a known record. Review I for history.
Verify backups using an isolated test restore and compare indexes and record counts.

## Rollback

Cancel before execution or restore a tested backup after reviewing partial changes.
Preserve existing server data and volumes. K manages local sign-in and expiration.

## Safety notes

Use structured filters for untrusted input. The command editor can modify or delete data.
Require explicit approval for destructive changes. Check permissions, current costs,
network isolation and backup coverage. Keep production changes outside the setup wizard.
