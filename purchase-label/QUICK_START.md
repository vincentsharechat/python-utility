# Quick Start Guide

## One-Liner Summary
Add purchase event labels to TFRecords by joining with BigQuery using UUID-filtered queries (99%+ faster than naive approach).

---

## 30-Second Setup

```bash
cd ~/lst-projects
source ~/.venvs/lst/bin/activate
export CUDA_VISIBLE_DEVICES=2
```

---

## Test (5 minutes)

Run all 5 small tests on 10 examples:

```bash
# Step 1: Verify we can decode TFRecords
python3 ads/purchase/utility/step1_decode_one_example.py

# Step 2: Extract 10 UUIDs
python3 ads/purchase/utility/step2_extract_10_uuids.py

# Step 3: Query BigQuery for purchases (UUID-filtered)
python3 ads/purchase/utility/step3_query_sample_purchases.py

# Step 4: Modify TFRecord with labels
python3 ads/purchase/utility/step4_modify_one_file.py

# Step 5: End-to-end pipeline test
python3 ads/purchase/utility/step5_mini_pipeline.py
```

Expected: All pass ✅

---

## Production (3 hours)

Add labels to all Oct 19-21 data:

```bash
# Dry-run first (shows what will happen)
python3 ads/purchase/utility/step6_full_pipeline.py \
    --start_date 2025-10-19 \
    --end_date 2025-10-21 \
    --dry_run

# Run for real
python3 ads/purchase/utility/step6_full_pipeline.py \
    --start_date 2025-10-19 \
    --end_date 2025-10-21 \
    --output_base gs://ads-ranker-training-data/prod/tfrecord_with_purchase
```

Output: Modified TFRecords with `ads_has_purchase` field

---

## What Each Step Does

| Step | Input | Output | Time |
|------|-------|--------|------|
| 1 | 1 TFRecord | Field inspection | 10 sec |
| 2 | TFRecords | 10 adsUUIDs | 10 sec |
| 3 | 10 UUIDs | Purchase UUIDs (BQ) | 5 sec |
| 4 | 1 TFRecord + labels | Modified TFRecord | 5 sec |
| 5 | Everything | Validated pipeline | 30 sec |
| 6 | All 72 hours | Modified TFRecords | 3 hours |

---

## Key Optimization

**UUID-Filtered BigQuery Queries**
- Instead of: Query all purchases → filter in Python
- We do: Query only purchases for our UUIDs → results ready

**Result:** 6-12x faster, 99%+ less data scanned

See `OPTIMIZATION_NOTES.md` for details.

---

## Files & Descriptions

| File | Purpose |
|------|---------|
| `step1_decode_one_example.py` | Inspect TFRecord structure |
| `step2_extract_10_uuids.py` | Extract adsUUIDs |
| `step3_query_sample_purchases.py` | Query BigQuery (optimized) |
| `step4_modify_one_file.py` | Modify TFRecords |
| `step5_mini_pipeline.py` | End-to-end test |
| `step6_full_pipeline.py` | Production run |
| `README.md` | Detailed documentation |
| `OPTIMIZATION_NOTES.md` | UUID-filtering deep dive |
| `IMPLEMENTATION_SUMMARY.md` | Complete summary |
| `QUICK_START.md` | This file |

---

## Verify Success

After each step, look for:
- ✅ `STEP X PASSED ✓`
- ✅ File saved to `/tmp/` or GCS
- ✅ Example counts make sense

---

## Common Issues

| Error | Fix |
|-------|-----|
| ModuleNotFoundError: google.cloud | `pip install google-cloud-bigquery` |
| No files found at pattern | Check GCS path and date format |
| BigQuery query failed | Verify GCP credentials: `gcloud auth list` |
| 0 purchase labels | Normal for small samples; try full dataset |

---

## After Labels Are Added

### Update Feature Config
```yaml
targets:
  - name: ads_has_purchase
    method: Int
```

### Update Launch Config
```yaml
training_data:
  data_root: "gs://ads-ranker-training-data/prod/tfrecord_with_purchase"
```

### Train Model
```bash
python3 ads/purchase/run.py --launch_config ... --feature_config ...
```

---

## Full Documentation

- `README.md` - Comprehensive guide
- `OPTIMIZATION_NOTES.md` - Technical details
- `IMPLEMENTATION_SUMMARY.md` - Complete overview

---

## Support

Questions? Check:
1. Logs in terminal output
2. `README.md` troubleshooting section
3. Script error messages (very descriptive)

---

## TL;DR

```bash
# Setup
cd ~/lst-projects
source ~/.venvs/lst/bin/activate
export CUDA_VISIBLE_DEVICES=2

# Test (all pass = ready for production)
for i in 1 2 3 4 5; do
  python3 ads/purchase/utility/step${i}_*.py || exit 1
done

# Production
python3 ads/purchase/utility/step6_full_pipeline.py \
    --start_date 2025-10-19 \
    --end_date 2025-10-21 \
    --output_base gs://ads-ranker-training-data/prod/tfrecord_with_purchase
```

Done! 🎉
