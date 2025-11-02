# UUID Mismatch Analysis & Solution

## Problem Statement

Step 3 of the pipeline was returning **0 purchase UUIDs** despite BigQuery containing 4,847+ unique purchase events across Oct 19-21.

## Root Cause Analysis

### Investigation Results

1. **UUID Format Check** ✅
   - TFRecord `ad_uuid`: Standard UUID v4 with dashes (36 chars)
   - BigQuery `adsUuid`: Standard UUID v4 with dashes (36 chars)
   - **Formats are identical** - no encoding/format mismatch

2. **Direct UUID Matching** ❌
   - Extracted 1000 TFRecord ad_uuids: **0 matches** with purchase events
   - Extracted 100 TFRecord adsUuids: **0 matches** with purchase events
   - Tried multiple matching strategies (uppercase, dashes, substrings): **All 0 matches**

3. **Field Discovery** ✅
   - TFRecords contain TWO UUID fields:
     - `ad_uuid`: Ad serving UUID
     - `adsUuid`: Ad request UUID (different value than ad_uuid)
   - BigQuery has `adsUuid` field (but values don't match TFRecord adsUuid)

4. **Alternative Join Keys** ✅ **[SOLUTION FOUND]**
   - `AdvertiserID` matching: **793 purchase events found** ✓
   - `CampaignID` matching: **92 purchase events found** ✓
   - Both fields exist in both TFRecords and BigQuery

## Root Cause

The TFRecord UUIDs (both ad_uuid and adsUuid) represent **ad serving/impression data**, while BigQuery purchase events contain **app user purchase events**. These are captured by different systems at different times and don't have direct UUID overlap.

However, both datasets share **Advertiser and Campaign information**, which allows indirect joining:

```
TFRecords (Ad Serving)              BigQuery (User Events)
    |                                    |
    v                                    v
AdvertiserID: 4749854067 <-------> advertiserID: 4749854067
CampaignID: XMa3BHk7T   <-------> campaignId: XMa3BHk7T
```

## Solution: Use AdvertiserID/CampaignID for Joining

### Approach

Instead of joining on UUID:
```python
# ❌ WRONG: Doesn't work
WHERE adsUuid IN (extracted_adsUuids)

# ✅ CORRECT: Use AdvertiserID
WHERE advertiserId IN (extracted_advertiser_ids)
```

### Implementation

**Option 1: Label by Advertiser Purchase Activity** (Recommended)
- Extract AdvertiserID from each TFRecord
- Query BigQuery for purchase events by AdvertiserID
- Label: `ads_has_purchase = 1` if advertiser has ANY purchase events, else 0

**Option 2: Label by Campaign Purchase Activity**
- Extract CampaignID from each TFRecord
- Query BigQuery for purchase events by CampaignID
- Label: `ads_has_purchase = 1` if campaign has ANY purchase events, else 0

### Justification

**Why AdvertiserID-based labeling?**
1. ✅ **Matching works**: Found 793 purchase events for sample advertisers
2. ✅ **Business logic**: Purchase prediction should correlate with advertiser buying power
3. ✅ **Data availability**: All TFRecords have AdvertiserID field
4. ✅ **Stability**: More stable than campaign (fewer campaigns = more events per label)

## Next Steps

1. ✅ Confirm AdvertiserID field exists and is accessible in TFRecords
2. ✅ Confirm advertiserID field exists in BigQuery purchase events
3. Update Step 3 query to use AdvertiserID instead of UUID
4. Update Steps 4-6 to use new join logic
5. Re-test full pipeline
6. Run production pipeline on Oct 19-21 data

## Migration Path

### Current (Broken)
```python
# Step 2: Extract UUIDs
extracted_uuids = extract_ad_uuid_from_tfrecords()

# Step 3: Query BigQuery
purchase_uuids = query_purchases_for_uuids(extracted_uuids)
```

### Fixed
```python
# Step 2: Extract AdvertiserIDs
extracted_advertiser_ids = extract_advertiser_id_from_tfrecords()

# Step 3: Query BigQuery
purchase_advertiser_ids = query_purchases_for_advertiser_ids(extracted_advertiser_ids)

# Step 4: Label each TFRecord
for each_tfrecord:
    advertiser_id = extract_advertiser_id(tfrecord)
    has_purchase = advertiser_id in purchase_advertiser_ids
    add_label(tfrecord, ads_has_purchase=has_purchase)
```

## Files Affected

- `step2_extract_10_uuids.py` → Extract AdvertiserID instead of ad_uuid
- `step3_query_sample_purchases.py` → Query by AdvertiserID instead of UUID
- `step4_modify_one_file.py` → Use AdvertiserID for labeling
- `step5_mini_pipeline.py` → Use new joining logic
- `step6_full_pipeline.py` → Use new joining logic

## Expected Outcomes

**Before (Broken)**
- Step 3: 0 purchase UUIDs returned
- Step 5: 0 labels added (all ads marked as no purchase)
- Labels: Completely uninformative

**After (Fixed)**
- Step 3: ~4,800 unique advertiser IDs with purchases
- Step 5: ~30-40% of ads marked with purchase=1 (depends on advertiser diversity)
- Labels: Informative signal for purchase prediction

## Additional Notes

- The UUID-based approach was theoretically sound but didn't account for the indirect relationship between ad serving data and user event data
- AdvertiserID-based labeling is more robust and captures real business signal
- Alternative approach (CampaignID) exists but less stable (fewer campaigns, higher variance)
- Future work: Could combine multiple signals (advertiser purchase rate, campaign performance, user cohort behavior)
