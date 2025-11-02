#!/usr/bin/env python3
"""
STEP 3: Query BigQuery for Purchase Events Using adsUUID Filter
Goal: Query BQ for purchase events, filtered by extracted adsUUIDs from TFRecords
This is more efficient than querying all purchases and then filtering
"""

from google.cloud import bigquery
from typing import Set, Optional


def query_purchases_for_uuids(
    uuid_list: Set[str],
    start_date: str,
    end_date: str
) -> Set[str]:
    """Query BigQuery for purchase events for specific adsUUIDs."""
    client = bigquery.Client(project="maximal-furnace-783")

    # Convert set to list and limit for testing
    uuid_array = sorted(list(uuid_list))[:100]

    # Build IN clause for BigQuery
    uuids_quoted = [f"'{uuid}'" for uuid in uuid_array]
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
    purchase_uuids = {row.adsUuid for row in result if row.adsUuid}
    return purchase_uuids


def main(uuid_file: Optional[str] = None):
    print("=" * 70)
    print("STEP 3: Query BigQuery for Purchase Events (UUID-Filtered)")
    print("=" * 70)

    # Load adsUUIDs from file if provided
    print("\n[Loading adsUUIDs...]")
    uuid_file = uuid_file or '/tmp/test_uuids.txt'

    try:
        with open(uuid_file, 'r') as f:
            extracted_uuids = set(line.strip() for line in f if line.strip())
        print(f"✓ Loaded {len(extracted_uuids)} adsUUIDs from {uuid_file}")

        if len(extracted_uuids) == 0:
            print(f"✗ ERROR: No UUIDs loaded from {uuid_file}")
            print(f"  Run step2_extract_10_uuids.py first")
            return False

    except FileNotFoundError:
        print(f"✗ ERROR: UUID file not found: {uuid_file}")
        print(f"  Run step2_extract_10_uuids.py first")
        return False

    # Initialize BigQuery client
    print("\n[Initializing BigQuery client...]")
    try:
        client = bigquery.Client(project="maximal-furnace-783")
        print("✓ BigQuery client initialized")
    except Exception as e:
        print(f"✗ ERROR: Failed to initialize BigQuery client")
        print(f"  {e}")
        return False

    # Query BigQuery with UUID filter
    print("\n[Running BigQuery query with UUID filter...]")
    print(f"Date range: 2025-10-19 to 2025-10-19")
    print(f"Event type: purchase")
    print(f"Event type filter: not 'auto'")
    print(f"UUID filter: {len(extracted_uuids)} adsUUIDs from TFRecords")

    try:
        purchase_uuids = query_purchases_for_uuids(
            extracted_uuids,
            '2025-10-19',
            '2025-10-19'
        )
        print("✓ Query executed successfully")
    except Exception as e:
        print(f"✗ ERROR: Query execution failed")
        print(f"  {e}")
        return False

    # Collect results
    print("\n[Collecting results...]")
    purchase_uuids_list = list(purchase_uuids)

    print(f"✓ Found {len(purchase_uuids)} purchase UUIDs")

    if len(purchase_uuids) == 0:
        print("⚠️  Warning: No purchase events found for this date")

    # Display sample
    print("\nSample purchase UUIDs:")
    for i, uuid in enumerate(purchase_uuids[:5], 1):
        print(f"  {i}. {uuid}")

    if len(purchase_uuids) > 5:
        print(f"  ... and {len(purchase_uuids) - 5} more")

    # Save to file
    output_file = '/tmp/purchase_uuids.txt'
    print(f"\n[Saving to {output_file}...]")

    with open(output_file, 'w') as f:
        for uuid in purchase_uuids:
            f.write(f"{uuid}\n")

    print(f"✓ Saved {len(purchase_uuids)} purchase UUIDs")

    # Verify saved file
    print("\n[Verifying saved file...]")
    with open(output_file, 'r') as f:
        saved_uuids = [line.strip() for line in f if line.strip()]

    if len(saved_uuids) == len(purchase_uuids):
        print(f"✓ File verification passed")
        print(f"  File: {output_file}")
        print(f"  Count: {len(saved_uuids)}")
    else:
        print(f"✗ File verification failed")
        return False

    print("\n" + "=" * 70)
    print("STEP 3 PASSED ✓")
    print("=" * 70)
    return True


if __name__ == '__main__':
    import sys
    import argparse

    parser = argparse.ArgumentParser(description="Query BigQuery for purchase events (UUID-filtered)")
    parser.add_argument(
        '--uuid_file',
        default='/tmp/test_uuids.txt',
        help='File containing adsUUIDs from TFRecords (from step2)'
    )
    parser.add_argument(
        '--start_date',
        default='2025-10-19',
        help='Start date for purchase query (YYYY-MM-DD)'
    )
    parser.add_argument(
        '--end_date',
        default='2025-10-19',
        help='End date for purchase query (YYYY-MM-DD)'
    )

    args = parser.parse_args()

    # For main() with date range support
    def main_with_dates():
        print("=" * 70)
        print("STEP 3: Query BigQuery for Purchase Events (UUID-Filtered)")
        print("=" * 70)

        # Load adsUUIDs from file
        print(f"\n[Loading adsUUIDs from {args.uuid_file}...]")
        try:
            with open(args.uuid_file, 'r') as f:
                extracted_uuids = set(line.strip() for line in f if line.strip())
            print(f"✓ Loaded {len(extracted_uuids)} adsUUIDs")

            if len(extracted_uuids) == 0:
                print(f"✗ ERROR: No UUIDs found in {args.uuid_file}")
                return False
        except FileNotFoundError:
            print(f"✗ ERROR: UUID file not found: {args.uuid_file}")
            return False

        # Query BigQuery
        print(f"\n[Running BigQuery query...]")
        print(f"  Date range: {args.start_date} to {args.end_date}")
        print(f"  Filtering for {len(extracted_uuids)} adsUUIDs from TFRecords")

        try:
            purchase_uuids = query_purchases_for_uuids(
                extracted_uuids,
                args.start_date,
                args.end_date
            )
            print(f"✓ Query executed successfully")
        except Exception as e:
            print(f"✗ ERROR: Query execution failed: {e}")
            return False

        # Results
        print(f"\n✓ Found {len(purchase_uuids)} purchase UUIDs in query results")

        # Show intersection
        intersection = extracted_uuids.intersection(purchase_uuids)
        print(f"✓ {len(intersection)}/{len(extracted_uuids)} extracted UUIDs have purchases")

        # Display samples
        if len(purchase_uuids) > 0:
            print("\nSample purchase UUIDs:")
            for i, uuid in enumerate(list(purchase_uuids)[:3], 1):
                print(f"  {i}. {uuid}")

        # Save to file
        output_file = '/tmp/purchase_uuids.txt'
        print(f"\n[Saving to {output_file}...]")
        with open(output_file, 'w') as f:
            for uuid in sorted(purchase_uuids):
                f.write(f"{uuid}\n")
        print(f"✓ Saved {len(purchase_uuids)} purchase UUIDs")

        print("\n" + "=" * 70)
        print("STEP 3 PASSED ✓")
        print("=" * 70)
        return True

    success = main_with_dates()
    sys.exit(0 if success else 1)
