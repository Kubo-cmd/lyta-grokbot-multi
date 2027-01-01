# LYTA risk veto spec (paper only)

Before any paper buy that has passed the 7/12 consensus, the book guards and the fee-churn gates, run a risk check. If it says no, the buy is blocked.

Kill rules (first match wins, all thresholds from env):
1. mint_authority: mint authority is still set. freeze_authority: freeze authority is still set.
2. top_holder: the largest holder, excluding pool/LP/bonding-curve and burn/incinerator accounts, holds more than LYTA_RISK_MAX_TOP_HOLDER_PCT (default 4) percent of supply.
3. top10: the top 10 non-pool holders together hold more than LYTA_RISK_MAX_TOP10_PCT (default 30) percent.
4. lookup_failed: the data lookup fails, times out, or is rate limited after retries. This counts as a block.

Sources (free, keyless):
- Solana public RPC https://api.mainnet-beta.solana.com (LYTA_RISK_RPC_URL): getAccountInfo jsonParsed on the mint for authorities; getTokenLargestAccounts + getTokenSupply for holders; getMultipleAccounts jsonParsed to resolve each large token account's owner wallet; getMultipleAccounts (base64) to read that owner wallet's program. getMultipleAccounts returns values positionally, so each result is matched to its requested address by index.
- Pool/LP/curve exclusion: a large token account is excluded when its owner wallet equals the DexScreener pair address, or the owner wallet is owned by a known AMM / pump.fun program (pump.fun bonding curve 6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P, PumpSwap pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA, Raydium AMM v4 675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8, Raydium CPMM CPMMoo8L3F4NbTegBCKVNunggL7H1ZpdTHKxQB5qKP1C, Raydium CLMM CAMMCzo5YL8w4VFF8KVHrK22GGUsp5VTaW7grrKgrWqK, Orca Whirlpool whirLbMiicVdio4qvUfM5KAg6Ct8VwpYzGff3uctyCc, Meteora DLMM LBUZKhRxPF3XUpBCjp4YzTKgLccjZhTSDM9YuVaPwxo, Meteora DAMM v2 cpamdpZCGKUy5JxQXB4dcpGPiikHawvSWAd6mEn1sGG, Meteora pools Eo7WjKq67rjJQSZxS6z3YkapzY3eMj6Xy8X5EQVn5UaB). Burn/incinerator: owner 1nc1nerator11111111111111111111111111111111 or the system program address 11111111111111111111111111111111. If any large account's owner cannot be resolved, the RPC holder result is not trusted and the fallback is used.
- Fallback: on this Mac the public RPC currently answers getTokenLargestAccounts with HTTP 429 "Too many requests for a specific RPC call" while getAccountInfo and getTokenSupply work. So when the holder lookup fails, use the public RugCheck report https://api.rugcheck.xyz/v1/tokens/<mint>/report (LYTA_RISK_RUGCHECK=1 default on): topHolders[].pct, exclude holders whose owner or address is the pair address or is listed in knownAccounts with type AMM. LOCKER entries (for example Jupiter Locker) are vesting/stake locks, not pools, so they still count as holders. Use RugCheck mintAuthority/freezeAuthority if the RPC authority lookup failed. Record source "rpc" or "rugcheck".
- Rate limits: on HTTP 429 or 5xx retry up to LYTA_RISK_RPC_RETRIES (default 2) with backoff 0.5s, 1.5s, honoring Retry-After up to 3s. Per-request timeout LYTA_RISK_TIMEOUT_SEC (default 6). After a lookup failure, do not call that source again for LYTA_RISK_FAIL_BACKOFF_SEC (default 60); during that window the result is a lookup_failed block from cache.
- Cache per mint for LYTA_RISK_CACHE_SEC (default 600), persisted in run-logs/risk_cache.json so restarts keep it. Failed lookups are cached only for the failure backoff window.

Recording:
- Veto reason string starts with "risk veto:", e.g. "risk veto: top_holder 6.14% > 4%", so last_decision becomes "Skipped: risk veto: ..." and the dashboard activity feed shows it as Skipped.
- Book counters "risk": checks, passed, vetoed, counts by reason {mint_authority, freeze_authority, top_holder, top10, lookup_failed}, and the last LYTA_RISK_RECENT_N (default 20) vetoes {tick, time, symbol, token, reason, detail, source, buy_votes}. Also append an alert "tick N: risk veto SYMBOL (reason)" and print it to stderr.
- /api/state (trading_desk_state.json): "risk_veto": {enabled, thresholds, checks, passed, vetoed, counts, recent, last_reason}.
- LYTA_RISK_ENABLED=0 disables the veto.

Idea only from PumpDesk (AGPL); no code copied.
