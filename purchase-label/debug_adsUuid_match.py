#!/usr/bin/env python3
"""
Debug: Test if TFRecord adsUuid field matches BigQuery adsUuid field
This is different from the ad_uuid field we were testing before!
"""

import tensorflow as tf
from google.cloud import bigquery


def extract_adsUuid_from_tfrecords(num_examples: int = 100):
    """Extract adsUuid field from TFRecords (not ad_uuid!)."""
    print(f"[Extracting {num_examples} adsUuid values from TFRecords...]")

    file_pattern = "gs://ads-ranker-training-data/prod/tfrecord/date=2025-10-19/hour=0/*.gz"
    files = tf.io.gfile.glob(file_pattern)[:1]

    ads_uuids = []
    for file_path in files:
        dataset = tf.data.TFRecordDataset(file_path, compression_type='GZIP')
        for serialized in dataset.take(num_examples):
            example = tf.train.Example()
            example.ParseFromString(serialized.numpy())

            # Try to extract adsUuid field (not ad_uuid)
            if 'adsUuid' in example.features.feature:
                ads_uuid_bytes = example.features.feature['adsUuid'].bytes_list.value
                if ads_uuid_bytes:
                    uuid = ads_uuid_bytes[0].decode('utf-8')
                    ads_uuids.append(uuid)
            else:
                print("⚠️  adsUuid field not found in TFRecord")
                # List available fields containing 'uuid' or 'Uuid'
                uuid_fields = [k for k in example.features.feature.keys()
                              if 'uuid' in k.lower()]
                print(f"   Available fields with 'uuid': {uuid_fields}")
                break

    return ads_uuids


def query_purchases_for_adsUuid(uuid_list: list, start_date: str, end_date: str) -> set:
    """Query BigQuery for purchase events matching adsUuid values."""
    if not uuid_list:
        print("No adsUuid values to query")
        return set()

    client = bigquery.Client(project="maximal-furnace-783")

    # Prepare UUID IN clause (limit to avoid SQL length limits)
    uuid_sample = uuid_list[:100]
    uuids_quoted = [f"'{uuid}'" for uuid in uuid_sample]
    uuid_in_clause = ", ".join(uuids_quoted)

    query = f"""
    SELECT DISTINCT adsUuid
    FROM `maximal-furnace-783.sc_analytics.self_serve_sdk_event`
    WHERE DATE(time) >= '2025-10-01'
      AND LOWER(eventName) = 'purchase'
      AND LOWER(eventType) <> 'auto'
      AND adsUuid IN ({uuid_in_clause})
    """

    print(f"[Querying BigQuery for {len(uuid_sample)} adsUuid values...]")
    print(f"Date filter: >= 2025-10-01")

    try:
        result = client.query(query).result()
        purchase_set = {row.adsUuid for row in result if row.adsUuid}
        print(f"✓ Found {len(purchase_set)} matching adsUuid values with purchases")
        return purchase_set
    except Exception as e:
        print(f"✗ Query failed: {e}")
        return set()


def main():
    print("=" * 80)
    print("DEBUG: Testing adsUuid Field Matching")
    print("=" * 80)
    print("\nNote: Testing the 'adsUuid' field (different from 'ad_uuid')")
    print("      This field should already exist in TFRecords\n")

    # Extract adsUuid from TFRecords
    tf_ads_uuids = extract_adsUuid_from_tfrecords(100)

    if not tf_ads_uuids:
        print("\n❌ Could not extract adsUuid from TFRecords")
        return

    print(f"\n✓ Extracted {len(tf_ads_uuids)} adsUuid values from TFRecords")
    print(f"\nFirst 5 samples from TFRecords:")
    for i, uuid in enumerate(tf_ads_uuids[:5], 1):
        print(f"  {i}. {uuid}")

    # Query BigQuery
    purchase_set = query_purchases_for_adsUuid(tf_ads_uuids, "2025-10-19", "2025-10-21")

    # Check matches
    tf_set = set(tf_ads_uuids)
    matches = tf_set.intersection(purchase_set)

    print(f"\n" + "=" * 80)
    print("MATCHING RESULTS")
    print("=" * 80)
    print(f"TFRecord adsUuid values tested: {len(tf_set)}")
    print(f"Purchase events found in BigQuery: {len(purchase_set)}")
    print(f"Matches: {len(matches)} ({len(matches)/len(tf_set)*100:.1f}%)")

    if matches:
        print(f"\n✅ SUCCESS! Found matching UUIDs:")
        for uuid in list(matches)[:10]:
            print(f"  • {uuid}")
    else:
        print(f"\n❌ No matching UUIDs found")
        print(f"   This suggests adsUuid from TFRecords doesn't match")
        print(f"   the adsUuid values in purchase events")

    print("=" * 80)


if __name__ == '__main__':
    main()
