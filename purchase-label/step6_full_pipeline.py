#!/usr/bin/env python3
"""
STEP 6: Full Pipeline - Process All Data for Oct 19-21
Goal: Scale up to process all 72 hourly partitions with complete dataset
"""

import tensorflow as tf
from google.cloud import bigquery
from datetime import datetime, timedelta
import os


def generate_date_hour_list(start_date: str, end_date: str) -> list:
    """Generate list of (date, hour) tuples for date range."""
    start = datetime.strptime(start_date, "%Y-%m-%d")
    end = datetime.strptime(end_date, "%Y-%m-%d")

    date_hours = []
    current = start
    while current <= end:
        for hour in range(24):
            date_hours.append((current.strftime("%Y-%m-%d"), hour))
        current += timedelta(days=1)

    return date_hours


def query_purchases_for_date_range(start_date: str, end_date: str):
    """Query BigQuery for all purchase events from October 1st onwards."""
    client = bigquery.Client(project="maximal-furnace-783")

    query = f"""
    SELECT DISTINCT adsUuid
    FROM `maximal-furnace-783.sc_analytics.self_serve_sdk_event`
    WHERE DATE(time) >= '2025-10-01'
      AND LOWER(eventName) = 'purchase'
      AND LOWER(eventType) <> 'auto'
    """

    print("[BigQuery] Querying purchase events...")
    print(f"  Date filter: >= 2025-10-01")

    try:
        result = client.query(query).result()
        purchase_set = {row.adsUuid for row in result if row.adsUuid}
        print(f"✓ Found {len(purchase_set):,} unique purchase UUIDs")
        return purchase_set
    except Exception as e:
        print(f"✗ BigQuery query failed: {e}")
        raise


