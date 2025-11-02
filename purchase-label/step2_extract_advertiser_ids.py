#!/usr/bin/env python3
"""
STEP 2 (REVISED): Extract AdvertiserIDs from TFRecords
Goal: Extract advertiser IDs to use as join key with BigQuery purchase events
(Instead of using ad_uuid which doesn't match)
"""

import tensorflow as tf


def extract_advertiser_ids_from_tfrecords(num_examples: int = 20) -> set:
    """Extract unique AdvertiserIDs from TFRecords."""
    print(f"\n[Extracting AdvertiserIDs from {num_examples} TFRecord examples...]")

    file_pattern = "gs://ads-ranker-training-data/prod/tfrecord/date=2025-10-19/hour=0/*.gz"
    files = tf.io.gfile.glob(file_pattern)[:1]

    if not files:
        print("❌ No TFRecord files found")
        return set()

    advertiser_ids = set()

    for file_path in files:
        dataset = tf.data.TFRecordDataset(file_path, compression_type='GZIP')
        for serialized in dataset.take(num_examples):
            example = tf.train.Example()
            example.ParseFromString(serialized.numpy())

            # Extract AdvertiserID field
            if 'AdvertiserID' in example.features.feature:
                adv_bytes = example.features.feature['AdvertiserID'].bytes_list.value
                if adv_bytes:
                    advertiser_id = adv_bytes[0].decode('utf-8')
                    advertiser_ids.add(advertiser_id)

    return advertiser_ids


def main():
    print("=" * 80)
    print("STEP 2: Extract AdvertiserIDs from TFRecords")
    print("=" * 80)

    # Extract advertiser IDs
    advertiser_ids = extract_advertiser_ids_from_tfrecords(20)

    if not advertiser_ids:
        print("❌ No AdvertiserIDs extracted")
        return False

    print(f"\n✓ Extracted {len(advertiser_ids)} unique AdvertiserIDs")

    # Save to file for next steps
    output_file = "/tmp/advertiser_ids.txt"
    with open(output_file, 'w') as f:
        for adv_id in sorted(advertiser_ids):
            f.write(f"{adv_id}\n")

    print(f"✓ Saved to {output_file}")

    # Show samples
    print(f"\nFirst 10 AdvertiserIDs:")
    for i, adv_id in enumerate(sorted(advertiser_ids)[:10], 1):
        print(f"  {i}. {adv_id}")

    print("\n" + "=" * 80)
    print("STEP 2 PASSED ✓")
    print("=" * 80)
    return True


if __name__ == '__main__':
    import sys
    success = main()
    sys.exit(0 if success else 1)
