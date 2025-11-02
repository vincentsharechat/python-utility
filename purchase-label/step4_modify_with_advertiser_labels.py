#!/usr/bin/env python3
"""
STEP 4 (REVISED): Modify TFRecords with Purchase Labels based on AdvertiserID
Goal: Add ads_has_purchase label based on whether advertiser has purchase events
"""

import tensorflow as tf


def get_purchase_advertisers_from_file(filepath: str) -> set:
    """Load advertiser IDs with purchases from file."""
    advertisers = set()
    try:
        with open(filepath, 'r') as f:
            for line in f:
                adv_id = line.strip()
                if adv_id:
                    advertisers.add(adv_id)
    except FileNotFoundError:
        print(f"⚠️  File not found: {filepath}")
        return set()

    return advertisers


def modify_tfrecord_with_advertiser_labels(
    input_file: str,
    output_file: str,
    purchase_advertisers: set,
    num_examples: int = 10
) -> tuple:
    """Modify TFRecord by adding ads_has_purchase label based on AdvertiserID."""
    print(f"\n[Modifying TFRecord file...]")
    print(f"  Input:  {input_file}")
    print(f"  Output: {output_file}")

    options = tf.io.TFRecordOptions(compression_type='GZIP')
    dataset = tf.data.TFRecordDataset(input_file, compression_type='GZIP')

    purchase_count = 0
    example_count = 0

    with tf.io.TFRecordWriter(output_file, options=options) as writer:
        for serialized in dataset.take(num_examples):
            example = tf.train.Example()
            example.ParseFromString(serialized.numpy())

            # Extract AdvertiserID
            advertiser_bytes = example.features.feature['AdvertiserID'].bytes_list.value
            if not advertiser_bytes:
                continue

            advertiser_id = advertiser_bytes[0].decode('utf-8')

            # Determine if advertiser has purchases
            has_purchase = 1 if advertiser_id in purchase_advertisers else 0

            # Add label to example
            example.features.feature['is_transacted_v2'].int64_list.value.append(has_purchase)

            if has_purchase:
                purchase_count += 1

            writer.write(example.SerializeToString())
            example_count += 1

    return example_count, purchase_count


def main():
    print("=" * 80)
    print("STEP 4: Modify TFRecord with Purchase Labels (by AdvertiserID)")
    print("=" * 80)

    # Load purchase advertisers
    purchase_advertisers = get_purchase_advertisers_from_file("/tmp/advertiser_ids_with_purchases.txt")

    if not purchase_advertisers:
        print("❌ No purchase advertiser IDs loaded")
        return False

    print(f"\n✓ Loaded {len(purchase_advertisers)} advertiser IDs with purchases")

    # Get input file
    file_pattern = "gs://ads-ranker-training-data/prod/tfrecord/date=2025-10-19/hour=0/part-*.gz"
    import glob as glob_module
    files = tf.io.gfile.glob(file_pattern)
    if not files:
        print(f"❌ No TFRecord files found at {file_pattern}")
        return False
    input_file = files[0]
    output_file = "/tmp/modified_tfrecord_with_purchase_labels.gz"

    # Modify file
    examples_processed, purchases_added = modify_tfrecord_with_advertiser_labels(
        input_file,
        output_file,
        purchase_advertisers,
        num_examples=10
    )

    if examples_processed == 0:
        print("❌ No examples processed")
        return False

    print(f"\n✓ Processed {examples_processed} examples")
    print(f"✓ Added purchase labels to {purchases_added} examples")

    if examples_processed > 0:
        rate = purchases_added / examples_processed * 100
        print(f"  Purchase rate: {rate:.1f}%")

    print(f"✓ Output saved to {output_file}")

    print("\n" + "=" * 80)
    print("STEP 4 PASSED ✓")
    print("=" * 80)
    return True


if __name__ == '__main__':
    import sys
    success = main()
    sys.exit(0 if success else 1)
