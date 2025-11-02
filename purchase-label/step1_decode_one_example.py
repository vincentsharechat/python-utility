#!/usr/bin/env python3
"""
STEP 1: Decode ONE Example from TFRecord
Goal: Prove we can decode a single TFRecord proto and find ad_uuid field
"""

import tensorflow as tf


def main():
    print("=" * 70)
    print("STEP 1: Decode ONE Example from TFRecord")
    print("=" * 70)

    # Read just 1 file from GCS
    file_pattern = "gs://ads-ranker-training-data/prod/tfrecord/date=2025-10-19/hour=0/*.gz"
    files = tf.io.gfile.glob(file_pattern)

    if not files:
        print("✗ ERROR: No files found at pattern")
        print(f"  Pattern: {file_pattern}")
        return False

    print(f"\n✓ Found {len(files)} files")
    print(f"  Using: {files[0][:80]}...")

    # Open and read 1 example
    print("\n[Reading first example...]")
    dataset = tf.data.TFRecordDataset(files[0], compression_type='GZIP')

    for idx, serialized in enumerate(dataset.take(1)):
        # Decode proto
        example = tf.train.Example()
        example.ParseFromString(serialized.numpy())

        print(f"\n✓ Successfully decoded example")
        print(f"  Total fields: {len(example.features.feature)}")

        # Print first 20 field names
        print("\nFirst 20 fields:")
        for i, key in enumerate(sorted(example.features.feature.keys())[:20]):
            feature = example.features.feature[key]

            # Determine type
            if feature.HasField('int64_list'):
                field_type = "int64"
                sample_val = feature.int64_list.value[:2] if feature.int64_list.value else []
            elif feature.HasField('float_list'):
                field_type = "float32"
                sample_val = feature.float_list.value[:2] if feature.float_list.value else []
            elif feature.HasField('bytes_list'):
                field_type = "bytes"
                sample_val = [v.decode('utf-8', errors='ignore')[:30] for v in feature.bytes_list.value[:2]]
            else:
                field_type = "unknown"
                sample_val = []

            print(f"  {i+1:2d}. {key:40s} ({field_type:8s}) {sample_val}")

        # Check ad_uuid exists
        print("\n[Checking for ad_uuid field...]")
        if 'ad_uuid' in example.features.feature:
            ad_uuid_bytes = example.features.feature['ad_uuid'].bytes_list.value
            if ad_uuid_bytes:
                ad_uuid = ad_uuid_bytes[0].decode('utf-8')
                print(f"✓ ad_uuid found: {ad_uuid[:60]}...")
            else:
                print("✗ ad_uuid field is empty")
                return False
        else:
            print("✗ ad_uuid field NOT FOUND")
            print(f"   Available fields: {list(example.features.feature.keys())[:10]}")
            return False

        # Check label fields
        print("\n[Checking for label fields...]")
        label_fields = ['ad_is_clicked', 'ads_is_installed', 'ads_is_transacted']
        for field in label_fields:
            if field in example.features.feature:
                value = example.features.feature[field].int64_list.value
                print(f"✓ {field:30s} = {value}")
            else:
                print(f"✗ {field:30s} NOT FOUND")

    print("\n" + "=" * 70)
    print("STEP 1 PASSED ✓")
    print("=" * 70)
    return True


if __name__ == '__main__':
    import sys
    success = main()
    sys.exit(0 if success else 1)
