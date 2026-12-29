![HikeCraft](./res/hikecraft.png)

# HikeCraft

**HikeCraft** helps hikers plan routes by pointing and clicking on a map.

## Features

- Instant display of **elevation** changes along the route
- Automatic hiking **time** estimation using [Tobler's hiking function](https://en.wikipedia.org/wiki/Tobler%27s_hiking_function)
- Import and export route as **GPX**
- Create **PDF booklet** with maps, elevation profiles and timing

## Contents

- [Installation](#installation)
- [Initial Setup](#initial-setup)
- [Navigating the Map](#navigating-the-map)
- [Waypoints and Tracks](#waypoints-and-tracks)
- [GPX Files](#gpx-files)
- [PDF Hike Booklet](#pdf-hike-booklet)
- [Acknowledgements](#acknowledgements)

## Installation

### Windows executable

1. Download [HikeCraft.zip](https://github.com/georand/hikecraft/releases/latest/download/HikeCraft.zip) (all versions are on the [Releases page](https://github.com/georand/hikecraft/releases)).
2. Extract the whole archive.
3. Open the `HikeCraft` folder and run `HikeCraft.exe`.

Keep the `res` and `example` folders next to `HikeCraft.exe`: they contain the help page and the example hike. No Python or uv needed.

### From source

HikeCraft uses [uv](https://docs.astral.sh/uv/) to manage Python and its dependencies. You also need [Git](https://git-scm.com/).

Install uv with pip:

```bash
pip install uv
```

Then run:

```bash
git clone https://github.com/georand/hikecraft.git
cd hikecraft
uv sync --locked
uv run hikecraft
```

`uv sync --locked` installs the exact versions recorded in `uv.lock`.

## Initial Setup

HikeCraft downloads and caches map tiles from [OpenTopoMap](https://opentopomap.org) or [OpenStreetMap](https://www.openstreetmap.org).

Elevation data comes from NASA Earthdata and requires a free, one-time registration. On first launch, a popup asks for your credentials:

![First launch popup](./res/firstTime.png)

1. [Create a NASA Earthdata account](https://urs.earthdata.nasa.gov/users/new).
2. Enter your username and password in the popup.
3. Click **Verify**.
4. Wait about 10 seconds for the green "credentials verified" message.
5. Click **OK**.

> [!NOTE]
> Without credentials, HikeCraft still works, but elevation profiles are flat and time estimates ignore elevation changes. You can add credentials later in **Edit > Settings > Elevation**.

## Navigating the Map

| Action | How |
|---|---|
| Scroll | Drag with the mouse |
| Scroll in small steps | Arrow keys |
| Scroll in large steps | <kbd>Ctrl</kbd> + arrow keys |
| Zoom | Mouse wheel, or right-click > zoom in / zoom out |
| Zoom on the map center | <kbd>+</kbd> / <kbd>-</kbd> |
| Copy coordinates | Left-click the map > **Copy** (copies the map center) |

Copied coordinates can be pasted into other software, such as Google Maps.

## Waypoints and Tracks

### Waypoints

| Action | How |
|---|---|
| Create | Double-click the map |
| Remove | Right-click > **Remove**, or hover and press <kbd>R</kbd> |
| Remove the selected waypoint | <kbd>Delete</kbd> |
| Insert into a track | Right-click the track > **Insert** |

### Drawing Tracks

1. Right-click a waypoint or a track end and select **Extend** (or double-click a track end).
2. Left-click to add each new waypoint.
3. Right-click or press <kbd>Esc</kbd> to finish.

### Editing Tracks

| Action | How |
|---|---|
| Delete | Right-click the track (on the map or in the left panel) > **Delete** |
| Split | Right-click the split point > **Split** |
| Join | While extending a track, left-click the end of another |
| Invert | Right-click the track > **Invert** |

## GPX Files

HikeCraft loads and saves waypoints and tracks in GPX format, compatible with GPS devices and other applications.

## PDF Hike Booklet

Select **File > Export** to create a booklet with each track's map and elevation profile on separate pages.

## Acknowledgements

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).

OpenTopoMap map style © [OpenTopoMap](https://opentopomap.org) ([CC-BY-SA](https://creativecommons.org/licenses/by-sa/3.0/)).

Elevation data courtesy of [NASA Earthdata](https://www.earthdata.nasa.gov).