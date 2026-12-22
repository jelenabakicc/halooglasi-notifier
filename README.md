# Halo Oglasi Notifier

Searches for rental apartments that match your criteria and sends new ones to Telegram, so you hear about them while they're still available.

Currently covers [halooglasi.com](https://www.halooglasi.com) and [4zida.rs](https://www.4zida.rs).

## Running it

You need Python 3.12+ and a Telegram bot (create one with [@BotFather](https://t.me/BotFather)).

```bash
pip install .
export TELEGRAM_BOT_TOKEN=...
export TELEGRAM_CHAT_ID=...
python main.py
```

The first run only saves the apartments that are already listed. After that, you get a message for each new one.

Optional settings:

- `CHECK_INTERVAL` - seconds between checks, default 1800
- `RUN_ONCE=1` - check once and exit, useful for cron
- `SEEN_FILE` - where to keep the ads you've already seen, default `seen_ids.json`

## Search criteria

Belgrade, up to 550 €, at least 40 m², with a terrace. Halo Oglasi results are also limited to furnished apartments with AC that are ready to move into.

To change this, edit `search_url` in `sources/halo_oglasi.py` and `sources/cetiri_zida.py`. Excluded locations are in `config.py`.

## Project structure

```
main.py              entry point
halooglasi_notifier/
  sources/           one module per website
  storage/           remembers seen ads
  notifiers/         sends messages
  service.py         main flow: fetch, filter, notify
  filters.py         excluded locations
  models.py          the Listing model
  config.py          settings
  app.py             puts it all together
tests/               pytest tests and HTML samples
```

To add another website, create a class in `sources/` and add it to the list in `app.py`.

## Tests

```bash
pip install -e ".[dev]"
pytest
```

They run on saved HTML samples, so no internet or Telegram bot is needed.

## Author

Developer: Jelena Bakic
