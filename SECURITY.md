# Security

## Reporting
Use GitHub's private vulnerability reporting for this repository (Security tab, "Report a vulnerability"). Do not open a public issue for a security problem.

## Scope
- The validators (Python, JS, Kotlin) and the weather proxy in `weather/server/`.
- The proxy never ships a provider key to clients. Keys come from environment variables only.
- Greetings are not weather alerts and do not replace official warnings.

## If you find a leaked key
Revoke it with the provider first, then report it.
