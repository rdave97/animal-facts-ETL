# Meowfacts ETL Pipeline

Reads every language file from a local [meowfacts](https://github.com/wh-iterabb-it/meowfacts) clone and writes a single dated JSON with all facts — ready to load into any BI tool or warehouse.

## Setup

Python 3.10+. The ETL script has no dependencies; the dashboard needs two extras:

```bash
pip install -r requirements.txt
```

## Usage

**Generate the dataset:**

```bash
python fetch_meowfacts.py
# writes meowfacts_YYYY-MM-DD.json to the current directory
```

```bash
# override paths if needed
python fetch_meowfacts.py --repo-path /path/to/meowfacts --output-dir /data/out
```

**Launch the dashboard:**

```bash
streamlit run dashboard.py
# open http://localhost:8501
```

![Meowfacts Explorer](dashboard_screenshot.png)

## Tests

```bash
python -m unittest test_fetch_meowfacts -v
```

## Output format

Each run produces `meowfacts_YYYY-MM-DD.json` (older snapshots are never overwritten):

```json
{
  "metadata": {
    "generated_at": "2026-06-10T00:00:00+00:00",
    "source_repo": "https://github.com/wh-iterabb-it/meowfacts",
    "total_languages": 15,
    "total_facts": 1345,
    "languages": [{ "code": "eng-us", "name": "english", "fact_count": 91, ... }]
  },
  "facts": [
    {
      "id": "eng-us-0001",
      "language_code": "eng-us",
      "language_name": "english",
      "language_iso": "eng",
      "language_locale": "us",
      "language_full_name": "english (United States)",
      "fact_index": 1,
      "text": "In 1987 cats overtook dogs as the number one pet in America."
    }
  ]
}
```

## Scheduling

The script is stateless so it's easy to drop into any scheduler:

**cron**
```cron
0 2 * * * /usr/bin/python3 /path/to/fetch_meowfacts.py --output-dir /data/out >> /var/log/meowfacts.log 2>&1
```

**Airflow**
```python
from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.bash import BashOperator

with DAG("meowfacts_daily", start_date=datetime(2026, 1, 1),
         schedule_interval="0 2 * * *", catchup=False,
         default_args={"retries": 1, "retry_delay": timedelta(minutes=5)}) as dag:
    BashOperator(
        task_id="fetch",
        bash_command="python /path/to/fetch_meowfacts.py --output-dir /data/out",
    )
```

**GitHub Actions**
```yaml
on:
  schedule:
    - cron: "0 2 * * *"
jobs:
  extract:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with: { repository: wh-iterabb-it/meowfacts, path: meowfacts }
      - uses: actions/checkout@v4
        with: { path: pipeline }
      - run: pip install -r pipeline/requirements.txt
      - run: python pipeline/fetch_meowfacts.py --repo-path meowfacts --output-dir output
      - uses: actions/upload-artifact@v4
        with: { name: meowfacts-snapshot, path: output/meowfacts_*.json }
```
