# Purchase Label Addition Utility

Add purchase event labels to existing TFRecords by joining with BigQuery purchase events.

## Overview

This utility incrementally processes TFRecords for purchase prediction model training:

1. **Decode** TFRecords to understand the proto structure
2. **Extract** unique adsUUIDs from examples
3. **Query** BigQuery for purchase events matching those UUIDs
4. **Modify** TFRecords to add purchase labels
5. **Validate** end-to-end pipeline works correctly

## Prerequisites

- Google Cloud SDK credentials configured
- Access to `gs://ads-ranker-training-data/prod/tfrecord` GCS bucket
- Access to `maximal-furnace-783.sc_analytics.self_serve_sdk_event` BigQuery table
- Python environment with TensorFlow and google-cloud-bigquery

## Setup

```bash
# Activate the LST virtual environment
source ~/.venvs/lst/bin/activate

# Navigate to project directory
cd ~/lst-projects

# All scripts use CUDA_VISIBLE_DEVICES for GPU selection (optional)
export CUDA_VISIBLE_DEVICES=2  # or any available GPU
```

## Scripts and Testing

### Step 1: Decode ONE Example

**Purpose:** Verify we can decode TFRecord protos and understand the structure

```bash
python3 ads/purchase/utility/step1_decode_one_example.py
```

**Output:**
- Decodes 1 example from TFRecords
- Lists field names and types
- Confirms `ad_uuid` field exists

**Expected output:**
```
✓ Successfully decoded example
  Total fields: 202

First 20 fields:
   1. AdvertiserClicks                         (float32 ) ...
   ...
✓ ad_uuid found: 942d8914-5b12-4579-9772-...
```

**✅ Checkpoint:** Verifies TFRecord format is readable

---

### Step 2: Extract 10 UUIDs

**Purpose:** Extract adsUUIDs from TFRecords and save to file

```bash
python3 ads/purchase/utility/step2_extract_10_uuids.py
```

**Output:** Creates `/tmp/test_uuids.txt` with 10 adsUUIDs

**Expected output:**
```
✓ Extracted 10 UUIDs

Extracted UUIDs:
   1. 942d8914-5b12-4579-9772-45db69578163
   2. c995f460-bc74-476a-bc9f-b57ab3248c41
   ... (8 more)

✓ Saved 10 UUIDs
```

**✅ Checkpoint:** Confirms UUID extraction works

---

### Step 3: Query BigQuery for Purchases

**Purpose:** Query BigQuery to find which UUIDs have purchase events

```bash
python3 ads/purchase/utility/step3_query_sample_purchases.py
```

**Output:** Creates `/tmp/purchase_uuids.txt` with purchase event UUIDs

**Query details:**
- Date: 2025-10-19
- Event type: 'purchase'
- Excludes automatic events
- Limited to 100 results for testing

**Expected output:**
```
✓ Query executed successfully
✓ Found 100 purchase UUIDs

Sample purchase UUIDs:
  1. c501b28f-4141-49d6-97a5-0b3ed638d4b0
  2. 6632067c-3c2e-4878-a4e1-712f3b82e159
  ... (3 more)
  ... and 95 more

✓ Saved 100 purchase UUIDs
```

**✅ Checkpoint:** Confirms BigQuery connectivity and query works

---

### Step 4: Modify ONE File

**Purpose:** Add purchase labels to TFRecord examples

```bash
python3 ads/purchase/utility/step4_modify_one_file.py
```

**Process:**
1. Loads 100 purchase UUIDs from `/tmp/purchase_uuids.txt`
2. Reads 10 examples from input TFRecord
3. For each example:
   - Extracts `ad_uuid`
   - Checks if UUID is in purchase set
   - Adds `ads_has_purchase` field (1 if purchase, 0 otherwise)
   - Re-encodes and writes to output
4. Verifies output file is readable

**Output:** Creates `/tmp/test_modified.tfrecord.gz`

**Expected output:**
```
✓ Loaded 100 purchase UUIDs
✓ Processed 10 examples
✓ Added 0 purchase labels
  Purchase rate: 0/10 (0.0%)
✓ Output verification passed
  Examples: 10
  All have ads_has_purchase field: YES
```

**Note:** Purchase count may be 0 if the random 10 examples don't overlap with purchase UUIDs (expected in small test)

**✅ Checkpoint:** Confirms TFRecord modification and re-encoding works

---

### Step 5: Mini E2E Pipeline

**Purpose:** Validate full pipeline end-to-end on 10 examples

```bash
bash -c 'cd ~/lst-projects && source ~/.venvs/lst/bin/activate && export CUDA_VISIBLE_DEVICES=2 && python3 ads/purchase/utility/step5_mini_pipeline.py'
```

**Process:**
1. Extracts 10 UUIDs from TFRecords
2. Queries BigQuery for purchase events (100 sample)
3. Checks overlap between extracted and purchase UUIDs
4. Modifies TFRecord with purchase labels
5. Verifies output

