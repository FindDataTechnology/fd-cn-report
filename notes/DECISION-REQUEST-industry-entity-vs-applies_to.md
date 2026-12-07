# Decision Request: Entity-Based Industry Classification vs. `applies_to` String Matching

## Context

The task is to replace the hardcoded `_BANK_SUBTYPE_BY_TICKER` dict in `indicators_client.py:profile_company()` with an entity-based industry lookup using the `entities` + `entity_relationships` tables (populated by `sw-industry-sync` with 31 申万 L1 industries and 5,198 stock→industry links).

Two specs are in conflict:

---

### Spec A: `taxonomy-standardization` (ACTIVE, main specs)
**Location**: `/Users/chengsishi/finddata/openspec/specs/taxonomy-standardization/spec.md`

> **行业维度不在这两张表里——它仍由规则的 `applies_to` 表达。**
> （行业维度不在本表：行业仍由规则的 `applies_to` 表达，这是该 change 设计 `D2` 的决定，落库的 `document_taxonomy` 也没有 industry 列。）

**Meaning**: Industry classification is NOT in the taxonomy tables (`report_taxonomy`, `document_taxonomy`). It remains expressed via the rules' `applies_to.industry` field (string-based matching).

---

### Spec B: `entity-based-rule-filter` (ARCHIVED delta, from change `2026-08-04-dedup-llm-rules-entity-industry`)
**Location**: `/Users/chengsishi/finddata/openspec/changes/archive/2026-08-04-dedup-llm-rules-entity-industry/specs/entity-based-rule-filter/spec.md`

**Requirements**:
1. Replace hardcoded `_BANK_SUBTYPE_BY_TICKER` with entity-based industry lookup (stock → `belongs_to` → industry entity)
2. Filter `llm_rules` by `industry_entity_id` **instead of** string-based `applies_to.industry` matching
3. `profile_company()` returns same shape `{industry, sub_type}` but resolves industry via entities DB
4. `list_rules()` supports `industry_entity_id` filtering

---

## Current State (Verified)

| Aspect | Current Reality |
|--------|-----------------|
| `indicators_client.py:81` | `_BANK_SUBTYPE_BY_TICKER` hardcoded dict (16 bank tickers) |
| `profile_company()` | Returns `industry: "bank"` / `sub_type` OR `industry: "unknown"` |
| Rules' `applies_to.industry` values | `*` (438 rules), `bank` (26), `insurance` (11), `securities` (1) — **4 distinct values** |
| Shenwan L1 industries (31) | `银行`, `非银金融`, `房地产`, `计算机`, … — **insurance/证券 NOT present** |
| `llm_rules` table | **No `industry_entity_id` column** (archived task 2.4 was optional, not done) |
| `entity-based-rule-filter` tasks | 3.6 "实现基于 entities 表的行业查询" marked ✅; 5.2 tests marked ✅ — but no column exists |

---

## The Conflict

| Dimension | Spec A (`taxonomy-standardization`) | Spec B (`entity-based-rule-filter`) |
|-----------|-------------------------------------|-------------------------------------|
| Where industry lives | Rules' `applies_to.industry` (string) | `llm_rules.industry_entity_id` (FK) |
| Vocabulary | `bank`, `insurance`, `securities`, `*` | 31 Shenwan L1 codes (e.g., `801780`=银行) |
| Insurance/证券 handling | Explicit categories in `applies_to` | **No Shenwan L1 equivalent** (both under `非银金融`) |
| Migration path | Keep string matching | Add FK column, migrate rules |

**Core incompatibility**: Spec B wants to **replace** string-based `applies_to.industry` with FK-based `industry_entity_id` filtering. Spec A says industry **remains in** `applies_to`. The vocabularies don't map 1:1 — insurance (11 rules) and securities (1 rule) have no Shenwan L1 counterpart.

---

## Options

