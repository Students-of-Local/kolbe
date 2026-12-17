# Working on Kolbe

Instructions for people and coding agents maintaining `Students-of-Local/kolbe`.

## Scope

Kolbe owns software engineering, web design & UI/UX, full-stack systems, AI/ML & agent engineering, ultrafast performance, reliability/resilience, and security engineering.
- Pure creative works (posters, print, logos, film, animation, audio, music, creative 3D, writing) belong in `Students-of-Local/hildegard`.
- Physical engineering (hardware, RTL/FPGA, PCBs/Backplane, CAD, 3D printing, DFM, BOMs, enclosures, architecture) belongs in `Students-of-Local/dunstan`.
- Models `<=3B` belong in `Students-of-Local/project-90-public`. Kolbe's floor is `DeepSeek-V4.1-Flash-1214`.

## Before you push

```sh
python3 -m unittest discover -s tests -v
node --test skills/kolbe-web/examples/inkfield/*.test.mjs skills/kolbe-web/examples/inkfield/providers/*.test.mjs
python3 skills/kolbe-web/scripts/check_design.py --logo brand/logo.svg --surface "#FFFFFF"
python3 skills/kolbe-security/scripts/security_audit.py .
```

## Rules

- Keep every Python checker pure Python 3 standard library (zero pip dependencies).
- Keep root `SKILL.md` and `skills/kolbe/SKILL.md` aligned.
- Zero em or en dashes in Markdown prose.
- Zero personal paths, private infrastructure names, or credentials anywhere in the repo.
- Every skill change must deliver measurable lift with zero regressions (`skills/kolbe-ai-ml/scripts/eval_gate.py`).
