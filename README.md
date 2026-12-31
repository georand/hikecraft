# HikeCraft

[![Latest release](https://img.shields.io/github/v/release/georand/hikecraft)](https://github.com/georand/hikecraft/releases/latest)
![Python 3.14+](https://img.shields.io/badge/python-3.14%2B-blue)

A desktop app to plan hikes: click your route on a topographic map, see its elevation profile and walking time, and print it as a PDF booklet.

![HikeCraft main window and PDF booklet](./res/hikecraft.png)

**[Download for Windows](https://github.com/georand/hikecraft/releases/latest/download/HikeCraft.zip)** · [Run from source](#run-from-source) · [Sample PDF booklet](./example/example.pdf)

## Features

- **Route drawing:** create, extend, split, join and invert tracks directly on the map.
- **Elevation profile:** it updates as you draw, using NASA elevation data.
- **Walking time:** estimated with [Tobler's hiking function](https://en.wikipedia.org/wiki/Tobler%27s_hiking_function) and adjustable to your own pace.
- **PDF booklet:** one page per track, with its map, profile, distance, ascent and time.
- **GPX import and export:** exchange tracks and waypoints with GPS devices and other apps.
- **Two map sources:** OpenTopoMap and OpenStreetMap, cached on your computer.

## Installation

### Windows

1. Download [HikeCraft.zip](https://github.com/georand/hikecraft/releases/latest/download/HikeCraft.zip) and extract the whole archive.
2. Open the `HikeCraft` folder and run `HikeCraft.exe`.

Keep the `res` and `example` folders next to `HikeCraft.exe`. There is nothing else to install.

### Run from source

You need [Git](https://git-scm.com/) and [uv](https://docs.astral.sh/uv/getting-started/installation/), which installs Python and the dependencies for you.

```bash
git clone https://github.com/georand/hikecraft.git
cd hikecraft
uv run hikecraft
```

To open a file at startup: `uv run hikecraft my_hike.gpx`

## Quick start

1. **Set up elevation data.** On first launch, HikeCraft asks for a [NASA Earthdata account](https://urs.earthdata.nasa.gov/users/new), which is free. Enter your username and password, then click **Verify**.
2. **Create a starting point:** double-click the map.
3. **Draw the route:** double-click the point, then click to add each waypoint. Press <kbd>Esc</kbd> to finish.
4. **Read the profile** below the map. Click it to find a place on the map.
5. **Save** the hike as GPX with <kbd>Ctrl</kbd>+<kbd>S</kbd>, or export the PDF booklet with <kbd>Ctrl</kbd>+<kbd>E</kbd>.

> [!NOTE]
> You can skip the NASA account and add it later in **Edit > Settings > Elevation**. Until then, HikeCraft can't download elevation data, so the times of the routes you draw ignore climbs and descents.

> [!WARNING]
> The NASA password is stored on your computer without encryption. Use one that you don't use anywhere else.

## User guide

<details>
<summary><b>Map navigation</b></summary>

| Action | How |
|---|---|
| Move the map | Drag it, or use the arrow keys (<kbd>Ctrl</kbd> + arrows for larger steps) |
| Zoom | Mouse wheel, or <kbd>+</kbd> / <kbd>-</kbd> |
| Go to coordinates | <kbd>Ctrl</kbd>+<kbd>G</kbd> |
| Copy the coordinates of the map center | <kbd>Ctrl</kbd>+<kbd>C</kbd> |
| Reload missing map tiles and elevations | <kbd>F5</kbd> |

</details>

<details>
<summary><b>Waypoints and tracks</b></summary>

| Action | How |
|---|---|
| Create a waypoint | Double-click the map |
| Extend a track | Double-click one of its ends, then click to add waypoints. Right-click or press <kbd>Esc</kbd> to finish |
| Join two tracks | While extending a track, click the end of the other one |
| Insert a waypoint | Right-click the track > **Insert point** |
| Remove the selected waypoint | <kbd>Delete</kbd> |
| Split a track | Right-click a waypoint of the track > **Split track** |
| Reverse a track | Right-click the track > **Invert track** |
| Delete a track | Right-click the track > **Delete track** |

</details>

<details>
<summary><b>Profile view</b></summary>

The panel below the map describes the selected track:

- **Left, the whole track:** total distance, ascent, descent, estimated time and flat speed.
- **Center, the profile:** distances below the curve, times above it, and the total time at the top right.
- **Right, the selected waypoint:** coordinates, elevation, and the distance and time from the start.

Click the profile to select the nearest waypoint and show it on the map. The <kbd>←</kbd> and <kbd>→</kbd> keys then move from one waypoint to the next.

To match your pace, change **Flat speed** on the left and press <kbd>Enter</kbd>. The times of all the tracks are recalculated.

</details>

<details>
<summary><b>PDF booklet</b></summary>

**File > Export as PDF** creates a booklet with one page per track:

<img src="./res/booklet.png" alt="Page of a PDF booklet with map, summary and elevation profile" width="500">

</details>

## Contributing

Bug reports and ideas are welcome in the [issues](https://github.com/georand/hikecraft/issues). For a bug, please include your system, the HikeCraft version (**Help > About**) and, if possible, the GPX file.

HikeCraft is written in Python with [PySide6](https://doc.qt.io/qtforpython-6/). To build the Windows executable:

```bash
uv run pyinstaller --clean --noconfirm hikecraft.spec
```

The result is `dist/HikeCraft.exe`. Copy the `res` and `example` folders next to it.

## Credits

- Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)
- Map style © [OpenTopoMap](https://opentopomap.org) ([CC-BY-SA](https://creativecommons.org/licenses/by-sa/3.0/))
- Elevation data courtesy of [NASA Earthdata](https://www.earthdata.nasa.gov)

## License

HikeCraft is released under the [MIT License](./LICENSE). The map and elevation data keep their own licenses, listed above.
