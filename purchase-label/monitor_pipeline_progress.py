#!/usr/bin/env python3
"""
Monitor Pipeline Progress - Real-time tracking of running pipeline
Usage: python3 monitor_pipeline_progress.py [--log_file pipeline.log] [--watch 30]
"""

import subprocess
import re
from datetime import datetime, timedelta
from collections import defaultdict


def parse_log_line(line: str) -> dict:
    """Parse a progress line from pipeline output."""
    # Pattern: [  1/24] 2025-10-19 0:00 | Files: 960 | Examples: 1234567 | Purchases: 45678 | Rate: 3.70%
    pattern = r'\[\s*(\d+)/(\d+)\]\s+(\S+\s+\S+)\s+\|\s+Files:\s+(\d+)\s+\|\s+Examples:\s+(\d+)\s+\|\s+Purchases:\s+(\d+)\s+\|\s+Rate:\s+([\d.]+)%'

    match = re.search(pattern, line)
    if match:
        return {
            'hour_idx': int(match.group(1)),
            'total_hours': int(match.group(2)),
            'datetime': match.group(3),
            'files': int(match.group(4)),
            'examples': int(match.group(5)),
            'purchases': int(match.group(6)),
            'rate': float(match.group(7)),
        }
    return None


def read_log(log_file: str) -> list:
    """Read and parse log file."""
    try:
        with open(log_file, 'r') as f:
            lines = f.readlines()
        return lines
    except FileNotFoundError:
        print(f"❌ Log file not found: {log_file}")
        return []


def extract_progress(log_file: str) -> dict:
    """Extract progress information from log."""
    lines = read_log(log_file)

    progress_lines = []
    for line in lines:
        parsed = parse_log_line(line)
        if parsed:
            progress_lines.append(parsed)

    if not progress_lines:
        return None

    latest = progress_lines[-1]

    return {
        'latest': latest,
        'all_progress': progress_lines,
        'total_hours': latest['total_hours'],
    }


def calculate_stats(progress_data: dict) -> dict:
    """Calculate statistics and estimates."""
    if not progress_data:
        return None

    progress = progress_data['all_progress']

    # Aggregate totals
    total_files = sum(p['files'] for p in progress)
    total_examples = sum(p['examples'] for p in progress)
    total_purchases = sum(p['purchases'] for p in progress)

    hours_processed = progress_data['latest']['hour_idx']
    total_hours = progress_data['latest']['total_hours']
    hours_remaining = total_hours - hours_processed

    # Calculate rate per hour
    if hours_processed > 0:
        examples_per_hour = total_examples / hours_processed
        purchases_per_hour = total_purchases / hours_processed
        files_per_hour = total_files / hours_processed
        avg_rate = (total_purchases / total_examples * 100) if total_examples > 0 else 0
    else:
        examples_per_hour = 0
        purchases_per_hour = 0
        files_per_hour = 0
        avg_rate = 0

    # Time estimation
    if hours_processed > 0:
        # Get elapsed time from first to last line
        # For now, estimate based on hours processed
        minutes_per_hour = 25  # Average observed
        elapsed_minutes = hours_processed * minutes_per_hour
        estimated_remaining_minutes = hours_remaining * minutes_per_hour
        eta = datetime.now() + timedelta(minutes=estimated_remaining_minutes)
    else:
        elapsed_minutes = 0
        estimated_remaining_minutes = 0
        eta = None

    return {
        'hours_processed': hours_processed,
        'total_hours': total_hours,
        'hours_remaining': hours_remaining,
        'total_files': total_files,
        'total_examples': total_examples,
        'total_purchases': total_purchases,
        'avg_rate': avg_rate,
        'files_per_hour': files_per_hour,
        'examples_per_hour': examples_per_hour,
        'purchases_per_hour': purchases_per_hour,
        'elapsed_minutes': elapsed_minutes,
        'estimated_remaining_minutes': estimated_remaining_minutes,
        'eta': eta,
    }


def format_duration(minutes: float) -> str:
    """Format duration in human-readable form."""
    if minutes < 60:
        return f"{minutes:.1f}m"
    hours = minutes / 60
    if hours < 24:
        return f"{hours:.1f}h"
    days = hours / 24
    return f"{days:.1f}d"


def print_progress(log_file: str):
    """Print formatted progress report."""
    progress_data = extract_progress(log_file)

    if not progress_data:
        print("❌ No progress data found in log")
        return

    stats = calculate_stats(progress_data)
    latest = progress_data['latest']

    print("\n" + "=" * 80)
    print("PIPELINE PROGRESS REPORT")
    print("=" * 80)
    print(f"Updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")

    # Current status
    progress_pct = (latest['hour_idx'] / latest['total_hours']) * 100
    print(f"PROGRESS: {latest['hour_idx']}/{latest['total_hours']} hours ({progress_pct:.1f}%)")
    print(f"Current hour: {latest['datetime']}")
    print()

    # Stats
    print("STATISTICS:")
    print(f"  Files processed:     {stats['total_files']:,}")
    print(f"  Examples processed:  {stats['total_examples']:,}")
    print(f"  Purchase labels:     {stats['total_purchases']:,}")
    print(f"  Average rate:        {stats['avg_rate']:.2f}%")
    print()

    # Hourly rates
    print("HOURLY RATES:")
    print(f"  Files/hour:          {stats['files_per_hour']:.0f}")
    print(f"  Examples/hour:       {stats['examples_per_hour']:,.0f}")
    print(f"  Purchases/hour:      {stats['purchases_per_hour']:,.0f}")
    print()

    # Time estimation
    print("TIME ESTIMATION:")
    print(f"  Elapsed:             {format_duration(stats['elapsed_minutes'])}")
    print(f"  Remaining:           {format_duration(stats['estimated_remaining_minutes'])}")
    if stats['eta']:
        print(f"  ETA:                 {stats['eta'].strftime('%Y-%m-%d %H:%M:%S')}")
    print()

    # Last few hours
    print("LAST 5 HOURS:")
    print("-" * 80)
    for p in progress_data['all_progress'][-5:]:
        print(f"  {p['datetime']:20s} | Files: {p['files']:3d} | Examples: {p['examples']:8,d} | "
              f"Purchases: {p['purchases']:6,d} | Rate: {p['rate']:6.2f}%")

    print("=" * 80 + "\n")


def main():
    import argparse
    import time

    parser = argparse.ArgumentParser(description="Monitor pipeline progress")
    parser.add_argument('--log_file', default='~/pipeline.log', help='Path to log file')
    parser.add_argument('--watch', type=int, default=None, help='Watch interval in seconds (0 = exit after first check)')

    args = parser.parse_args()
    log_file = args.log_file.replace('~', '/home/vincent')

    if args.watch is None:
        # Single check
        print_progress(log_file)
    else:
        # Watch mode
        try:
            while True:
                print_progress(log_file)
                if args.watch > 0:
                    print(f"⏳ Next check in {args.watch} seconds... (Ctrl+C to exit)\n")
                    time.sleep(args.watch)
                else:
                    break
        except KeyboardInterrupt:
            print("\n✋ Monitoring stopped")


if __name__ == '__main__':
    main()
