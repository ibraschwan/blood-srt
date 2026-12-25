# blood-srt benchmark results

Every tool reads the same SRT file from the page cache and writes its result to a file. Times include process start-up. Every output was parsed by the independent parser in `tests/test_cli.py` and had exactly the expected cues (times and text), or the stats lines had the expected counts. `python stdlib` is `competitors/py_srt.py`: whole file in memory, regex parsing (pysubs2 isn't installed). ffmpeg does the shift with `-itsoffset`; it has no stats mode. Peak RSS shows whether memory grows with the input.


## Environment

- **date_utc**: 2026-12-25T09:49:48Z
- **load_average_1_5_15min**: 16.57 12.70 10.38
- **os**: Darwin 27.0.0 arm64
- **python**: 3.9.6
- **blood**: blood 0.0.22 (#609f4152, store vintage #97d9c993)
- **cpu**: Apple M5
- **cores**: 10
- **ram_bytes**: 34359738368
- **ffmpeg**: ffmpeg version 9.0.2 Copyright (c) 2000-2026 the FFmpeg developers

## Results


#### shift +1.5 s, 10,000 cues (0.7 MB)

| tool | median wall | min–max wall | median CPU | peak RSS | vs fastest | status |
|---|---:|---:|---:|---:|---:|---|
| blood-srt | 5.5 ms | 5.2 ms–7.3 ms | 4.1 ms | 3.2 MB | 1.00× | ok |
| python stdlib | 49.1 ms | 48.2 ms–62.3 ms | 46.1 ms | 16.8 MB | 8.86× | ok |
| ffmpeg -itsoffset | 84.9 ms | 79.9 ms–92.1 ms | 151.1 ms | 17.5 MB | 15.32× | ok |

#### SRT to WebVTT, 10,000 cues (0.7 MB)

| tool | median wall | min–max wall | median CPU | peak RSS | vs fastest | status |
|---|---:|---:|---:|---:|---:|---|
| blood-srt | 5.6 ms | 5.0 ms–6.8 ms | 4.1 ms | 3.2 MB | 1.00× | ok |
| python stdlib | 49.3 ms | 47.2 ms–52.6 ms | 46.0 ms | 17.1 MB | 8.84× | ok |
| ffmpeg | 86.4 ms | 80.2 ms–91.6 ms | 154.9 ms | 17.5 MB | 15.49× | ok |

#### stats, 10,000 cues (0.7 MB)

| tool | median wall | min–max wall | median CPU | peak RSS | vs fastest | status |
|---|---:|---:|---:|---:|---:|---|
| blood-srt | 5.8 ms | 5.2 ms–7.2 ms | 4.4 ms | 2.6 MB | 1.00× | ok |
| python stdlib | 45.7 ms | 45.0 ms–49.2 ms | 42.5 ms | 15.3 MB | 7.91× | ok |

#### shift +1.5 s, 100,000 cues (7.1 MB)

| tool | median wall | min–max wall | median CPU | peak RSS | vs fastest | status |
|---|---:|---:|---:|---:|---:|---|
| blood-srt | 24.5 ms | 23.3 ms–26.2 ms | 22.3 ms | 3.9 MB | 1.00× | ok |
| python stdlib | 341.0 ms | 318.2 ms–364.6 ms | 328.1 ms | 74.5 MB | 13.94× | ok |
| ffmpeg -itsoffset | 648.9 ms | 606.5 ms–742.9 ms | 1.38 s | 45.2 MB | 26.54× | ok |

#### SRT to WebVTT, 100,000 cues (7.1 MB)

| tool | median wall | min–max wall | median CPU | peak RSS | vs fastest | status |
|---|---:|---:|---:|---:|---:|---|
| blood-srt | 29.9 ms | 25.1 ms–53.6 ms | 25.9 ms | 3.9 MB | 1.00× | ok |
| python stdlib | 467.7 ms | 369.3 ms–659.1 ms | 411.5 ms | 73.7 MB | 15.63× | ok |
| ffmpeg | 1.01 s | 713.5 ms–2.37 s | 1.67 s | 45.2 MB | 33.91× | ok |

#### stats, 100,000 cues (7.1 MB)

| tool | median wall | min–max wall | median CPU | peak RSS | vs fastest | status |
|---|---:|---:|---:|---:|---:|---|
| blood-srt | 25.9 ms | 22.8 ms–27.1 ms | 23.3 ms | 2.9 MB | 1.00× | ok |
| python stdlib | 310.2 ms | 285.6 ms–361.1 ms | 299.4 ms | 67.1 MB | 11.98× | ok |

#### shift +1.5 s, 1,000,000 cues (73.9 MB)

| tool | median wall | min–max wall | median CPU | peak RSS | vs fastest | status |
|---|---:|---:|---:|---:|---:|---|
| blood-srt | 252.7 ms | 226.7 ms–412.6 ms | 232.8 ms | 3.9 MB | 1.00× | ok |
| python stdlib | 3.59 s | 3.27 s–3.79 s | 3.38 s | 702.1 MB | 14.20× | ok |
| ffmpeg -itsoffset | 9.29 s | 7.98 s–9.86 s | 15.21 s | 323.8 MB | 36.76× | ok |

#### SRT to WebVTT, 1,000,000 cues (73.9 MB)

| tool | median wall | min–max wall | median CPU | peak RSS | vs fastest | status |
|---|---:|---:|---:|---:|---:|---|
| blood-srt | 242.4 ms | 214.8 ms–346.7 ms | 222.0 ms | 3.9 MB | 1.00× | ok |
| python stdlib | 3.48 s | 3.18 s–5.22 s | 3.32 s | 685.3 MB | 14.34× | ok |
| ffmpeg | 9.69 s | 8.17 s–26.83 s | 16.39 s | 323.7 MB | 39.98× | ok |

#### stats, 1,000,000 cues (73.9 MB)

| tool | median wall | min–max wall | median CPU | peak RSS | vs fastest | status |
|---|---:|---:|---:|---:|---:|---|
| blood-srt | 232.2 ms | 215.3 ms–240.5 ms | 217.8 ms | 2.9 MB | 1.00× | ok |
| python stdlib | 3.17 s | 3.09 s–3.64 s | 2.92 s | 619.5 MB | 13.64× | ok |
