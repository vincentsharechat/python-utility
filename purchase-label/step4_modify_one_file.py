#!/usr/bin/env python3
"""
STEP 4: Modify ONE TFRecord File
Goal: Add purchase label to 10 examples and re-encode to new TFRecord
"""

import tensorflow as tf


def main():
    print("=" * 70)
    print("STEP 4: Modify ONE TFRecord File")
    print("=" * 70)

    # Load purchase UUIDs
    print("\n[Loading purchase UUIDs...]")
    purchase_file = '/tmp/purchase_uuids.txt'

    try:
        with open(purchase_file, 'r') as f:
            purchase_set = set(line.strip() for line in f if line.strip())
        print(f"✓ Loaded {len(purchase_set)} purchase UUIDs")
    except FileNotFoundError:
        print(f"✗ ERROR: Purchase UUIDs file not found: {purchase_file}")
        print(f"  Make sure to run step3_query_sample_purchases.py first")
        return False

    # Read input file
    print("\n[Reading input TFRecord...]")
    file_pattern = "gs://ads-ranker-training-data/prod/tfrecord/date=2025-10-19/hour=0/*.gz"
    files = tf.io.gfile.glob(file_pattern)

    if not files:
        print(f"✗ ERROR: No input files found")
        return False

    print(f"✓ Found {len(files)} files")
    print(f"  Using: {files[0][:80]}...")

    input_file = files[0]
    output_file = '/tmp/test_modified.tfrecord.gz'

    # Process examples
    print(f"\n[Processing 10 examples from input...]")

    options = tf.io.TFRecordOptions(compression_type='GZIP')
    dataset = tf.data.TFRecordDataset(input_file, compression_type='GZIP')

    purchase_count = 0
    example_count = 0

    with tf.io.TFRecordWriter(output_file, options=options) as writer:
        for serialized in dataset.take(10):
            # Decode
            example = tf.train.Example()
            example.ParseFromString(serialized.numpy())

            # Get ad_uuid
            ad_uuid_bytes = example.features.feature['ad_uuid'].bytes_list.value
            if not ad_uuid_bytes:
                print(f"⚠️  Warning: Example {example_count} has no ad_uuid, skipping")
                continue

            ad_uuid = ad_uuid_bytes[0].decode('utf-8')

            # Add new label field
            has_purchase = 1 if ad_uuid in purchase_set else 0
            example.features.feature['is_transacted_v2'].int64_list.value.append(has_purchase)

            if has_purchase:
                purchase_count += 1

            # Re-encode and write
            writer.write(example.SerializeToString())
            example_count += 1

    print(f"✓ Processed {example_count} examples")
    print(f"✓ Added {purchase_count} purchase labels")
    print(f"  Purchase rate: {purchase_count}/{example_count} ({purchase_count*100/example_count:.1f}%)")
    print(f"✓ Output file: {output_file}")

    # Verify output file
    print(f"\n[Verifying output TFRecord...]")

    try:
        verify_dataset = tf.data.TFRecordDataset(output_file, compression_type='GZIP')
        verify_count = 0
        verify_purchase_count = 0

        for serialized in verify_dataset:
            ex = tf.train.Example()
            ex.ParseFromString(serialized.numpy())

            # Check if label field exists
            if 'is_transacted_v2' not in ex.features.feature:
                print(f"✗ ERROR: is_transacted_v2 field missing in output")
                return False

            label_value = ex.features.feature['is_transacted_v2'].int64_list.value
            if label_value:
                if label_value[0] == 1:
                    verify_purchase_count += 1

            verify_count += 1

        if verify_count != example_count:
            print(f"✗ ERROR: Example count mismatch")
            print(f"  Written: {example_count}, Read: {verify_count}")
            return False

        print(f"✓ Output verification passed")
        print(f"  Examples: {verify_count}")
        print(f"  Purchase labels: {verify_purchase_count}")
        print(f"  All have is_transacted_v2 field: YES")

    except Exception as e:
        print(f"✗ ERROR: Verification failed")
        print(f"  {e}")
        return False

    print("\n" + "=" * 70)
    print("STEP 4 PASSED ✓")
    print("=" * 70)
    return True


if __name__ == '__main__':
    import sys
    success = main()
    sys.exit(0 if success else 1)
