# Weather data

`tehran_2023_hourly.csv`: hourly weather for 35.8° N, 51.4° E, 2023, from the
NASA POWER hourly API (`scripts/fetch_weather.py`). These data were obtained from
the NASA Langley Research Center POWER Project, funded through the NASA Earth
Science Directorate Applied Science Program.

| Column | Meaning | Unit |
|---|---|---|
| `hour_utc` | start of the hour, UTC; values are means over that hour | |
| `ghi`, `dni`, `dhi` | global horizontal, beam normal and diffuse horizontal irradiance | W/m² |
| `ghi_clear` | global horizontal irradiance under a clear sky | W/m² |
| `temp_c` | air temperature at 2 m | °C |
| `wind_ms` | wind speed at 10 m | m/s |

The irradiance is a satellite product on a 1° grid and the temperature and wind
come from a reanalysis on a grid of about 0.5°. The grid cell's mean elevation is
2,429 m, above most of Tehran, so its air temperature is lower than in the city.
Hourly means also hide short cloud passages and wind gusts.
