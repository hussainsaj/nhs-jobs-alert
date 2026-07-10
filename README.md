# NHS Jobs Alert

A Python scraper that monitors Health Jobs UK for new NHS jobs and can send alerts by email.

## Requirements

- Python 3.9+
- A working browser environment for Playwright

## Setup

1. Create and activate a virtual environment (recommended):
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Install the Playwright browser runtime:
   ```bash
   playwright install chromium
   ```

## Configuration

Before running the scraper, create a file named config.json in the project root.

Example basic structure:

```json
{
  "site_parameters": {
    "sector": "medical_dental",
    "grade_labels": [
      "Foundation Year 2"
    ],
    "region_label": "UK"
  },
  "page_delay": 1.5,
  "max_pages": 5,
  "heartbeat_interval": 600,
  "email-settings": {
    "sender_email": "your_email@gmail.com",
    "receiver_email": "recipient_email@gmail.com",
    "password": "your_gmail_app_password"
  }
}
```

### Notes

- The scraper reads config.json automatically from the project root.
- The email password should ideally be a Gmail app password rather than your normal account password.
- You can also override email settings with environment variables:
  - GMAIL_EMAIL
  - GMAIL_RECEIVER
  - GMAIL_PASSWORD

## Running

Start the app with:

```bash
python3 main.py
```

The script will:
- scrape job listings based on your config,
- compare them with previously seen jobs,
- append new results to jobs.csv,
- send email alerts for new jobs.

## Output files

- jobs.csv: stores scraped jobs for reference/history
- config.json: your runtime settings
