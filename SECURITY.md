# Security policy — MELVIA Demo

This repository is a demonstration project, not the production MELVIA service.

## Never commit

- `.env` files (except the sanitized `.env.example` template)
- Production database files, customer/order exports, uploaded media, or backups
- Payment, SMS, reCAPTCHA, shipping, hosting, or database credentials
- Private keys, certificates, access tokens, session cookies, or personal data
- Production-only domain names, internal hostnames, or deployment identifiers

The repository `.gitignore` excludes common local and secret-bearing files. It is a safety net, not a guarantee. Review `git status` and scan staged changes before every push.

## If a secret is exposed

Revoke or rotate it with the provider immediately. Removing it in a later commit does not erase it from Git history.

## Scope

Do not use this demo to accept real payments, collect real customer data, or send real SMS messages. External integrations are disabled by default.