### Option 1: Implement Spec B fully (entity-based FK)
- Add `industry_entity_id` column to `llm_rules` (migration)
- Migrate 26 bank rules → `industry_entity_id = <银行实体ID>`
- Migrate 11 insurance + 1 securities rules → **problem: no Shenwan L1 for these**
- Change `applies_to.industry` matching to `industry_entity_id` FK matching
- **Breaks Spec A** (industry no longer in `applies_to`)

### Option 2: Hybrid — Entity lookup + `applies_to` string matching preserved
- `profile_company()` queries entities DB → returns Shenwan L1 name (e.g., `银行`)
- Map Shenwan name → current `applies_to` vocabulary (`银行` → `bank`, `非银金融` → `insurance`/`securities`/?, others → `unknown`)
- Keep `applies_to.industry` string matching as-is
- **Satisfies Spec A**, partially implements Spec B (entity lookup only)
- **Mapping problem**: `非银金融` covers both insurance AND securities — ambiguous

### Option 3: Extend `applies_to` to support dual vocabulary
- Keep `applies_to.industry` (string) for backward compat
- Add `applies_to.industry_entity_id` (optional FK) for new rules
- Matching logic: if FK present, use FK; else fall back to string
- `profile_company()` returns both `{industry: "bank", industry_entity_id: 109, sub_type: "国有大行"}`
- **Satisfies both specs** but adds complexity

### Option 4: Do nothing — keep hardcoded dict
- Defer until product clarifies industry vocabulary strategy
- **Zero code change**, zero risk

---

## What Needs Product Arbitration

1. **Vocabulary decision**: Should rules use Shenwan L1 (31 categories) or the current 3-category `{bank, insurance, securities}` vocabulary?
2. **Schema decision**: Add `industry_entity_id` FK to `llm_rules` (migration) or keep string-only `applies_to.industry`?
3. **Insurance/证券 mapping**: If Shenwan L1 is adopted, how to handle 12 rules that have no L1 equivalent?

---

## Impact Summary

| Option | Code Changes | DB Migration | Rule Migration | Spec A Compliance | Spec B Compliance | Risk |
|--------|--------------|--------------|----------------|-------------------|-------------------|------|
| 1 (Full Spec B) | High (filter logic, list_rules, profile_company) | Yes (add FK column) | Yes (482 rules) | ❌ Breaks | ✅ Full | High |
| 2 (Hybrid) | Medium (profile_company only) | No | No | ✅ Keeps | ⚠️ Partial (lookup only) | Medium (mapping ambiguity) |
| 3 (Dual vocab) | High (matching logic, profile_company, list_rules) | No (optional FK) | No (optional) | ✅ Keeps | ✅ Full (opt-in) | Medium |
| 4 (No-op) | None | None | None | ✅ Keeps | ❌ None | Zero |

---

## Recommendation

**Request product decision on vocabulary + schema strategy before any code change.**

The active spec `taxonomy-standardization` explicitly states industry remains in `applies_to` (string). The archived `entity-based-rule-filter` spec (which was partially implemented — sync script works, but FK column and rule migration were not done) wants to replace it with FK-based filtering. These are mutually exclusive unless Option 3 (dual vocabulary) is adopted.

**Blocked**: Cannot implement `profile_company()` entity lookup without knowing:
- What vocabulary the returned `industry` field should use
- Whether `applies_to.industry` matching stays or goes
- How insurance/证券 rules map to Shenwan L1

---

## Files That Would Change (If Proceeding)

- `indicators_client.py`: `profile_company()`, `applies_to()`, `list_rules()`, `applicable_rules()`
- `rules_db.py`: rule loading/querying (if FK added)
- Migration script for `llm_rules.industry_entity_id` (if Option 1 or 3)
- Rule data: `indicator_rules.json` or DB `llm_rules` (482 rules)

---

**Status**: **BLOCKED** — awaiting product decision on vocabulary + schema strategy.