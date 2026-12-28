# -*- coding: utf-8 -*-
"""
 HikeCraft
 author: georand
 source: https://github.com/georand/hikecraft
 date: 2026
"""

APP_NAME = "HikeCraft"
APP_NAME_LOW = "hikecraft"
APP_VER    = "0.9"
APP_AUTHOR = "georand"

#####################################################################

DEFAULT_CONFIG = {
  'LocalStorage':{
    'dataDir': "",
    'cacheDir': "",
    'recentFile': "",
  },
  'Appearance':{
    'unselectedTrackColor': "#FC7307",
    'selectedTrackColor':   "#236AB9",
    'trackWidth':           3,
    'markerWidth':          10,
  },
  'StartValues':{
    'memorizePosition':        True,
    'center':                  "44.8489, 5.49106", #"45.83267, 6.86518",
    'geometry':                "140, 50, 1500, 960",
    'mapSize':                 "150, 750",
    'zoom':                    13, #15,
    'loadRecentFileAtStartup': False,
    'askSaveOnExit':           True,
  },
  'Map':{
    'mapSource': "otm",
  },
  'Elevation':{
    'demSource': "ed",
    'demAuth':   "",
    },
  'Hiking':{
    'flatspeed': 4.5,
  },
}

#######################################################################

MAP_SOURCES = {
  'otm': {
    'name': "OpenTopoMap",
    'url': r'https://tile.opentopomap.org/{}/{}/{}.png',
    'fileName': '{}_{}_{}_{}.png',
    'minZoom': 1,
    'maxZoom': 17,
    'resolution': 256},
  'osm': {
    'name': "OpenStreetMap",
    'url': r'https://tile.openstreetmap.org/{}/{}/{}.png',
    'fileName': '{}_{}_{}_{}.png',
    'minZoom': 1,
    'maxZoom': 17,
    'resolution': 256},
}

DEM_SOURCES = {
  'ed': {
    'name': "EarthData",
    'url': r'https://data.lpdaac.earthdatacloud.nasa.gov/lp-prod-protected/SRTMGL1.003/{}.SRTMGL1.hgt/{}.SRTMGL1.hgt.zip',
    'fileName': r'{}_{}.SRTMGL1.hgt.zip',
    'registerUrl': "https://urs.earthdata.nasa.gov/users/new",
    'resolution': 3601},
}

CACHE_MAX_SIZE = 100 * 1024 * 1024

# maximum number of tiles in memory before flushing
MAX_MAP_TILES = 500
MAX_DEM_TILES = 10

# download settings
MAX_DOWNLOAD_THREADS = 16
DOWNLOAD_TIMEOUT = (5, 10) # (connect_timeout, read_timeout) in second
DOWNLOAD_CHUNK_SIZE = 4 * 1024 # in bytes

MIN_ELEVATION = -10000
MAX_ELEVATION = 10000

PROFILE_COLORS = ["#4a5282","#171928","#b2b7ef", "#F0F0F0"]

# scroll map when drawing track and the mouse is near border
BORDER_SCROLL = 20

#####################################################################

RESOURCE_DIR = "./res"
EXAMPLE_DIR = "./example"
CONFIG_FILE = APP_NAME_LOW + ".ini"
HELP_FILE = "help.html"
EXAMPLE_FILE = "example.gpx"

###########################################################################

TEXT_ABOUT = """<center><p><b>     HikeCraft     </b></p><p>  souce code available at
<br> <a href='https://github.com/georand'> Georand</a> </p></center>
"""
TEXT_JOIN_TRACK = "Join the two tracks?"
TEXT_DELETE_TRACK = "Delete track?"
TEXT_BAD_CONFIG = r'Bad configuration file.<BR>no entry for "{}"'
TEXT_GOTO = "Enter the longitude, latitude coordinates<BR>in WGS84 decimal degree (ex: 48.85, 2.34)"
TEXT_UNSAVE = "<b>Do you want to save the changes you made?<b>"
TEXT_BOOKLET_TITLE = " Printing booklet to PDF File"
