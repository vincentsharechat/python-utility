#!/usr/bin/env python3
"""
Debug: Understand Data Relationship Between TFRecords and Purchase Events
Goal: Figure out how to properly join TFRecords with purchase events
"""

import tensorflow as tf
from google.cloud import bigquery


def analyze_tfrecord_schema():
    """Analyze all field names and types in TFRecords."""
    print("\n" + "="*80)
    print("STEP 1: TFRecord Schema Analysis")
    print("="*80)

    file_pattern = "gs://ads-ranker-training-data/prod/tfrecord/date=2025-10-19/hour=0/*.gz"
    files = tf.io.gfile.glob(file_pattern)[:1]

    if not files:
        print("❌ No TFRecord files found")
        return

    print(f"📂 Analyzing {len(files)} TFRecord file(s)...")

    all_fields = set()
    sample_values = {}

    for file_path in files:
        dataset = tf.data.TFRecordDataset(file_path, compression_type='GZIP')
        for idx, serialized in enumerate(dataset.take(100)):
            if idx == 0:  # Get sample from first example
                example = tf.train.Example()
                example.ParseFromString(serialized.numpy())

                for key, feature in example.features.feature.items():
                    all_fields.add(key)

                    # Capture sample value
                    if key not in sample_values:
                        if feature.HasField('bytes_list') and feature.bytes_list.value:
                            try:
                                sample_values[key] = feature.bytes_list.value[0].decode('utf-8')[:50]
                            except:
                                sample_values[key] = f"<bytes: {len(feature.bytes_list.value[0])} bytes>"
                        elif feature.HasField('int64_list') and feature.int64_list.value:
                            sample_values[key] = feature.int64_list.value[0]
                        elif feature.HasField('float_list') and feature.float_list.value:
                            sample_values[key] = feature.float_list.value[0]

    print(f"\n✓ Found {len(all_fields)} fields in TFRecords:")

    # Sort and display fields
    potential_id_fields = []
    for field in sorted(all_fields):
        sample = sample_values.get(field, "N/A")
        print(f"  • {field:40s} = {sample}")

        # Identify potential ID fields
        if any(keyword in field.lower() for keyword in ['id', 'uuid', 'key', 'identifier']):
            potential_id_fields.append(field)

    print(f"\n🎯 Potential ID/join fields in TFRecords:")
    for field in potential_id_fields:
        print(f"  • {field}")

    return all_fields, potential_id_fields


def analyze_bigquery_schema():
    """Analyze BigQuery event table schema."""
    print("\n" + "="*80)
    print("STEP 2: BigQuery Schema Analysis")
    print("="*80)

    client = bigquery.Client(project="maximal-furnace-783")
    table_id = "maximal-furnace-783.sc_analytics.self_serve_sdk_event"

    print(f"📊 Analyzing BigQuery table: {table_id}")

    try:
        table = client.get_table(table_id)

        print(f"\nFields in BigQuery table:")
        for schema_field in table.schema:
            print(f"  • {schema_field.name:30s} ({schema_field.field_type})")

        # Show sample data
        print(f"\n📋 Sample rows from purchase events:")
        query = """
        SELECT *
        FROM `maximal-furnace-783.sc_analytics.self_serve_sdk_event`
        WHERE DATE(time) = '2025-10-19'
          AND LOWER(eventName) = 'purchase'
        LIMIT 5
        """

        result = client.query(query).result()
        for idx, row in enumerate(result, 1):
            print(f"\n  Row {idx}:")
            for key in result.schema.names:
                value = row[key]
                print(f"    {key:30s}: {str(value)[:80]}")

        return table.schema

    except Exception as e:
        print(f"❌ Failed to query BigQuery: {e}")
        return None


