# -*- coding: utf-8 -*-
"""
 HikeCraft
 Copyright (c) 2026 georand
 SPDX-License-Identifier: MIT
 source: https://github.com/georand/hikecraft
"""

APP_NAME = "HikeCraft"
APP_NAME_LOW = "hikecraft"
APP_VER    = "1.0"
APP_AUTHOR = "georand"

#####################################################################

DEFAULT_CONFIG = {
  'LocalStorage':{
    'cacheDir': "",
    'recentFile': "./example/example.gpx", # opened at the first start
    'recentTrack': 3, # position in the list, 0: no selection, "": unknown
  },
  'Appearance':{
    'unselectedTrackColor': "#FC7307",
    'selectedTrackColor':   "#236AB9",
    'trackWidth':           3,
    'markerWidth':          6,
  },

  'StartValues':{
    'memorizePosition':        True,
    'center':                  "45.83267, 6.86518",
    'geometry':                "50, 50, 1270, 950",
    'mapSize':                 "1000, 700",
    'zoom':                    13, #15,
    'askSaveOnExit':           True,
    'openLastFileOnStart':     True,
  },
  'Map':{
    'mapSource': "otm",
  },
  'Elevation':{
    'demSource': "cop",
    'earthdataAuth': "", # NASA Earthdata account, for SRTM
    },
  'Hiking':{
    'flatspeed': 4.5,
  },
}

#######################################################################

# attribution: credits of the source, displayed on the map and in the booklet
# (the complete credits are in the README and in the help)

MAP_SOURCES = {
  'otm': {
    'name': "OpenTopoMap",
    'attribution': "Map data: © OpenStreetMap | Map style: © OpenTopoMap",
    'elevation': "SRTM (NASA Earthdata)", # source of the relief on the map
    'url': r'https://tile.opentopomap.org/{}/{}/{}.png',
    'fileName': '{}_{}_{}_{}.png',
    'minZoom': 1,
    'maxZoom': 17,
    'resolution': 256},
  'osm': {
    'name': "OpenStreetMap",
    'attribution': "Map data: © OpenStreetMap",
    'elevation': None, # no relief on the map
    'url': r'https://tile.openstreetmap.org/{}/{}/{}.png',
    'fileName': '{}_{}_{}_{}.png',
    'minZoom': 1,
    'maxZoom': 17,
    'resolution': 256},
}

DEM_SOURCES = {
  # 1st source: used when the one in the config file is unknown
  'cop': {
    'name': "Copernicus", # prefix of the files in the cache
    'label': "Copernicus GLO-30",
    'description': "No account needed.",
    'attribution': "Copernicus (© DLR, © Airbus)",
    # {}: tile name, e.g. N45_00_E006_00
    'url': r'https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_{}_DEM/Copernicus_DSM_COG_10_{}_DEM.tif',
    'fileName': r'{}_{}.tif',
    'registerUrl': None, # no account needed
    'resolution': 3600}, # rows, with fewer columns above 50° of latitude
  'ed': {
    'name': "EarthData",
    'label': "NASA Earthdata SRTM",
    'description': "Requires a free NASA Earthdata account.",
    'attribution': "SRTM (NASA Earthdata)",
    'url': r'https://data.lpdaac.earthdatacloud.nasa.gov/lp-prod-protected/SRTMGL1.003/{}.SRTMGL1.hgt/{}.SRTMGL1.hgt.zip',
    'fileName': r'{}_{}.SRTMGL1.hgt.zip',
    'registerUrl': "https://urs.earthdata.nasa.gov/users/new",
    'resolution': 3601},
}

CACHE_MAX_SIZE = 1000 # disk cache size in MB (a Copernicus tile: about 40 MB)

# maximum number of tiles in memory before flushing
MAX_MAP_TILES = 500
MAX_DEM_TILES = 10 # about 26 MB each

# download settings
MAX_DOWNLOAD_THREADS = 16
DOWNLOAD_TIMEOUT = (5, 10) # (connect_timeout, read_timeout) in second
DOWNLOAD_CHUNK_SIZE = 4 * 1024 # in bytes
PERMANENT_ERRORS = (401, 403, 404) # HTTP errors, no automatic retry
RETRY_DELAYS = (2, 4, 8) # delays before the automatic retries in second
RETRY_COOLDOWN = 60 # delay in second before a new request, after the last retry

