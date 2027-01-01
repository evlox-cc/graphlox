# 03 — Current Pricing Configuration

**Date:** 2026-12-31  
**Updatable Config:** [pricing_config.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/033/pricing_config.json)

---

## 1. Verified Official Anthropic Pricing (`claude.com`, `2026-12-31`)

| Model | Base Input | Base Output | Cache Write (5m TTL) | Cache Read (Hit) | Min Cacheable | Status |
|---|---:|---:|---:|---:|---:|---|
| **`claude-sonnet-5-6`** *(selected)* | `\$2.00/MTok` | `\$10.00/MTok` | `\$2.50/MTok` | **`\$0.10/MTok`** | `1,024` | Current verified |
| `claude-haiku-5-5` *(≤100K)* | `\$0.10/MTok` | `\$0.50/MTok` | `\$0.125/MTok` | `\$0.01/MTok` | `1,024` | Current verified |
| `claude-opus-5-6` | `\$4.00/MTok` | `\$20.00/MTok` | `\$5.00/MTok` | `\$0.20/MTok` | `1,024` | Current verified |
| `claude-sonnet-4-5` | `\$3.00/MTok` | `\$15.00/MTok` | `\$3.75/MTok` | `\$0.30/MTok` | `1,024` | Stale/historical (`2026-12-30`) — do not use |

## 2. Balance & Key Safety Disclosure

- **API key protection:** `ANTHROPIC_API_KEY` was neither read, printed, nor transmitted during preflight.
- **Account balance cannot be verified programmatically:** Anthropic's Messages API does not expose remaining prepaid credit balance without billing console access. **The user MUST verify their remaining Anthropic balance** (after the previous `\$1.676404` run from an estimated `\$2.90`, remaining balance may be only `~\$1.22` unless topped up!) before approving a spending cap.