**Expected output:**
```
[1/4] Extracting UUIDs from TFRecords...
✓ Extracted 10 UUIDs

[2/4] Querying BigQuery for purchase events...
✓ Found 100 purchase UUIDs in BQ

[3/4] Checking overlap between UUIDs...
✓ 0/10 of our UUIDs have purchases

[4/4] Modifying TFRecord...
✓ Processed 10 examples
✓ Added 0 purchase labels
✓ Output verified: 10 examples

STEP 5 PASSED ✓

Summary:
  Input file: gs://ads-ranker-training-data/prod/tfrecord/date=2025-10-19/...
  Output file: /tmp/mini_pipeline_output.tfrecord.gz
  Examples processed: 10
  Purchase labels added: 0
  Purchase rate: 0.0%

Ready to scale up to full dataset!
```

**✅ Checkpoint:** Full pipeline works correctly

---

## Running All Tests

```bash
# Run all 5 steps sequentially
for i in 1 2 3 4 5; do
  echo "Running Step $i..."
  bash -c 'source ~/.venvs/lst/bin/activate && export CUDA_VISIBLE_DEVICES=2' && \
  python3 ads/purchase/utility/step${i}_*.py || exit 1
done
echo "All tests passed! ✓"
```

---

## Scaling Up: Next Steps

Once all 5 steps pass, scale up the pipeline:

### Option 1: Scale to 100 examples
Update scripts to process 100 examples instead of 10:
```python
dataset.take(100)  # instead of take(10)
```

### Option 2: Scale to 1 full hour
Create `step6_process_one_hour.py`:
- Process all files in `date=2025-10-19/hour=0/`
- Query full BQ dataset for date 2025-10-19
- Add progress bars and logging

### Option 3: Scale to full 3 days (Oct 19-21)
Create `step7_full_pipeline.py`:
- Loop through Oct 19-21 date range
- Query BQ for full 3-day window
- Process all 72 hourly partitions
- Upload results to GCS: `gs://ads-ranker-training-data/prod/tfrecord_with_purchase/`

---

## File Locations

| Component | Location |
|-----------|----------|
| Input TFRecords | `gs://ads-ranker-training-data/prod/tfrecord/date=*/hour=*/*.gz` |
| BigQuery Table | `maximal-furnace-783.sc_analytics.self_serve_sdk_event` |
| Temp test files | `/tmp/test_*.txt`, `/tmp/test_*.tfrecord.gz` |
| Output (future) | `gs://ads-ranker-training-data/prod/tfrecord_with_purchase/` |

---

## Troubleshooting

### Issue: "No files found at pattern"
- Verify GCS bucket path is correct
- Check GCS credentials: `gcloud auth list`
- Verify date format: should be `date=2025-10-19`

### Issue: "BigQuery query failed"
- Check credentials: `gcloud auth list`
- Verify table exists: `bq ls maximal-furnace-783.sc_analytics`
- Verify date range has data: check `self_serve_sdk_event` table

### Issue: "ModuleNotFoundError: No module named 'google.cloud'"
- Install: `pip install google-cloud-bigquery`
- Or use LST venv: `source ~/.venvs/lst/bin/activate`

### Issue: "ad_uuid field NOT FOUND"
- Some TFRecords may not have the field
- Check with: `python3 step1_decode_one_example.py | grep ad_uuid`

---

## Performance Characteristics

| Step | Dataset | Time |
|------|---------|------|
| Step 1 | 1 example | ~10 sec |
| Step 2 | 10 examples | ~10 sec |
| Step 3 | 100 purchase UUIDs | ~5 sec |
| Step 4 | 10 examples to modify | ~5 sec |
| Step 5 | Full pipeline (10 ex) | ~30 sec |
| **Mini Total** | **10 examples** | **~60 sec** |

Expected for full 3-day dataset:
- Extract UUIDs from ~10M examples: ~30 mins
- Query BigQuery: ~5 mins
- Modify and re-encode: ~2 hours
- **Full pipeline total: ~3 hours**

---

## Output Format

Modified TFRecords have new field:

```protobuf
tf.train.Example {
  features {
    feature {
      "ad_uuid": bytes_list { value: "942d8914-..." }
      "ad_is_clicked": int64_list { value: [0] }
      "ads_has_purchase": int64_list { value: [1] }  # NEW FIELD
      ... (other fields)
    }
  }
}
```

New field name: `ads_has_purchase`
- Type: int64
- Values: 0 (no purchase) or 1 (purchase)
- Added to every example

---

## Feature Config Update

After running full pipeline, update feature config to use new label:

```yaml
# ads/purchase/configs/feature_configs/purchase_feature_config.yaml

targets:
  - name: ads_has_purchase  # NEW
    method: Int
  - name: ad_is_clicked
    method: Int
  - name: ads_is_installed
    method: Int

# ... rest of config
```

Then update launch configs:
```yaml
training_data:
  data_root: "gs://ads-ranker-training-data/prod/tfrecord_with_purchase"
```

---

## Contact & Documentation

- **Author:** Vincent Tatan
- **Date:** October 2025
- **Related:** [DEEP_FUNNEL_PURCHASE_IMPLEMENTATION_PLAN.md](../DEEP_FUNNEL_PURCHASE_IMPLEMENTATION_PLAN.md)
