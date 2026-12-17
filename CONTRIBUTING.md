# Contributing to Kolbe

1. Keep pull requests focused on one concern and backed by automated tests in `tests/`.
2. Do not add `<=3B` or LFM-specific scaffolding; Kolbe's model floor is `DeepSeek-V4.1-Flash-1214`.
3. Keep all Python verification scripts on Python 3 stdlib only.
4. Preserve SPDX license headers and update `LICENSING.md` if adding third-party files.
5. Run `python3 -m unittest discover -s tests -v` and `python3 skills/kolbe-security/scripts/security_audit.py .` before opening a PR.
