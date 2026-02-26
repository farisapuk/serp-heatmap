# SERP Heatmap Tool

A local SEO ranking tracker that queries Google SERPs across multiple locations and visualizes ranking strength as a color-coded heatmap.

## Features

- Track keyword rankings across multiple locations (ZIP codes, cities, GPS coordinates)
- Pulls organic rankings, local pack rankings, and map pack rankings via SerpAPI
- Visual heatmap: Green (1-3), Yellow (4-10), Red (>10), Gray (not ranking)
- Web dashboard for managing keywords, locations, and viewing results
- CLI runner for automated daily scans (cron-ready)
- SQLite database for persistent storage
- Docker support

## Quick Start

### 1. Clone and configure

```bash
git clone https://github.com/farisapuk/serp-heatmap.git
cd serp-heatmap
cp .env.example .env
# Edit .env and add your SERPAPI_KEY
```

### 2. Install dependencies

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 3. Run locally

```bash
uvicorn main:app --reload
```

Open http://localhost:8000 in your browser.

## Usage

### Adding Keywords

Via web dashboard: Type keyword in the Keywords input and click Add.

Via API:
```bash
curl -X POST http://localhost:8000/api/keywords \
  -H "Content-Type: application/json" \
  -d '{"keyword": "moving company near me"}'
```

### Adding Locations

Via web dashboard: Enter a label and a ZIP code, city name, or GPS coordinates.

Via API:
```bash
curl -X POST http://localhost:8000/api/locations \
  -H "Content-Type: application/json" \
  -d '{"name": "Downtown Chicago", "value": "60601"}'
```

### Running a Scan

Via web dashboard: Click **Run Scan** button.

Via API:
```bash
curl -X POST http://localhost:8000/api/run-scan
```

Via CLI:
```bash
python cli.py --run-all
```

### Viewing Heatmaps

Visit `http://localhost:8000` and select a keyword from the Heatmap dropdown.

Direct PNG: `http://localhost:8000/heatmap/moving+company+near+me`

### Scheduling Daily Runs

Add to crontab (`crontab -e`):
```
0 6 * * * cd /opt/serp-heatmap && /opt/serp-heatmap/venv/bin/python cli.py --run-all >> /var/log/serp-heatmap.log 2>&1
```

## Example Keywords

- `moving company near me`
- `plumber Chicago`
- `dentist 60601`
- `best pizza downtown`

## Example Locations

| Label | Value |
|-------|-------|
| Chicago Loop | 60601 |
| Lincoln Park | 60614 |
| Wicker Park | 60622 |
| Austin TX | Austin, Texas |
| NYC Manhattan | New York, NY 10001 |

## Docker

```bash
docker build -t serp-heatmap .
docker run -p 8000:8000 -e SERPAPI_KEY=your_key -v $(pwd)/data:/app/data serp-heatmap
```

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `SERPAPI_KEY` | (required) | Your SerpAPI API key |
| `DATABASE_URL` | `sqlite:///./data/serp.db` | SQLite database path |
| `HEATMAP_DIR` | `./data/heatmaps` | Directory for PNG heatmap output |

## API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/keywords` | List all keywords |
| POST | `/api/keywords` | Add a keyword |
| DELETE | `/api/keywords/{id}` | Delete a keyword |
| GET | `/api/locations` | List all locations |
| POST | `/api/locations` | Add a location |
| DELETE | `/api/locations/{id}` | Delete a location |
| POST | `/api/run-scan` | Trigger a full scan |
| GET | `/api/results` | Get all results |
| GET | `/api/results/{keyword}` | Get results for one keyword |
| GET | `/heatmap/{keyword}` | Get heatmap PNG |

## Cloud Scheduler (Google Cloud)

```bash
gcloud scheduler jobs create http serp-daily-scan \
  --schedule="0 6 * * *" \
  --uri="https://heatmap.farisapuk.com/api/run-scan" \
  --http-method=POST
```
