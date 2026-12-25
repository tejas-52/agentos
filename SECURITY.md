# Security

## Supported versions

AgentOS is at version 0.1.0. Fixes go into the `main` branch only.

## Report a problem

Please don't describe a vulnerability in a public issue.

1. If the repository's **Security** tab shows **Report a vulnerability**, use that button.
2. If it doesn't, open an issue that says only that you have a security report and need a private contact. Leave out all details.

Useful details for the private report: the version or commit, how to reproduce the problem, and what an attacker could do.

## What to look at

The protections AgentOS claims are listed in the [Security section of the README](README.md#security). A way around any of them is a security problem. The data guard finds secrets by pattern, so it can miss unusual formats. Reports of missed formats are welcome, using made-up values.
