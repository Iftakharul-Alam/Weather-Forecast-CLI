#!/usr/bin/env python3
"""Weather Forecast CLI: Open-Meteo forecasts, cache and exports."""
import argparse
import csv
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE = Path.home() / '.weather_forecast_cli'
CACHE = BASE / 'cache.json'
GEOCODE = 'https://geocoding-api.open-meteo.com/v1/search'
FORECAST = 'https://api.open-meteo.com/v1/forecast'
CODES = {0:'Clear sky',1:'Mainly clear',2:'Partly cloudy',3:'Overcast',45:'Fog',48:'Depositing rime fog',51:'Light drizzle',53:'Drizzle',55:'Dense drizzle',56:'Freezing drizzle',57:'Dense freezing drizzle',61:'Slight rain',63:'Rain',65:'Heavy rain',66:'Freezing rain',67:'Heavy freezing rain',71:'Slight snow',73:'Snow',75:'Heavy snow',77:'Snow grains',80:'Rain showers',81:'Rain showers',82:'Violent rain showers',85:'Snow showers',86:'Heavy snow showers',95:'Thunderstorm',96:'Thunderstorm with hail',99:'Severe thunderstorm with hail'}


def fetch(url):
    request = urllib.request.Request(url, headers={'User-Agent':'WeatherForecastCLI/1.0'})
    with urllib.request.urlopen(request, timeout=12) as response:
        return json.load(response)


def load_cache():
    try:
        return json.loads(CACHE.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def save_cache(data):
    BASE.mkdir(parents=True, exist_ok=True)
    tmp = CACHE.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, indent=2), encoding='utf-8')
    tmp.replace(CACHE)


def resolve_city(city, offline=False):
    cache = load_cache()
    key = city.strip().casefold()
    if not key:
        raise ValueError('City cannot be empty')
    if offline:
        if key not in cache.get('locations', {}):
            raise ValueError('City not found in offline cache. Search online first.')
        return cache['locations'][key]
    try:
        url = GEOCODE + '?' + urllib.parse.urlencode({'name':city,'count':5,'language':'en','format':'json'})
        locations = fetch(url).get('results', [])
        if not locations:
            raise ValueError(f'No matching location for {city!r}')
        match = locations[0]
        result = {'name':match['name'], 'country':match.get('country',''), 'latitude':match['latitude'], 'longitude':match['longitude'], 'timezone':match.get('timezone','auto')}
        cache.setdefault('locations', {})[key] = result
        save_cache(cache)
        return result
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        if key in cache.get('locations', {}):
            print('Network unavailable; using cached location.', file=sys.stderr)
            return cache['locations'][key]
        raise RuntimeError(f'Could not search city: {exc}') from exc


def get_weather(location, units='celsius', offline=False):
    cache = load_cache()
    key = f"{location['latitude']}:{location['longitude']}:{units}"
    if not offline:
        params = {
            'latitude':location['latitude'], 'longitude':location['longitude'],
            'current':'temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,weather_code,wind_speed_10m',
            'hourly':'temperature_2m,precipitation_probability,wind_speed_10m,weather_code',
            'daily':'weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,precipitation_sum',
            'forecast_days':7, 'timezone':'auto', 'temperature_unit':units,
            'wind_speed_unit':'mph' if units == 'fahrenheit' else 'kmh'
        }
        try:
            result = fetch(FORECAST + '?' + urllib.parse.urlencode(params))
            if 'current' not in result or 'daily' not in result:
                raise ValueError('Unexpected weather API response')
            cache.setdefault('forecasts', {})[key] = {'updated':datetime.now(timezone.utc).isoformat(), 'data':result}
            save_cache(cache)
            return result, False, cache['forecasts'][key]['updated']
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
            print(f'Could not refresh forecast ({exc}); checking cache.', file=sys.stderr)
    entry = cache.get('forecasts', {}).get(key)
    if not entry:
        raise RuntimeError('No cached forecast available. Connect to the internet and retry.')
    return entry['data'], True, entry['updated']