MIN_ELEVATION = -10000
MAX_ELEVATION = 10000

PROFILE_COLORS = ["#4a5282","#171928","#b2b7ef", "#F0F0F0"]

# scroll map when drawing track and the mouse is near border
BORDER_SCROLL = 20

# maximum automatic width of the track list: 1/5 of the window width
TREE_MAX_WIDTH = 1/5

# minimum space between the last time mark of the profile and the total time
TIME_MARK_SPACE = 5 # in characters

# delay between two updates of the download messages in the status bar
STATUS_REFRESH = 1000 # in ms
STATUS_ERROR_COLOR = "#D06000" # readable on light and dark backgrounds

#####################################################################

RESOURCE_DIR = "./res"
CONFIG_FILE = APP_NAME_LOW + ".ini"
HELP_FILE = "help.html"

###########################################################################

TEXT_ABOUT = f"""<center><p><b>     {APP_NAME} {APP_VER}     </b></p>
<p>© 2026 {APP_AUTHOR}, MIT License</p><p>  Source code available at
<br> <a href='https://github.com/georand/hikecraft'>https://github.com/georand/hikecraft</a> </p></center>
"""
TEXT_JOIN_TRACK = "Join the two tracks?"
TEXT_DELETE_TRACK = "Delete track?"
TEXT_RENAME = "Enter the new name"
TEXT_BAD_CONFIG = r'Bad configuration file.<BR>no entry for "{}"'
TEXT_GOTO = "Enter the longitude, latitude coordinates<BR>in WGS84 decimal degree (ex: 48.85, 2.34)"
TEXT_BAD_FILE = '"{}"<BR>is not a valid GPX file.'
TEXT_NO_HELP = """The help file is not available.<BR>Please visit the project page:<BR>
<a href='https://github.com/georand/hikecraft'>https://github.com/georand/hikecraft</a>"""
TEXT_UNSAVE = "<b>Do you want to save the changes you made?<b>"
TEXT_BOOKLET_TITLE = " Printing booklet to PDF File"
TEXT_BOOKLET_SUMMARY = "Estimates"
TEXT_BOOKLET_START = "Start"
TEXT_BOOKLET_FINISH = "Finish"
TEXT_BOOKLET_START_FINISH = "Start / Finish" # same place
TEXT_BOOKLET_FOOTER = (f"Made with {APP_NAME} © 2026 {APP_AUTHOR} | "
  "<a href='https://github.com/georand/hikecraft'>https://github.com/georand/hikecraft</a>")

# status bar, left: mouse position
TEXT_STATUS_LATLON = "{:.5f}, {:.5f}"
TEXT_STATUS_LATLON_TIP = "Coordinates of the mouse position"
TEXT_STATUS_ELEVATION = "▲ {}m"
TEXT_STATUS_NO_ELEVATION = "▲ -"
TEXT_STATUS_ELEVATION_TIP = ("Elevation at the mouse position.\n"
                             "Zoom in to get it in a new area")
TEXT_STATUS_ZOOM = "Zoom {}"
TEXT_STATUS_ZOOM_TIP = "Zoom level of the map"
# status bar, right: downloads
TEXT_STATUS_DOWNLOADING = "Downloading: {}"
TEXT_STATUS_DOWNLOADING_ELEVATIONS = "elevations ({})"
TEXT_STATUS_DOWNLOADING_MAPS = "maps ({})"
TEXT_STATUS_NO_LOGIN = "NASA login missing, click to enter it"
TEXT_STATUS_BAD_LOGIN = "NASA login refused, click to change it"
TEXT_STATUS_UNREACHABLE = "Server unreachable, F5 to retry"
TEXT_STATUS_NO_DATA = "No elevation data for some points"
TEXT_STATUS_MISSING = "Some maps or elevations are missing, F5 to retry"
# status bar, right: sources
TEXT_STATUS_MAP_SOURCE = "Map: {}"
TEXT_STATUS_MAP_SOURCE_TIP = "Map source, click to change it"
TEXT_STATUS_DEM_SOURCE = "Elevation: {}"
TEXT_STATUS_DEM_SOURCE_TIP = "Elevation source, click to change it"
