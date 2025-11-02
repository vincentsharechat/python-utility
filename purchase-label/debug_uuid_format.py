#!/usr/bin/env python3
"""
Debug: Compare UUID Formats
Goal: Understand why TFRecord UUIDs don't match BigQuery purchase UUIDs
"""

import tensorflow as tf
from google.cloud import bigquery


def extract_sample_uuids_from_tfrecord(num_examples: int = 20):
    """Extract sample UUIDs from TFRecords."""
    print(f"\n[Extracting {num_examples} UUIDs from TFRecords...]")

    file_pattern = "gs://ads-ranker-training-data/prod/tfrecord/date=2025-10-19/hour=0/*.gz"
    files = tf.io.gfile.glob(file_pattern)[:1]

    uuids = []
    for file_path in files:
        dataset = tf.data.TFRecordDataset(file_path, compression_type='GZIP')
        for serialized in dataset.take(num_examples):
            example = tf.train.Example()
            example.ParseFromString(serialized.numpy())

            ad_uuid_bytes = example.features.feature['ad_uuid'].bytes_list.value
            if ad_uuid_bytes:
                uuid = ad_uuid_bytes[0].decode('utf-8')
                uuids.append(uuid)

    return uuids


def get_sample_purchase_uuids_from_bq(num_examples: int = 20):
    """Get sample adsUUIDs that have purchase events from BigQuery."""
    print(f"\n[Getting {num_examples} purchase UUIDs from BigQuery...]")

    client = bigquery.Client(project="maximal-furnace-783")

    query = f"""
    SELECT DISTINCT adsUuid
    FROM `maximal-furnace-783.sc_analytics.self_serve_sdk_event`
    WHERE DATE(time) BETWEEN '2025-10-19' AND '2025-10-21'
      AND LOWER(eventName) = 'purchase'
    LIMIT {num_examples}
    """

    result = client.query(query).result()
    uuids = [row.adsUuid for row in result]
    return uuids


def analyze_uuid_format(uuids: list, label: str):
    """Analyze UUID format characteristics."""
    if not uuids:
        print(f"\n{label}: No UUIDs to analyze")
        return

    print(f"\n{label}:")
    print(f"  Count: {len(uuids)}")

    # Check format
    first = uuids[0]
    print(f"  Format: {first}")
    print(f"  Length: {len(first)}")

    # Check if contains special chars
    if '-' in first:
        print(f"  Format: UUID (with dashes)")
    elif len(first) == 36 and first.count('-') == 4:
        print(f"  Format: Standard UUID v4")
    else:
        print(f"  Format: Other/Unknown")

    # Show diversity
    unique_lengths = set(len(uuid) for uuid in uuids)
    print(f"  Unique length(s): {unique_lengths}")

    # First 5 samples
    print(f"\n  First 5 samples:")
    for i, uuid in enumerate(uuids[:5], 1):
        print(f"    {i}. {uuid}")


def cross_check_formats(tf_uuids: list, bq_uuids: list):
    """Try different matching strategies."""
    print(f"\n[Attempting to match TFRecord UUIDs with BigQuery UUIDs...]")

    tf_set = set(tf_uuids)
    bq_set = set(bq_uuids)

    print(f"\n  Direct match: {len(tf_set.intersection(bq_set))} matches")

    # Try uppercase/lowercase
    tf_upper = set(u.upper() for u in tf_uuids)
    bq_upper = set(u.upper() for u in bq_uuids)
    print(f"  Uppercase match: {len(tf_upper.intersection(bq_upper))} matches")

    # Try removing dashes
    tf_no_dash = set(u.replace('-', '') for u in tf_uuids)
    bq_no_dash = set(u.replace('-', '') for u in bq_uuids)
    print(f"  Without dashes match: {len(tf_no_dash.intersection(bq_no_dash))} matches")

    # Try with dashes
    tf_with_dash = set()
    for u in tf_uuids:
        if '-' not in u and len(u) == 32:
            # Try to add dashes in UUID format
            formatted = f"{u[:8]}-{u[8:12]}-{u[12:16]}-{u[16:20]}-{u[20:]}"
            tf_with_dash.add(formatted)
        else:
            tf_with_dash.add(u)

    print(f"  With dashes reformatted: {len(tf_with_dash.intersection(bq_set))} matches")

    # Check if any BQ UUID is substring of TF UUID
    substring_matches = 0
    for tf_uuid in tf_uuids:
        for bq_uuid in bq_uuids:
            if bq_uuid in tf_uuid or tf_uuid in bq_uuid:
                substring_matches += 1

    print(f"  Substring matches: {substring_matches}")


def check_ad_uuid_field(num_examples: int = 5):
    """Check what other fields might contain the matching UUID."""
    print(f"\n[Checking other fields in TFRecord for potential matches...]")

    file_pattern = "gs://ads-ranker-training-data/prod/tfrecord/date=2025-10-19/hour=0/*.gz"
    files = tf.io.gfile.glob(file_pattern)[:1]

    for file_path in files:
        dataset = tf.data.TFRecordDataset(file_path, compression_type='GZIP')
        for idx, serialized in enumerate(dataset.take(num_examples)):
            example = tf.train.Example()
            example.ParseFromString(serialized.numpy())

            print(f"\n  Example {idx + 1} fields (truncated):")
            for key in sorted(example.features.feature.keys())[:15]:
                feature = example.features.feature[key]
                if feature.HasField('bytes_list'):
                    value = feature.bytes_list.value[0][:40] if feature.bytes_list.value else b''
                    print(f"    {key:30s}: {value}")
                elif feature.HasField('int64_list'):
                    value = feature.int64_list.value[0] if feature.int64_list.value else 0
                    print(f"    {key:30s}: {value}")
                elif feature.HasField('float_list'):
                    value = feature.float_list.value[0] if feature.float_list.value else 0.0
                    print(f"    {key:30s}: {value}")


def main():
    print("=" * 80)
    print("DEBUG: UUID Format Analysis")
    print("=" * 80)

    # Get sample UUIDs
    tf_uuids = extract_sample_uuids_from_tfrecord(20)
    bq_uuids = get_sample_purchase_uuids_from_bq(20)

    # Analyze formats
    analyze_uuid_format(tf_uuids, "TFRecord ad_uuid")
    analyze_uuid_format(bq_uuids, "BigQuery adsUuid (purchases)")

    # Cross-check
    cross_check_formats(tf_uuids, bq_uuids)

    # Check other fields
    check_ad_uuid_field()

    print("\n" + "=" * 80)
    print("ANALYSIS COMPLETE")
    print("=" * 80)


if __name__ == '__main__':
    main()
