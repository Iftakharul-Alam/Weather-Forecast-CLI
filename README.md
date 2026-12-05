# Weather Forecast CLI

A Python 3.10+ command-line weather app using the free Open-Meteo geocoding and forecast endpoints. No third-party Python dependencies or API key required. Internet access is needed for fresh forecasts.

## Run

```bash
python weather_forecast.py "Kuala Lumpur" --mode current
python weather_forecast.py "Dhaka" --mode daily
python weather_forecast.py "London" --mode hourly --hours 24 --unit fahrenheit
python weather_forecast.py "Tokyo" --export forecast.csv
python weather_forecast.py "Tokyo" --offline
python weather_forecast.py --help
```

Without arguments, the program prompts for a city in an interactive terminal.

## Features

- Current conditions, seven-day daily forecasts, and up to 48 hourly entries
- Celsius/Fahrenheit and km/h/mph
- Location lookup via Open-Meteo geocoding
- Offline cache stored at `~/.weather_forecast_cli/cache.json`
- Automatic fallback to cached forecasts on network failure
- CSV/JSON export
- Standard library only

## Important notes

- Offline mode requires a previously cached forecast for the same city and temperature unit.
- Cached forecasts can become stale. The output displays the last refresh timestamp.
- City searches automatically choose the first geocoding result. For ambiguous cities, include country in the search query.
- Weather data from [Open-Meteo](https://open-meteo.com/). Review its API license and usage limits before commercial deployment.
- This tool is informational, not a substitute for official severe-weather warnings.

## GitHub

Suggested repo: `weather-forecast-cli-python`.
