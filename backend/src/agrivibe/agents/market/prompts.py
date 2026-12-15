"""Market-specific part of the shared structured language extraction."""

MARKET_PROMPT = """
Use market_price for paddy price lookups, including trends and guaranteed prices. Use sell_decision
for whether to sell or wait. These take precedence over knowledge and agricultural decision.
Keep a reply to a pending field or variety question as reply. Copy the full variety verbatim
(including unsupported names such as Keeri Samba), excluding the word rice. Never assume a variety.
For market_price choose market_kind: quote, guaranteed, comparison (market vs guaranteed),
trend (change over time), or future (a forecast). Copy the requested week verbatim or null.
If both varieties or all varieties are explicitly requested set both_varieties true.
For other topics use null for variety and week, quote for market_kind and false for both_varieties.
"""
