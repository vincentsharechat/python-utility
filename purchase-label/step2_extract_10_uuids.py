#!/usr/bin/env python3
"""
STEP 2: Extract 10 adsUUIDs from TFRecords
Goal: Extract 10 unique adsUUIDs and save to file
"""

import tensorflow as tf


def main():
    print("=" * 70)
    print("STEP 2: Extract 10 adsUUIDs from TFRecords")
    print("=" * 70)

    # Read from same file as Step 1
    file_pattern = "gs://ads-ranker-training-data/prod/tfrecord/date=2025-10-19/hour=0/*.gz"
    files = tf.io.gfile.glob(file_pattern)

    if not files:
        print("✗ ERROR: No files found")
        return False

    print(f"\n✓ Found {len(files)} files")
    print(f"  Using: {files[0][:80]}...")

    # Extract 10 UUIDs
    print("\n[Extracting 10 UUIDs...]")
    dataset = tf.data.TFRecordDataset(files[0], compression_type='GZIP')

    uuids = []
    for serialized in dataset.take(10):
        example = tf.train.Example()
        example.ParseFromString(serialized.numpy())

        # Get ad_uuid
        ad_uuid_bytes = example.features.feature['ad_uuid'].bytes_list.value
        if ad_uuid_bytes:
            uuid = ad_uuid_bytes[0].decode('utf-8')
            uuids.append(uuid)

    print(f"\n✓ Extracted {len(uuids)} UUIDs")

    if len(uuids) == 0:
        print("✗ ERROR: No UUIDs extracted")
        return False

    # Display UUIDs
    print("\nExtracted UUIDs:")
    for i, uuid in enumerate(uuids, 1):
        print(f"  {i:2d}. {uuid}")

    # Save to file
    output_file = '/tmp/test_uuids.txt'
    print(f"\n[Saving to {output_file}...]")

    with open(output_file, 'w') as f:
        for uuid in uuids:
            f.write(f"{uuid}\n")

    print(f"✓ Saved {len(uuids)} UUIDs")

    # Verify saved file
    print("\n[Verifying saved file...]")
    with open(output_file, 'r') as f:
        saved_uuids = [line.strip() for line in f]

    if len(saved_uuids) == len(uuids):
        print(f"✓ File verification passed")
        print(f"  File: {output_file}")
        print(f"  Count: {len(saved_uuids)}")
    else:
        print(f"✗ File verification failed")
        return False

    print("\n" + "=" * 70)
    print("STEP 2 PASSED ✓")
    print("=" * 70)
    return True


if __name__ == '__main__':
    import sys
    success = main()
    sys.exit(0 if success else 1)
