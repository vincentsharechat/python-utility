# Python Utility Collection

A collection of Python utilities for data processing, ML workflows, and cloud operations.

## Projects

### 1. [Purchase Label](./purchase-label/)

Add purchase event labels to existing TFRecords by joining with BigQuery purchase events.

**Features:**
- TFRecord decoding and encoding
- BigQuery integration for purchase event lookup
- Incremental processing pipeline
- Full end-to-end validation workflow

**Quick Start:**
```bash
cd purchase-label
python3 step1_decode_one_example.py
```

See [purchase-label/README.md](./purchase-label/README.md) for detailed documentation.

---

## Setup

```bash
# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

## Requirements

- Python 3.10+
- TensorFlow 2.13+
- Google Cloud SDK (for BigQuery and GCS access)

## License

MIT License

## Author

Vincent Tatan - October 2025