def find_common_identifiers():
    """Try to find common identifier patterns."""
    print("\n" + "="*80)
    print("STEP 3: Search for Common Identifiers")
    print("="*80)

    # Get sample data from both sources
    print("📍 Extracting sample advertisers from TFRecords...")

    file_pattern = "gs://ads-ranker-training-data/prod/tfrecord/date=2025-10-19/hour=0/*.gz"
    files = tf.io.gfile.glob(file_pattern)[:1]

    tfrecord_advertiser_ids = set()
    tfrecord_campaign_ids = set()

    for file_path in files:
        dataset = tf.data.TFRecordDataset(file_path, compression_type='GZIP')
        for serialized in dataset.take(50):
            example = tf.train.Example()
            example.ParseFromString(serialized.numpy())

            if 'AdvertiserID' in example.features.feature:
                adv_bytes = example.features.feature['AdvertiserID'].bytes_list.value
                if adv_bytes:
                    tfrecord_advertiser_ids.add(adv_bytes[0].decode('utf-8'))

            if 'CampaignID' in example.features.feature:
                camp_bytes = example.features.feature['CampaignID'].bytes_list.value
                if camp_bytes:
                    tfrecord_campaign_ids.add(camp_bytes[0].decode('utf-8'))

    print(f"✓ Found {len(tfrecord_advertiser_ids)} advertiser IDs in TFRecords")
    print(f"✓ Found {len(tfrecord_campaign_ids)} campaign IDs in TFRecords")

    if tfrecord_advertiser_ids:
        print(f"\n  Sample AdvertiserIDs from TFRecords:")
        for adv_id in list(tfrecord_advertiser_ids)[:5]:
            print(f"    • {adv_id}")

    if tfrecord_campaign_ids:
        print(f"\n  Sample CampaignIDs from TFRecords:")
        for camp_id in list(tfrecord_campaign_ids)[:5]:
            print(f"    • {camp_id}")

    # Check if these exist in BigQuery
    print("\n📍 Checking if these IDs exist in BigQuery purchase events...")

    client = bigquery.Client(project="maximal-furnace-783")

    # Check AdvertiserID
    if tfrecord_advertiser_ids:
        adv_list = list(tfrecord_advertiser_ids)[:10]
        adv_quoted = [f"'{adv}'" for adv in adv_list]
        adv_clause = ", ".join(adv_quoted)

        query = f"""
        SELECT COUNT(DISTINCT adsUuid) as count
        FROM `maximal-furnace-783.sc_analytics.self_serve_sdk_event`
        WHERE DATE(time) BETWEEN '2025-10-19' AND '2025-10-21'
          AND LOWER(eventName) = 'purchase'
          AND advertiserID IN ({adv_clause})
        """

        try:
            result = client.query(query).result()
            count = list(result)[0]['count']
            print(f"✓ Found {count} purchase events for {len(adv_list)} advertiser IDs")
        except Exception as e:
            print(f"❌ Query failed: {e}")

    # Check CampaignID
    if tfrecord_campaign_ids:
        camp_list = list(tfrecord_campaign_ids)[:10]
        camp_quoted = [f"'{camp}'" for camp in camp_list]
        camp_clause = ", ".join(camp_quoted)

        query = f"""
        SELECT COUNT(DISTINCT adsUuid) as count
        FROM `maximal-furnace-783.sc_analytics.self_serve_sdk_event`
        WHERE DATE(time) BETWEEN '2025-10-19' AND '2025-10-21'
          AND LOWER(eventName) = 'purchase'
          AND campaignID IN ({camp_clause})
        """

        try:
            result = client.query(query).result()
            count = list(result)[0]['count']
            print(f"✓ Found {count} purchase events for {len(camp_list)} campaign IDs")
        except Exception as e:
            print(f"❌ Query failed: {e}")


def check_table_fields():
    """Check what fields are available in BigQuery event table."""
    print("\n" + "="*80)
    print("STEP 4: Examine BigQuery Table Availability")
    print("="*80)

    client = bigquery.Client(project="maximal-furnace-783")

    # List all tables in the schema
    dataset_id = "maximal-furnace-783.sc_analytics"
    print(f"📊 Tables in {dataset_id}:")

    try:
        tables = client.list_tables(dataset_id)
        for table in list(tables)[:20]:
            print(f"  • {table.table_id}")
    except Exception as e:
        print(f"❌ Failed to list tables: {e}")

    # Check if there are other event-related tables
    print(f"\n🔍 Looking for event tables that might have ad UUID mappings...")

    query = """
    SELECT table_name
    FROM `maximal-furnace-783.sc_analytics.INFORMATION_SCHEMA.TABLES`
    WHERE table_name LIKE '%event%' OR table_name LIKE '%purchase%'
    LIMIT 20
    """

    try:
        result = client.query(query).result()
        for row in result:
            print(f"  • {row['table_name']}")
    except Exception as e:
        print(f"❌ Query failed: {e}")


def main():
    print("="*80)
    print("DEBUG: Data Relationship Analysis")
    print("Goal: Understand how to join TFRecords with purchase events")
    print("="*80)

    # Step 1: Analyze TFRecord schema
    tfrecord_fields, potential_id_fields = analyze_tfrecord_schema()

    # Step 2: Analyze BigQuery schema
    bigquery_schema = analyze_bigquery_schema()

    # Step 3: Find common identifiers
    find_common_identifiers()

    # Step 4: Check table fields
    check_table_fields()

    print("\n" + "="*80)
    print("RECOMMENDATIONS")
    print("="*80)
    print("""
The UUID mismatch is likely due to data model differences:

TFRecords:
  • Ad impression/serving data
  • Contains: ad_uuid, AdvertiserID, CampaignID, CreativeID
  • Captured at ad serving time

BigQuery purchase events:
  • App user purchase events
  • Contains: adsUuid, advertiserID, campaignID (if available)
  • Captured at purchase time by the app

Possible Solutions:

1. JOIN BY ADVERTISER + TIME:
   - Match TFRecords to purchases by AdvertiserID + time window
   - Aggregate: Did this advertiser get any purchases?

2. CHECK ALTERNATIVE TABLES:
   - Is there a different BigQuery table with ad-to-purchase mappings?
   - Are there attribution/conversion tables?

3. JOIN BY CAMPAIGN:
   - Match by CampaignID if available in both
   - Aggregate: Did this campaign drive purchases?

4. USE DIFFERENT JOIN KEY:
   - Check if BigQuery has other identifiers (installation IDs, user IDs)
   - that can link to TFRecords

Next Step: Run a query to check if AdvertiserID/CampaignID join works
    """)


if __name__ == '__main__':
    main()