def process_one_hour(
    input_pattern: str,
    output_dir: str,
    purchase_set: set,
    date: str,
    hour: int,
    dry_run: bool = False
):
    """Process all files for one date/hour."""
    pattern = f"{input_pattern}/date={date}/hour={hour}/*.gz"
    files = tf.io.gfile.glob(pattern)

    if not files:
        return 0, 0, 0  # No files for this hour

    # Generate output path
    output_path = f"{output_dir}/date={date}/hour={hour}"

    total_examples = 0
    total_purchases = 0
    files_processed = 0

    for file_path in files:
        # Generate output file name from input file name
        file_name = os.path.basename(file_path)
        output_file = os.path.join(output_path, file_name)

        if dry_run:
            # In dry-run, just count files without processing
            files_processed += 1
            # Don't print individual files in dry-run to reduce verbosity
            continue

        # Create output directory
        if not tf.io.gfile.exists(output_path):
            tf.io.gfile.makedirs(output_path)

        # Process file
        options = tf.io.TFRecordOptions(compression_type='GZIP')
        dataset = tf.data.TFRecordDataset(file_path, compression_type='GZIP')

        purchase_count = 0
        example_count = 0

        with tf.io.TFRecordWriter(output_file, options=options) as writer:
            for serialized in dataset:
                ex = tf.train.Example()
                ex.ParseFromString(serialized.numpy())

                # Get ad_uuid
                ad_uuid_bytes = ex.features.feature['ad_uuid'].bytes_list.value
                if not ad_uuid_bytes:
                    continue

                ad_uuid = ad_uuid_bytes[0].decode('utf-8')

                # Add purchase label
                has_purchase = 1 if ad_uuid in purchase_set else 0
                ex.features.feature['is_transacted_v2'].int64_list.value.append(has_purchase)

                if has_purchase:
                    purchase_count += 1

                writer.write(ex.SerializeToString())
                example_count += 1

        total_examples += example_count
        total_purchases += purchase_count
        files_processed += 1

    return files_processed, total_examples, total_purchases


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Full pipeline for adding purchase labels")
    parser.add_argument('--start_date', default='2025-10-19', help='Start date (YYYY-MM-DD)')
    parser.add_argument('--end_date', default='2025-10-21', help='End date (YYYY-MM-DD)')
    parser.add_argument(
        '--input_base',
        default='gs://ads-ranker-training-data/prod/tfrecord',
        help='Input GCS path'
    )
    parser.add_argument(
        '--output_base',
        default='gs://ads-ranker-training-data/prod/tfrecord_with_purchase',
        help='Output GCS path'
    )
    parser.add_argument('--dry_run', action='store_true', help='Dry run (no file processing)')
    parser.add_argument(
        '--limit_hours',
        type=int,
        default=None,
        help='Limit to N hours (for testing)'
    )

    args = parser.parse_args()

    print("=" * 80)
    print("STEP 6: Full Pipeline - Add Purchase Labels to TFRecords")
    print("=" * 80)
    print(f"\nConfiguration:")
    print(f"  Date range: {args.start_date} to {args.end_date}")
    print(f"  Input: {args.input_base}")
    print(f"  Output: {args.output_base}")
    print(f"  Dry run: {args.dry_run}")
    if args.limit_hours:
        print(f"  Limit: {args.limit_hours} hours (for testing)")
    print("=" * 80)

    # Step 1: Query BigQuery for all purchase events
    print("\n[Step 1/3] Query BigQuery for purchase events...")
    try:
        purchase_set = query_purchases_for_date_range(args.start_date, args.end_date)
    except Exception as e:
        print(f"✗ Failed to query BigQuery: {e}")
        return False

    # Step 2: Generate date/hour list
    print("\n[Step 2/3] Generating schedule...")
    date_hours = generate_date_hour_list(args.start_date, args.end_date)

    if args.limit_hours:
        date_hours = date_hours[:args.limit_hours]

    print(f"✓ Will process {len(date_hours)} hourly partitions")
    print(f"  Date range: {date_hours[0][0]} hour {date_hours[0][1]} → {date_hours[-1][0]} hour {date_hours[-1][1]}")

    # Step 3: Process each hour
    print("\n[Step 3/3] Processing files...")
    print("-" * 80)

    total_files = 0
    total_examples = 0
    total_purchases = 0
    hours_with_data = 0

    for idx, (date, hour) in enumerate(date_hours, 1):
        hour_str = f"{date} {hour}:00"

        try:
            files_processed, examples, purchases = process_one_hour(
                args.input_base,
                args.output_base,
                purchase_set,
                date,
                hour,
                dry_run=args.dry_run
            )

            if files_processed > 0:
                hours_with_data += 1
                total_files += files_processed
                total_examples += examples
                total_purchases += purchases

                purchase_rate = (purchases / examples * 100) if examples > 0 else 0
                print(f"[{idx:3d}/{len(date_hours)}] {hour_str} | Files: {files_processed:3d} | "
                      f"Examples: {examples:8,d} | Purchases: {purchases:8,d} | Rate: {purchase_rate:6.2f}%")
            else:
                print(f"[{idx:3d}/{len(date_hours)}] {hour_str} | [No files]")

        except Exception as e:
            print(f"[{idx:3d}/{len(date_hours)}] {hour_str} | ✗ ERROR: {e}")

    print("-" * 80)

    # Summary
    print("\n" + "=" * 80)
    print("PIPELINE COMPLETE")
    print("=" * 80)

    print(f"\nResults:")
    print(f"  Hours processed: {hours_with_data}/{len(date_hours)}")
    print(f"  Files processed: {total_files:,}")
    print(f"  Total examples: {total_examples:,}")
    print(f"  Purchase labels added: {total_purchases:,}")

    if total_examples > 0:
        overall_rate = total_purchases / total_examples * 100
        print(f"  Overall purchase rate: {overall_rate:.4f}%")

    if args.dry_run:
        print(f"\n[DRY RUN] No files were actually processed.")
        print(f"Run without --dry_run to process actual files.")
    else:
        print(f"\n✓ Output location: {args.output_base}")

    print("=" * 80)
    return True


if __name__ == '__main__':
    import sys
    success = main()
    sys.exit(0 if success else 1)
