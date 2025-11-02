#!/usr/bin/env python3
"""
STEP 3 (REVISED): Query BigQuery for Purchase Events by AdvertiserID
Goal: Find which advertiser IDs have purchase events
(Instead of querying by UUID which didn't work)
"""

from google.cloud import bigquery


def query_purchases_for_advertiser_ids(advertiser_ids: set, start_date: str, end_date: str) -> set:
    """Query BigQuery for purchase events by AdvertiserID."""
    if not advertiser_ids:
        print("❌ No AdvertiserIDs provided")
        return set()

    client = bigquery.Client(project="maximal-furnace-783")

    # Prepare AdvertiserID IN clause (limit to avoid SQL length limits)
    adv_list = sorted(list(advertiser_ids))[:200]
    advs_quoted = [f"'{adv}'" for adv in adv_list]
    adv_in_clause = ", ".join(advs_quoted)

    query = f"""
    SELECT DISTINCT advertiserId
    FROM `maximal-furnace-783.sc_analytics.self_serve_sdk_event`
    WHERE DATE(time) >= '2025-10-01'
      AND LOWER(eventName) = 'purchase'
      AND LOWER(eventType) <> 'auto'
      AND advertiserId IN ({adv_in_clause})
    """

    print(f"[BigQuery] Querying purchase events by AdvertiserID...")
    print(f"  Date filter: >= 2025-10-01")
    print(f"  AdvertiserIDs to search: {len(adv_list)}")

    try:
        result = client.query(query).result()
        purchase_advertiser_set = {row.advertiserId for row in result if row.advertiserId}
        print(f"✓ Found {len(purchase_advertiser_set)} advertiser IDs with purchase events")
        return purchase_advertiser_set
    except Exception as e:
        print(f"✗ BigQuery query failed: {e}")
        raise


def get_advertiser_ids_from_file(filepath: str) -> set:
    """Load advertiser IDs from file."""
    advertiser_ids = set()
    try:
        with open(filepath, 'r') as f:
            for line in f:
                adv_id = line.strip()
                if adv_id:
                    advertiser_ids.add(adv_id)
    except FileNotFoundError:
        print(f"⚠️  File not found: {filepath}")
        print("   Make sure to run step 2 first")
        return set()

    return advertiser_ids


def main():
    print("=" * 80)
    print("STEP 3: Query BigQuery for Purchase Events by AdvertiserID")
    print("=" * 80)

    # Load advertiser IDs from file (created by step 2)
    advertiser_ids = get_advertiser_ids_from_file("/tmp/advertiser_ids.txt")

    if not advertiser_ids:
        print("❌ No AdvertiserIDs loaded")
        return False

    print(f"\n✓ Loaded {len(advertiser_ids)} AdvertiserIDs from file")

    # Query BigQuery
    purchase_advertisers = query_purchases_for_advertiser_ids(
        advertiser_ids,
        start_date="2025-10-19",
        end_date="2025-10-21"
    )

    if not purchase_advertisers:
        print("⚠️  No purchase advertisers found")

    # Save to file for next steps
    output_file = "/tmp/advertiser_ids_with_purchases.txt"
    with open(output_file, 'w') as f:
        for adv_id in sorted(purchase_advertisers):
            f.write(f"{adv_id}\n")

    print(f"✓ Saved to {output_file}")

    # Show samples
    print(f"\nFirst 10 AdvertiserIDs with purchases:")
    for i, adv_id in enumerate(sorted(purchase_advertisers)[:10], 1):
        print(f"  {i}. {adv_id}")

    print("\n" + "=" * 80)
    print("STEP 3 PASSED ✓")
    print("=" * 80)
    return True


if __name__ == '__main__':
    import sys
    success = main()
    sys.exit(0 if success else 1)
