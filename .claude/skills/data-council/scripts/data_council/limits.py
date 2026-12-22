"""The fixed LIMITS block. Prepended to every prompt by code; a test checks it."""

LIMITS = (
    "LIMITS (always true):\n"
    "1 Bars are ours; a failed bar does not show a book is wrong.\n"
    "2 Some labels are base-rate-only.\n"
    "3 Universe = survivor-only NIFTY500 as of 2026-08-30.\n"
    "4 This run sees only the packets below; anything not in them is UNCHECKED.\n"
    "5 Missing: tangible book, cash, holdco stakes, FCF level vs market cap, 13-week drop, dated news, management quality.\n"
    "6 Gate v2 = two graders = one opinion.\n"
    "7 Advice only. No buy/sell/hold. Kite read-only. No threshold or verdict change.\n"
    "8 Every claim cites a packet field or an essence id, else write UNCHECKED.\n"
    "You have NOT read raw filings; only the packets below."
)


def with_limits(prompt: str) -> str:
    return LIMITS + "\n\n" + prompt
