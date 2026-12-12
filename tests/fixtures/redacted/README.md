# Synthetic statement fixtures

Committed layout-faithful PDFs built from invented statement chrome and
synthetic integer-cent amounts. PII appears only as tokens (`[TOKEN_N]`).

- `chase_credit_card_sample.pdf` — synthetic Chase Ultimate Rewards card PDF for
  `ChaseCreditCardAdapter` (dogfood parse path).
- `chase_credit_card_sample.probe.json` — opaque boolean/count probe (safe to open
  in Cursor).
- `schwab_checking_sample.pdf` — synthetic Schwab Bank Investor Checking PDF for
  `SchwabCheckingAdapter`.
- `schwab_checking_sample.probe.json` — opaque probe for the Schwab checking fixture.

Do not open the PDF body in Cursor chat. Use QA scripts / adapter error codes /
probe JSON only.
