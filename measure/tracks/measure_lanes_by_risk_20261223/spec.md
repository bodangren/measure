# Lanes by risk

Source: PM decision of 2026-12-23. It applies to all repos. Live by 2026-12-24 18:00.

## Lanes

| Lane | When | Reviews and acceptance |
|---|---|---|
| Light | No code, or code with no user, data, or sign-in effect | Code: the project checks and Review A. No strategy, spec review, or acceptance. No code: no review; the result line on the card is the proof. |
| Standard | All other code | Review A always. Review B only for sign-in, permissions, student data, payments, or a public route. Review C or the browser review only for a screen or a public contract, never both for one screen. A screen and a separate public contract need both. Each page and route handler of both Next.js routers is a public route. One final acceptance for the card. A phase acceptance only when the phase goes live by itself or changes a database. |
| Full | Sign-in, permissions, data migration, deletion of data, payments | All reviews that apply to the files, phase acceptance, and final acceptance. |

## Rules

1. A script gives the lane from the changed files. A person can only raise it. An unknown answer is standard.
2. A second round reads only the fixes and their tests, with the same reviewer. After round 2, an open point that loses no data, opens no access, and breaks no user step becomes a follow-up card.
3. One review for each kind and revision. A result stays valid while the files that it read are unchanged, test files included. A review counts for the phase that it audited.
4. A lane applies to each phase from the files of that phase. A later phase does not reach back. A card already in work changes lane at its next phase. No restart.
5. Each tenth standard or light code card gets the full set, as a measurement, until 20 such checks are recorded or 2027-01-31. It blocks no gate.
6. A failing check prints the last 30 lines of its output.
