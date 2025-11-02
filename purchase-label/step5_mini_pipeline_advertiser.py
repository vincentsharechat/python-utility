#!/usr/bin/env python3
"""
STEP 5 (REVISED): Mini E2E Pipeline Test with AdvertiserID-based Labeling
Goal: Test the complete pipeline on small sample (10 examples)
"""

import tensorflow as tf
from google.cloud import bigquery


def step2_extract_advertiser_ids(num_examples: int = 20) -> set:
    """Step 2: Extract AdvertiserIDs from TFRecords."""
    print(f"\n[Step 2] Extracting AdvertiserIDs from {num_examples} examples...")

    file_pattern = "gs://ads-ranker-training-data/prod/tfrecord/date=2025-10-19/hour=0/*.gz"
    files = tf.io.gfile.glob(file_pattern)[:1]

    advertiser_ids = set()
    for file_path in files:
        dataset = tf.data.TFRecordDataset(file_path, compression_type='GZIP')
        for serialized in dataset.take(num_examples):
            example = tf.train.Example()
            example.ParseFromString(serialized.numpy())

            if 'AdvertiserID' in example.features.feature:
                adv_bytes = example.features.feature['AdvertiserID'].bytes_list.value
                if adv_bytes:
                    advertiser_ids.add(adv_bytes[0].decode('utf-8'))

    print(f"✓ Extracted {len(advertiser_ids)} unique AdvertiserIDs")
    return advertiser_ids


def step3_query_purchases_by_advertiser(advertiser_ids: set, date: str) -> set:
    """Step 3: Query BigQuery for purchase events by AdvertiserID."""
    if not advertiser_ids:
        print("⚠️  No AdvertiserIDs to query")
        return set()

    print(f"\n[Step 3] Querying BigQuery for purchase events...")

    client = bigquery.Client(project="maximal-furnace-783")

    adv_list = sorted(list(advertiser_ids))
    advs_quoted = [f"'{adv}'" for adv in adv_list]
    adv_in_clause = ", ".join(advs_quoted)

    query = f"""
    SELECT DISTINCT advertiserId
    FROM `maximal-furnace-783.sc_analytics.self_serve_sdk_event`
    WHERE DATE(time) = '{date}'
      AND LOWER(eventName) = 'purchase'
      AND LOWER(eventType) <> 'auto'
      AND advertiserId IN ({adv_in_clause})
    """

    try:
        result = client.query(query).result()
        purchase_advertisers = {row.advertiserId for row in result if row.advertiserId}
        print(f"✓ Found {len(purchase_advertisers)} advertiser IDs with purchases")
        return purchase_advertisers
    except Exception as e:
        print(f"✗ Query failed: {e}")
        raise


def step4_modify_tfrecord(input_file: str, purchase_advertisers: set, num_examples: int = 10) -> tuple:
    """Step 4: Modify TFRecords with purchase labels based on AdvertiserID."""
    print(f"\n[Step 4] Modifying TFRecords with labels...")

    dataset = tf.data.TFRecordDataset(input_file, compression_type='GZIP')

    purchase_count = 0
    example_count = 0
    modified_examples = []

    for serialized in dataset.take(num_examples):
        example = tf.train.Example()
        example.ParseFromString(serialized.numpy())

        # Extract AdvertiserID
        advertiser_bytes = example.features.feature['AdvertiserID'].bytes_list.value
        if not advertiser_bytes:
            continue

        advertiser_id = advertiser_bytes[0].decode('utf-8')

        # Add label
        has_purchase = 1 if advertiser_id in purchase_advertisers else 0
        example.features.feature['is_transacted_v2'].int64_list.value.append(has_purchase)

        if has_purchase:
            purchase_count += 1

        modified_examples.append(example.SerializeToString())
        example_count += 1

    print(f"✓ Modified {example_count} examples")
    print(f"✓ Added purchase labels to {purchase_count} examples")
    if example_count > 0:
        rate = purchase_count / example_count * 100
        print(f"  Purchase rate: {rate:.1f}%")

    return example_count, purchase_count


def main():
    print("=" * 80)
    print("STEP 5: Mini E2E Pipeline (AdvertiserID-based)")
    print("=" * 80)

    # Get sample TFRecord file
    file_pattern = "gs://ads-ranker-training-data/prod/tfrecord/date=2025-10-19/hour=0/*.gz"
    files = tf.io.gfile.glob(file_pattern)[:1]

    if not files:
        print("❌ No TFRecord files found")
        return False

    input_file = files[0]
    print(f"\nUsing TFRecord: {input_file}")

    # Step 2: Extract AdvertiserIDs
    advertiser_ids = step2_extract_advertiser_ids(num_examples=20)

    if not advertiser_ids:
        print("❌ Failed to extract AdvertiserIDs")
        return False

    print(f"  Sample IDs: {list(advertiser_ids)[:3]}")

    # Step 3: Query BigQuery
    try:
        purchase_advertisers = step3_query_purchases_by_advertiser(advertiser_ids, "2025-10-19")
    except Exception as e:
        print(f"❌ BigQuery query failed: {e}")
        return False

    if purchase_advertisers:
        print(f"  Sample with purchases: {list(purchase_advertisers)[:3]}")

    # Step 4: Modify TFRecords
    try:
        examples_processed, purchases_added = step4_modify_tfrecord(
            input_file,
            purchase_advertisers,
            num_examples=10
        )
    except Exception as e:
        print(f"❌ Failed to modify TFRecords: {e}")
        return False

    # Summary
    print("\n" + "=" * 80)
    print("STEP 5 PIPELINE SUMMARY")
    print("=" * 80)
    print(f"Examples processed: {examples_processed}")
    print(f"Purchase labels added: {purchases_added}")
    print(f"Advertiser IDs tested: {len(advertiser_ids)}")
    print(f"Advertisers with purchases: {len(purchase_advertisers)}")

    print("\n" + "=" * 80)
    print("STEP 5 PASSED ✓")
    print("=" * 80)
    return True


if __name__ == '__main__':
    import sys
    success = main()
    sys.exit(0 if success else 1)
