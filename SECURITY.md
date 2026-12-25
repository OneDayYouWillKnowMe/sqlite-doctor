# Security

Do not post real customer data, secrets or production databases in issues. For a vulnerability, use GitHub's private vulnerability reporting if enabled. Otherwise open a minimal issue requesting a private reporting channel without exposing exploitation details.

SQLite Doctor is read-only by design, but it relies on Python and SQLite's security and cannot sandbox untrusted database formats. Use a supported, patched runtime and isolate unfamiliar files. Review generated reports before sharing because they contain schema names and aggregate counts.
