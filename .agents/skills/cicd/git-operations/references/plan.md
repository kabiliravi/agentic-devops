# Repository operation checklist

1. Verify host, current directory, origin fetch and push URLs, current branch and Git identity.
2. Inspect status and staged changes. Preserve a backup and record the original HEAD.
3. Preview exactly one operation. Confirm its impact, authorization and recovery limits.
4. Verify the resulting SHA or GitHub Actions run. Check workflow side effects separately.
5. After interruption, inspect the checkout and remote before using Q. An ambiguous
   push can have succeeded even when the response was lost. Never replay it blindly.

Use the [operator guide](../README.md) for credential recovery and the
[rollback instructions](../SKILL.md#rollback) for approved remediation.

For read-only browsing verify the provider, workspace, repository and ref.
For a new remote verify its URL before adding it and inspect fetch and push
URLs afterward. Removing a remote can discard remote-tracking refs. Review
those refs and preserve commits before approving rollback. Keep any partial
clone for inspection. Do not remove existing user folders.
