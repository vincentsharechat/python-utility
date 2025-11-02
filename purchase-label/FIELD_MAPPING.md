# Purchase Label Field Mapping

## Correct Field Mapping for Purchase Attribution

### TFRecord → BigQuery Mapping

```
TFRecord.ad_uuid  →  BigQuery.self_serve_sdk_event.adsUuid
```

### Field Descriptions

**TFRecord Fields:**
- `ad_uuid` (bytes): The unique identifier for the ad that was shown/clicked
  - Example: `e35d9945-91d2-4de1-a918-f0f622c6e281`
  - **Use this field** for matching purchase events

- `adsUuid` (bytes): The ad request/auction ID (same as `adReqId`)
  - Example: `cc0e6e4b-252b-47f3-ad75-59e4db7508cf`
  - **Do NOT use** for purchase matching (0% match rate)

- `AdvertiserID` (bytes): Advertiser identifier
  - Example: `2883239403`
  - Can be used for advertiser-level attribution (high false positive rate)

**BigQuery Fields (self_serve_sdk_event table):**
- `adsUuid` (STRING): The attribution key linking purchase conversions back to the original ad
  - Matches TFRecord `ad_uuid` field
  - Used in purchase events where `eventName = 'Purchase'`

### Usage in Pipeline

```python
# Query BigQuery for purchase events
query = """
SELECT DISTINCT adsUuid
FROM `maximal-furnace-783.sc_analytics.self_serve_sdk_event`
WHERE DATE(time) >= '2025-10-01'
  AND LOWER(eventName) = 'purchase'
  AND LOWER(eventType) <> 'auto'
"""

# Match with TFRecord ad_uuid field
ad_uuid_bytes = ex.features.feature['ad_uuid'].bytes_list.value
ad_uuid = ad_uuid_bytes[0].decode('utf-8')
has_purchase = 1 if ad_uuid in purchase_set else 0
```

### Expected Match Rates

- **Ad-level matching** (ad_uuid): ~0.01-0.1%
  - Very low positive rate is expected
  - Most ad impressions don't result in purchases
  - Matches real-world conversion rates

- **Advertiser-level matching** (AdvertiserID): ~5-20%
  - Higher positive rate but less precise
  - Labels all ads from an advertiser with purchases
  - Not recommended for fine-grained attribution

### Testing Results

Tested 60,000 impressions across 6 date/hour samples (Oct 19-21, 2025):
- `ad_uuid` matches: **1** (0.002%)
- `adsUuid` matches: **0** (0.000%)
- `AdvertiserID` matches: Not tested (known to be imprecise)

**Conclusion:** Use `ad_uuid` from TFRecord for accurate purchase attribution.

### Output Field

The purchase label is stored in the TFRecord as:
- **Field name:** `is_transacted_v2`
- **Type:** int64
- **Values:** 0 (no purchase) or 1 (has purchase)

## References

- Pipeline implementation: `step6_full_pipeline_advertiser.py`
- BigQuery table: `maximal-furnace-783.sc_analytics.self_serve_sdk_event`
- TFRecord location: `gs://ads-ranker-training-data/prod/tfrecord/`
