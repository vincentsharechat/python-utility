#!/usr/bin/env python3
"""
Debug Script: Find adsUUIDs with Purchase Events
Goal: Extract sample UUIDs and check which ones actually have purchases in BigQuery
"""

import tensorflow as tf
from google.cloud import bigquery
from collections import Counter


def extract_large_uuid_sample(num_examples: int = 1000):
    """Extract a larger sample of UUIDs from TFRecords."""
    print(f"\n[Extracting {num_examples} UUIDs from TFRecords...]")

    file_pattern = "gs://ads-ranker-training-data/prod/tfrecord/date=2025-10-19/hour=0/*.gz"
    files = tf.io.gfile.glob(file_pattern)[:5]  # Use first 5 files

    uuids = []
    for file_path in files:
        dataset = tf.data.TFRecordDataset(file_path, compression_type='GZIP')
        for serialized in dataset.take(num_examples // len(files)):
            example = tf.train.Example()
            example.ParseFromString(serialized.numpy())

            ad_uuid_bytes = example.features.feature['ad_uuid'].bytes_list.value
            if ad_uuid_bytes:
                uuid = ad_uuid_bytes[0].decode('utf-8')
                uuids.append(uuid)

    print(f"✓ Extracted {len(uuids)} UUIDs")
    return uuids[:num_examples]


def check_all_purchase_events(start_date: str, end_date: str):
    """Check how many purchase events exist in the date range (no UUID filter)."""
    print(f"\n[Checking total purchase events in date range...]")
    client = bigquery.Client(project="maximal-furnace-783")

    query = f"""
    SELECT
        COUNT(*) as total_count,
        COUNT(DISTINCT adsUuid) as unique_uuids
    FROM `maximal-furnace-783.sc_analytics.self_serve_sdk_event`
    WHERE DATE(time) >= '2025-10-01'
      AND LOWER(eventName) = 'purchase'
      AND LOWER(eventType) <> 'auto'
    """

    result = client.query(query).result()
    for row in result:
        print(f"  Total purchase events: {row.total_count:,}")
        print(f"  Unique adsUUIDs with purchases: {row.unique_uuids:,}")
        return row.unique_uuids


def check_uuids_in_purchases(uuid_list: list, start_date: str, end_date: str):
    """Check which UUIDs from our list have purchase events."""
    print(f"\n[Checking {len(uuid_list)} UUIDs against purchase events...]")

    client = bigquery.Client(project="maximal-furnace-783")

    # Build IN clause
    uuids_quoted = [f"'{uuid}'" for uuid in uuid_list]
    uuid_in_clause = ", ".join(uuids_quoted)

    query = f"""
    SELECT DISTINCT adsUuid
    FROM `maximal-furnace-783.sc_analytics.self_serve_sdk_event`
    WHERE DATE(time) >= '2025-10-01'
      AND LOWER(eventName) = 'purchase'
      AND LOWER(eventType) <> 'auto'
      AND adsUuid IN ({uuid_in_clause})
    """

    result = client.query(query).result()
    purchase_uuids = [row.adsUuid for row in result]

    print(f"✓ Found {len(purchase_uuids)} matches out of {len(uuid_list)}")
    print(f"  Match rate: {len(purchase_uuids)/len(uuid_list)*100:.1f}%")

    if purchase_uuids:
        print(f"\n  Sample UUIDs with purchases:")
        for uuid in purchase_uuids[:5]:
            print(f"    - {uuid}")

    return purchase_uuids


def check_event_types(start_date: str, end_date: str):
    """Check what event names exist in the data."""
    print(f"\n[Checking available event types...]")

    client = bigquery.Client(project="maximal-furnace-783")

    query = f"""
    SELECT
        LOWER(eventName) as event_name,
        COUNT(*) as count
    FROM `maximal-furnace-783.sc_analytics.self_serve_sdk_event`
    WHERE DATE(time) >= '2025-10-01'
    GROUP BY LOWER(eventName)
    ORDER BY count DESC
    LIMIT 20
    """

    result = client.query(query).result()

    print(f"  Top event types:")
    for row in result:
        print(f"    - {row.event_name:30s}: {row.count:10,}")


def check_date_range_data(start_date: str, end_date: str):
    """Check what dates have data."""
    print(f"\n[Checking data availability for date range...]")

    client = bigquery.Client(project="maximal-furnace-783")

    query = f"""
    SELECT
        DATE(time) as event_date,
        COUNT(*) as event_count
    FROM `maximal-furnace-783.sc_analytics.self_serve_sdk_event`
    WHERE DATE(time) >= '2025-10-01'
    GROUP BY DATE(time)
    ORDER BY event_date
    """

    result = client.query(query).result()

    print(f"  Data by date:")
    for row in result:
        print(f"    - {row.event_date}: {row.event_count:10,} events")


def main():
    print("=" * 80)
    print("DEBUG: Analyze Purchase UUIDs in BigQuery")
    print("=" * 80)

    start_date = "2025-10-19"
    end_date = "2025-10-21"

    # 1. Check overall data availability
    print(f"\n[1/4] Checking data availability...")
    check_date_range_data(start_date, end_date)

    # 2. Check event types available
    print(f"\n[2/4] Checking event types...")
    check_event_types(start_date, end_date)

    # 3. Check total purchase events
    print(f"\n[3/4] Checking total purchase events...")
    total_uuids = check_all_purchase_events(start_date, end_date)

    # 4. Extract UUIDs and check matches
    print(f"\n[4/4] Extracting sample UUIDs and checking matches...")
    extracted_uuids = extract_large_uuid_sample(1000)

    # Check single-day first
    print(f"\n  Checking single day (2025-10-19):")
    matches_day1 = check_uuids_in_purchases(extracted_uuids, "2025-10-19", "2025-10-19")

    # Check full range
    print(f"\n  Checking full range (2025-10-19 to 2025-10-21):")
    matches_full = check_uuids_in_purchases(extracted_uuids, "2025-10-19", "2025-10-21")

    # Check even wider range
    print(f"\n  Checking wider range (2025-10-15 to 2025-10-25):")
    matches_wide = check_uuids_in_purchases(extracted_uuids, "2025-10-15", "2025-10-25")

    # Summary
    print("\n" + "=" * 80)
    print("SUMMARY")
    print("=" * 80)
    print(f"\nTotal unique adsUUIDs with purchases in date range: {total_uuids:,}")
    print(f"\nMatches from our {len(extracted_uuids)} extracted UUIDs:")
    print(f"  - Single day (2025-10-19): {len(matches_day1)} matches ({len(matches_day1)/len(extracted_uuids)*100:.1f}%)")
    print(f"  - Full range (Oct 19-21): {len(matches_full)} matches ({len(matches_full)/len(extracted_uuids)*100:.1f}%)")
    print(f"  - Wider range (Oct 15-25): {len(matches_wide)} matches ({len(matches_wide)/len(extracted_uuids)*100:.1f}%)")

    if matches_full:
        print(f"\n✅ Sample adsUUIDs with purchases (use these for testing):")
        for i, uuid in enumerate(matches_full[:10], 1):
            print(f"   {i:2d}. {uuid}")
    else:
        print(f"\n⚠️  No matches found!")
        print(f"\nPossible issues:")
        print(f"  1. TFRecord UUIDs don't overlap with purchase events")
        print(f"  2. Date range has no purchase data")
        print(f"  3. Event name filter might be wrong")
        print(f"  4. Event type filter might be wrong")


if __name__ == '__main__':
    main()
