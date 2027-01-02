# HikeCraft

[![Latest release](https://img.shields.io/github/v/release/georand/hikecraft)](https://github.com/georand/hikecraft/releases/latest)
![Python 3.14+](https://img.shields.io/badge/python-3.14%2B-blue)

A desktop app to plan hikes: click your route on a topographic map, see its elevation profile and walking time, and print it as a PDF booklet.

![HikeCraft main window and PDF booklet](./res/hikecraft.png)

**[Download for Windows](https://github.com/georand/hikecraft/releases/latest/download/HikeCraft.zip)** · [Run from source](#run-from-source) · [Sample PDF booklet](./example/example.pdf)

## Features

- **Route drawing:** create, extend, split, join and invert tracks directly on the map.
- **Elevation profile:** it updates as you draw.
- **Walking time:** estimated with [Tobler's hiking function](https://en.wikipedia.org/wiki/Tobler%27s_hiking_function) and adjustable to your own pace.
- **PDF booklet:** one page per track, with its map, profile, distance, ascent and time.
- **GPX import and export:** exchange tracks and points with GPS devices and other apps.
- **Two map sources:** OpenTopoMap and OpenStreetMap, cached on your computer.
- **Two elevation sources:** Copernicus and NASA Earthdata, also cached on your computer.

## Installation

### Windows

1. Download [HikeCraft.zip](https://github.com/georand/hikecraft/releases/latest/download/HikeCraft.zip) and extract the whole archive.
2. Open the `HikeCraft` folder and run `HikeCraft.exe`.

Keep `HikeCraft.exe` in this folder, with the files that come with it. There is nothing else to install.

### Run from source

You need [Git](https://git-scm.com/) and [uv](https://docs.astral.sh/uv/getting-started/installation/), which installs Python and the dependencies for you.

```bash
git clone https://github.com/georand/hikecraft.git
cd hikecraft
uv run hikecraft
```

To open a file at startup: `uv run hikecraft my_hike.gpx`

## Quick start

At first launch, HikeCraft opens an example with several tracks and points, so you can explore the app right away. To start from scratch, choose **File > New**. Then:

1. **Create a starting point:** double-click the map.
2. **Draw the route:** double-click that point, then click to add each new one. Press <kbd>Esc</kbd> to finish.
3. **Read the profile** below the map. Click it to find a place on the map.
4. **Save** the hike as GPX with <kbd>Ctrl</kbd>+<kbd>S</kbd>, or export the PDF booklet with <kbd>Ctrl</kbd>+<kbd>E</kbd>.

## User guide

- [Map navigation](#map-navigation)
- [Points and tracks](#points-and-tracks)
- [Track and point sidebar](#track-and-point-sidebar)
- [Profile view](#profile-view)
- [PDF booklet](#pdf-booklet)
- [Settings](#settings)
- [Troubleshooting](#troubleshooting)

### Map navigation

| Action | How |
|---|---|
| Move the map | Drag it, or use the arrow keys (<kbd>Ctrl</kbd> + arrows for larger steps) |
| Zoom | Mouse wheel, or <kbd>+</kbd> / <kbd>-</kbd> |
| Show the name of a point or track | Hold the mouse over it |
| Go to coordinates | <kbd>Ctrl</kbd>+<kbd>G</kbd> |
| Copy the coordinates of the map center | <kbd>Ctrl</kbd>+<kbd>C</kbd> |
| Reload missing map tiles and elevations | <kbd>F5</kbd> |

### Points and tracks

| Action | How |
|---|---|
| Create a point | Double-click the map |
| Extend a track | Double-click one of its ends, then click to add points. Right-click or press <kbd>Esc</kbd> to finish |
| Join two tracks | While extending a track, click the end of the other one |
| Insert a point | Right-click the track > **Insert point** |
| Remove the selected point | <kbd>Delete</kbd> |
| Split a track | Right-click a point of the track > **Split track** |
| Reverse a track | Right-click the track > **Invert track** |
| Rename a track or a single point | Right-click it > **Rename track** or **Rename point** |
| Delete a track | Right-click the track > **Delete track** |

### Track and point sidebar

The sidebar on the left lists all your tracks and single points. Use it to find, rename and reorder them.

| Action | How |
|---|---|
| Show an item on the map | Click it |
| Rename an item | Double-click its name |
| Reorder the items | Drag an item up or down. The pages of the PDF booklet follow the order of the tracks |
| Save, delete or export a single track | Right-click it |
| Delete a single point | Right-click it |

### Profile view

The panel below the map describes the selected track:

- **Left, the whole track:** total distance, ascent, descent, estimated time and flat speed.
- **Center, the profile:** distances below the curve, times above it, and the total time at the top right.
- **Right, the selected point:** coordinates, elevation, and the distance and time from the start.

Click the profile to select the nearest point and show it on the map. The <kbd>←</kbd> and <kbd>→</kbd> keys then move from one point to the next.

To match your pace, change **Flat speed** on the left: use its arrows, or type a value and press <kbd>Enter</kbd>. The times of all the tracks are recalculated.

### PDF booklet

**File > Export as PDF Booklet** creates a booklet with one page per track. You can also right-click **Tracks** in the sidebar > **Export All as PDF**, or a single track > **Export Item as PDF**.

<img src="./res/booklet.png" alt="Page of a PDF booklet with map, summary and elevation profile" width="500">

### Settings

Open them with <kbd>Ctrl</kbd>+<kbd>T</kbd>.

| Page | What you can change |
|---|---|
| LocalStorage | Reopening the last file at startup, and clearing the cache |
| Appearance | Track colors, and track and point widths |
| StartValues | Map position and zoom at startup, and the reminder to save on exit |
| Map | Map source: OpenTopoMap or OpenStreetMap |
| Elevation | Elevation source: Copernicus or NASA Earthdata, and the NASA Earthdata account |
| Hiking | Walking speed on flat ground |

#### Elevation data

Choose between two elevation sources on the **Elevation** page:

- **Copernicus GLO-30** (default): no account needed.
- **NASA Earthdata SRTM**: requires a free [NASA Earthdata account](https://urs.earthdata.nasa.gov/users/new).

### Troubleshooting

If parts of the map or the elevations are missing, check your internet connection, then press <kbd>F5</kbd>.

#### NASA Earthdata

These problems only concern the **NASA Earthdata SRTM** elevation source.

| Problem | What to do |
|---|---|
| The elevations are still missing | Check your account with **Verify** in **Edit > Settings > Elevation**, then press <kbd>F5</kbd> |
| Verify shows "Wrong credentials" | Check the username and the password by signing in on the [NASA Earthdata site](https://urs.earthdata.nasa.gov) |
| Verify shows "Server unreachable" or "Unable to verify" | Your credentials may be correct. Check your connection and try again later |

## Contributing

Bug reports and ideas are welcome in the [issues](https://github.com/georand/hikecraft/issues). For a bug, please include your system, the HikeCraft version (**Help > About**) and, if possible, the GPX file.

HikeCraft is written in Python with [PySide6](https://doc.qt.io/qtforpython-6/). To build the Windows version:

```bash
uv run pyinstaller hikecraft.spec
```

This creates the `dist/HikeCraft` folder, ready to use, and `dist/HikeCraft.zip`, ready to share. Add `--clean` after `pyinstaller` to rebuild everything from scratch.

## Credits

- Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)
- Map style © [OpenTopoMap](https://opentopomap.org) ([CC-BY-SA](https://creativecommons.org/licenses/by-sa/3.0/))
- Copernicus elevation data: produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved. The organisations in charge of the Copernicus programme by law or by delegation do not incur any liability for any use of the Copernicus WorldDEM-30. ([License](https://dataspace.copernicus.eu/sites/default/files/media/files/2025-06/copernicus_contributing_mission_data_access_v2_cop_dem_licenses.pdf))
- SRTM elevation data courtesy of [NASA Earthdata](https://www.earthdata.nasa.gov)

## License

HikeCraft is released under the [MIT License](./LICENSE). The map and elevation data keep their own licenses, listed above.
