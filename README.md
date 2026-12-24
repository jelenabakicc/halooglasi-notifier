# Halo Oglasi Notifier

Searches for rental apartments that match your criteria and sends new ones to Telegram, so you hear about them while they're still available.

Currently covers [halooglasi.com](https://www.halooglasi.com) and [4zida.rs](https://www.4zida.rs).

## Running it

You need Docker and a Telegram bot (create one with [@BotFather](https://t.me/BotFather)).

```bash
cp .env.example .env   # fill in your values
docker compose up -d --build
```

The first run only saves the apartments that are already listed. After that, you get a message for each new one, and when the price of a saved one drops by 5% or more.

Messages also show how the price per m² compares with similar apartments: same municipality, size within 15%, seen in the last 90 days. If there are fewer than 8 of them, the comparison is left out.

To run it without Docker, install it with `pip install .`, set `DATABASE_URL` along with the Telegram variables, then run `alembic upgrade head` and `python main.py`.

Optional settings:

- `CHECK_INTERVAL` - seconds between checks, default 1800
- `MIN_PRICE_DROP` - smallest price drop to report, in percent, default 5
- `RUN_ONCE=1` - check once and exit, for cron without Docker

## Web page

![List of apartments with filters and a price comparison](docs/web-page.png)

`docker compose up` also starts a page at http://localhost:8000, where you can filter saved apartments, sort them by how good the price is and see how it changed. Without Docker, run `uvicorn --factory halooglasi_notifier.api:create_app`.

The page is plain HTML, CSS and JavaScript on top of a read-only API, with interactive docs at `/docs`:

- `GET /api/listings` - apartments still on the sites, for example `?municipality=Zvezdara&min_area=50&sort=deal`
- `GET /api/listings/{id}` - one apartment with its price history
- `GET /api/municipalities` - municipalities with the number of listings

## Search criteria

Belgrade, up to 550 €, at least 40 m², with a terrace. Halo Oglasi results are also limited to furnished apartments with AC that are ready to move into.

To change this, edit `search_url` in `sources/halo_oglasi.py` and `sources/cetiri_zida.py`. Excluded locations are in `config.py`.

## Project structure

```
main.py              entry point
halooglasi_notifier/
  sources/           one module per website
  storage/           PostgreSQL tables and queries
  notifiers/         sends messages
  service.py         main flow: fetch, filter, notify
  filters.py         excluded locations
  deals.py           compares prices with similar apartments
  models.py          the Listing model
  config.py          settings
  app.py             puts it all together
  api.py             REST API (FastAPI)
  web/               the web page
migrations/          database schema changes (Alembic)
tests/               pytest tests and HTML samples
```

To add another website, create a class in `sources/` and add it to the list in `app.py`.

## Data

Every ad is stored in PostgreSQL with its price, size and location. When a price changes, the new one is added to `price_history`.

## Tests

```bash
pip install -e ".[dev]"
docker compose up -d --wait test-db
export TEST_DATABASE_URL=postgresql://postgres:test@localhost:5434/test
pytest
```

They run on saved HTML samples, so no Telegram bot is needed. Without `TEST_DATABASE_URL` the database tests are skipped.

## Author

Developer: Jelena Bakic
