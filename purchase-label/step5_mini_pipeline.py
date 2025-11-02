#!/usr/bin/env python3
"""
STEP 5: Mini E2E Pipeline
Goal: Combine all steps for 10 examples end-to-end
"""

import tensorflow as tf
from google.cloud import bigquery
from step3_query_sample_purchases import query_purchases_for_uuids


def extract_uuids_from_tfrecord(file_path: str, num_examples: int = 10):
    """Extract adsUUIDs from TFRecord."""
    uuids = []
    dataset = tf.data.TFRecordDataset(file_path, compression_type='GZIP')

    for serialized in dataset.take(num_examples):
        ex = tf.train.Example()
        ex.ParseFromString(serialized.numpy())

        ad_uuid_bytes = ex.features.feature['ad_uuid'].bytes_list.value
        if ad_uuid_bytes:
            uuid = ad_uuid_bytes[0].decode('utf-8')
            uuids.append(uuid)

    return uuids


def query_purchases_from_bq(extracted_uuids: set, date: str):
    """Query BigQuery for purchase events filtered by extracted UUIDs."""
    # Use the UUID-filtered query from step3
    purchase_set = query_purchases_for_uuids(extracted_uuids, date, date)
    return purchase_set


def modify_tfrecord(input_file: str, output_file: str, purchase_set: set):
    """Modify TFRecord to add purchase labels."""
    options = tf.io.TFRecordOptions(compression_type='GZIP')
    dataset = tf.data.TFRecordDataset(input_file, compression_type='GZIP')

    purchase_count = 0
    example_count = 0

    with tf.io.TFRecordWriter(output_file, options=options) as writer:
        for serialized in dataset.take(10):
            ex = tf.train.Example()
            ex.ParseFromString(serialized.numpy())

            ad_uuid_bytes = ex.features.feature['ad_uuid'].bytes_list.value
            if not ad_uuid_bytes:
                continue

            ad_uuid = ad_uuid_bytes[0].decode('utf-8')
            has_purchase = 1 if ad_uuid in purchase_set else 0
            ex.features.feature['is_transacted_v2'].int64_list.value.append(has_purchase)

            if has_purchase:
                purchase_count += 1

            writer.write(ex.SerializeToString())
            example_count += 1

    return example_count, purchase_count


def main():
    print("=" * 70)
    print("STEP 5: Mini E2E Pipeline (10 examples)")
    print("=" * 70)

    # [1] Extract UUIDs
    print("\n[1/4] Extracting UUIDs from TFRecords...")
    file_pattern = "gs://ads-ranker-training-data/prod/tfrecord/date=2025-10-19/hour=0/*.gz"
    files = tf.io.gfile.glob(file_pattern)

    if not files:
        print("✗ ERROR: No input files found")
        return False

    input_file = files[0]
    uuids = extract_uuids_from_tfrecord(input_file, num_examples=10)
    print(f"✓ Extracted {len(uuids)} UUIDs")

    # [2] Query BigQuery (using UUID filter from extracted UUIDs)
    print("\n[2/4] Querying BigQuery for purchase events (UUID-filtered)...")
    try:
        purchase_set = query_purchases_from_bq(set(uuids), '2025-10-19')
        print(f"✓ Found {len(purchase_set)} purchase UUIDs from extracted set")
    except Exception as e:
        print(f"✗ ERROR: BigQuery query failed: {e}")
        return False

    # [3] Check overlap
    print("\n[3/4] Checking overlap between UUIDs...")
    overlap = set(uuids).intersection(purchase_set)
    print(f"✓ {len(overlap)}/{len(uuids)} of our UUIDs have purchases")
    if len(overlap) > 0:
        print(f"  Sample: {list(overlap)[:3]}")

    # [4] Modify TFRecord
    print("\n[4/4] Modifying TFRecord...")
    output_file = '/tmp/mini_pipeline_output.tfrecord.gz'

    try:
        example_count, purchase_count = modify_tfrecord(
            input_file, output_file, purchase_set
        )
        print(f"✓ Processed {example_count} examples")
        print(f"✓ Added {purchase_count} purchase labels")

        # Verify
        verify_dataset = tf.data.TFRecordDataset(output_file, compression_type='GZIP')
        verify_count = sum(1 for _ in verify_dataset)
        print(f"✓ Output verified: {verify_count} examples")

    except Exception as e:
        print(f"✗ ERROR: Modification failed: {e}")
        return False

    print("\n" + "=" * 70)
    print("STEP 5 PASSED ✓")
    print("=" * 70)
    print("\nSummary:")
    print(f"  Input file: {input_file[:60]}...")
    print(f"  Output file: {output_file}")
    print(f"  Examples processed: {example_count}")
    print(f"  Purchase labels added: {purchase_count}")
    print(f"  Purchase rate: {purchase_count*100/example_count:.1f}%")
    print("\nReady to scale up to full dataset!")
    print("=" * 70)

    return True


if __name__ == '__main__':
    import sys
    success = main()
    sys.exit(0 if success else 1)