def rows_for(data, mode, hours=12):
    if mode == 'current':
        c = data['current']
        return [{'time':c['time'], 'condition':CODES.get(c.get('weather_code'), 'Unknown'), 'temperature':c.get('temperature_2m'), 'feels_like':c.get('apparent_temperature'), 'humidity_percent':c.get('relative_humidity_2m'), 'wind':c.get('wind_speed_10m'), 'precipitation':c.get('precipitation')}]
    if mode == 'daily':
        d = data['daily']
        return [{'date':date, 'condition':CODES.get(d['weather_code'][i], 'Unknown'), 'low':d['temperature_2m_min'][i], 'high':d['temperature_2m_max'][i], 'rain_probability_percent':d['precipitation_probability_max'][i], 'rain_mm':d['precipitation_sum'][i]} for i,date in enumerate(d['time'])]
    h = data['hourly']
    current_time = data['current']['time'][:13]
    indices = [i for i,t in enumerate(h['time']) if t[:13] >= current_time][:hours]
    return [{'time':h['time'][i], 'condition':CODES.get(h['weather_code'][i], 'Unknown'), 'temperature':h['temperature_2m'][i], 'rain_probability_percent':h['precipitation_probability'][i], 'wind':h['wind_speed_10m'][i]} for i in indices]


def display(rows, mode, unit, wind):
    labels = {'temperature':f'temp({unit})', 'feels_like':f'feels({unit})', 'low':f'low({unit})', 'high':f'high({unit})', 'wind':f'wind({wind})'}
    columns = list(rows[0]) if rows else []
    widths = {k:max(len(labels.get(k,k)), *(len(str(r.get(k,''))) for r in rows)) for k in columns}
    def line(row):
        return '  '.join(str(row.get(k,'')).ljust(widths[k]) for k in columns)
    print('  '.join(labels.get(k,k).ljust(widths[k]) for k in columns))
    print('  '.join('-'*widths[k] for k in columns))
    for row in rows:
        print(line(row))


def run(args):
    location = resolve_city(args.city, args.offline)
    data, cached, updated = get_weather(location, args.unit, args.offline)
    rows = rows_for(data, args.mode, args.hours)
    unit = '°F' if args.unit == 'fahrenheit' else '°C'
    wind = 'mph' if args.unit == 'fahrenheit' else 'km/h'
    print(f"\nWEATHER FORECAST — {location['name']}, {location['country']}")
    print(f"Source: {'CACHED' if cached else 'LIVE'} | Updated: {updated} | Timezone: {data.get('timezone','local')}\n")
    display(rows, args.mode, unit, wind)
    if args.export:
        path = Path(args.export)
        if path.suffix.lower() not in ('.csv','.json'):
            raise ValueError('Export path must end in .csv or .json')
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.suffix.lower() == '.json':
            path.write_text(json.dumps({'location':location, 'mode':args.mode, 'cached':cached, 'updated':updated, 'units':{'temperature':unit,'wind':wind}, 'results':rows}, indent=2), encoding='utf-8')
        else:
            with path.open('w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
        print(f'\nExported: {path.resolve()}')


def main(argv=None):
    parser = argparse.ArgumentParser(description='Weather Forecast CLI powered by Open-Meteo (no API key required)')
    parser.add_argument('city', nargs='?', help='City to search, e.g. "Kuala Lumpur"')
    parser.add_argument('--mode', choices=['current','daily','hourly'], default='daily', help='Forecast view')
    parser.add_argument('--unit', choices=['celsius','fahrenheit'], default='celsius')
    parser.add_argument('--hours', type=int, default=12, help='Hours to show in hourly mode (1–48)')
    parser.add_argument('--offline', action='store_true', help='Use only cached city and forecast data')
    parser.add_argument('--export', help='Export report to .csv or .json')
    args = parser.parse_args(argv)
    if not 1 <= args.hours <= 48:
        parser.error('--hours must be between 1 and 48')
    if not args.city:
        if not sys.stdin.isatty():
            parser.error('city is required in non-interactive mode')
        print('Weather Forecast CLI — enter a city (or Ctrl+C to exit)')
        args.city = input('City: ').strip()
    try:
        run(args)
    except (ValueError, RuntimeError, KeyError, TypeError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
