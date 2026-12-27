# -*- coding: utf-8 -*-
"""
 HikeCraft
 author: georand
 source: https://github.com/georand/hikecraft
 date: 2026
"""

import numpy as np

from utils import common
from settings import *

RADIUS_EQUATOR = 6378137 # radius in meter of the earth at equator
RADIUS_POLE    = 6356752 # radius in meter of the earth at poles

def getMapTileIdFromlatLon(latLon, zoom):
  """
  Compute the OSM tile ID containing the given coordinates

  Args:
      latlon (list): Coordinates [lat, lon]
      zoom (int): Zoom level for tile calculation

  Returns:
      tuple: OSM tile coordinates (tile_X, tile_Y, zoom_level)
  """
  lat = latLon[0]
  lon = latLon[1]
  lat_rad = np.radians(lat)
  n = 2.0 ** zoom
  x = int((lon + 180.0) / 360.0 * n)
  y = int((1.0 - np.arcsinh(np.tan(lat_rad)) / np.pi) / 2.0 * n)

  return (x,y,zoom)

def getLatLonFromMapTileId(tileID):
  """
  Compute the geographical coordinates of an OSM tile

  Args:
      tileID (tuple): OSM tile coordinates (x, y, zoom)

  Returns:
      list: [lat, lon] of the upper left corner of the tile
  """
  n = 2.0 ** tileID[2]
  lon_deg = tileID[0] / n * 360.0 - 180.0
  lat_rad = np.arctan(np.sinh(np.pi * (1 - 2 * tileID[1] / n)))
  lat_deg = lat_rad * 180.0 / np.pi
  return [float(lat_deg), float(lon_deg)]

def latLonBoxToZoom(latLonBox, pixelBox, tileDim, zoomLimits):
  """
  Compute the maximum OSM tile zoom level to display
  a bounding box in a pixel area.

  See https://wiki.openstreetmap.org/wiki/Zoom_levels

  Args:
      latLonBox (list): Geographical bounding box
                        [[lat0, lon0], [lat1, lon1]]
      pixelBox (list): Width and height of the display area
                       [width, height]
      tileDim (int): Size of the square OSM map tile
      zoomLimits (list): Minimum and maximum zoom levels
                         [minZoom, maxZoom]

  Returns:
      int: Optimal OSM zoom level
  """
  N = min(pixelBox) / tileDim

  a = np.abs(  np.arcsinh(np.tan(np.radians(latLonBox[0][0])))
             - np.arcsinh(np.tan(np.radians(latLonBox[1][0]))) )
  if a != 0.:
    # in radian
    zLat = np.log(N*np.pi/a) / np.log(2) +1
  else:
    zLat = zoomLimits[1]

  b = np.abs(latLonBox[1][1] - latLonBox[0][1])
  if b != 0:
    # in degree
    zLon = np.log(N*360/b) / np.log(2) + 1
  else:
    zLon = zoomLimits[1]

  return int(max(min(float(zLat), float(zLon), zoomLimits[1]), zoomLimits[0]))

def getMapScale(latLon, zoom, tileDim):
  """
  Compute the scale of the map at a given position and for a given zoom

  https://wiki.openstreetmap.org/wiki/Slippy_map_tilenames#Resolution_and_Scale

  Args:
      LatLon (list): Latitude and longitude coordinates [lat, lon]
      zoom (int): Zoom level of the map
      tileDim (int): Size of the square OSM map tile

  Returns:
      tuple: A tuple containing (meter/pixel, lat/pixel, lon/pixel)
  """
  # meters per pixel at equator for  zoom 0
  base = RADIUS_EQUATOR * 2 * np.pi / tileDim

  meterPerPixel = base * np.cos(np.radians(latLon[0])) / (2**zoom)

  tile = getMapTileIdFromlatLon(latLon, zoom)
  TL = getLatLonFromMapTileId(tile)
  BR = getLatLonFromMapTileId((tile[0]+1, tile[1]+1, zoom))

  latPerPixel = (TL[0]-BR[0]) / tileDim
  lonPerPixel = (BR[1]-TL[1]) / tileDim

  return {'meterPerPixel':float(meterPerPixel),
          'latPerPixel':float(latPerPixel),
          'lonPerPixel':float(lonPerPixel)}

def getHikingTime(distance, deltaElevation, flatSpeed):
  """
  Estimate hiking time of a route using Tobler model

  See https://en.wikipedia.org/wiki/Tobler%27s_hiking_function

  Args:
      distance (float): Total route distance in meters
      deltaElevation (float): Total elevation change in meters
      flatSpeed (float): Hiker's speed on flat terrain in meters per hour

  Returns:
      float: Estimated hiking time in decimal hours
  """
  if abs(distance) < 0.001:
    return 0
  # speed ratio to be applied to the default flat speed for tobler method (5km/h)
  slope = deltaElevation / distance # tan(angle)
  slope = max(min(slope, 1), -1) # absolute slope capped at 45°
  speed = (6*np.exp(-3.5*np.abs(slope+0.05))) # km/h
  ratio = flatSpeed/5. # 5km/h is the flat speed used for computation
  hours = distance/(1000*speed*ratio) #km/h
  return float(hours)

def getDistance(latLonA, latLonB, elevA=0, elevB=0, earthRadius = None):
  """
  Compute distance between two points using the haversine formula

  See https://www.movable-type.co.uk/scripts/latlong.html

  Args:
      point1 (list): First point coordinates [lon, lat]
                     in WGS84 signed decimal degrees
      point2 (list): Second point coordinates [lon, lat]
                     in WGS84 signed decimal degrees

  Returns:
      float: Distance between the points in meters
  """
  latA = np.radians(latLonA[0])
  latB = np.radians(latLonB[0])
  lonA = np.radians(latLonA[1])
  lonB = np.radians(latLonB[1])
  dlon = lonB - lonA
  dlat = latB - latA
  altitude = (elevA+elevB)/2

  a = ( np.sin(dlat/2) * np.sin(dlat/2)
        + np.cos(latA) * np.cos(latB) * np.sin(dlon/2) * np.sin(dlon/2) )
  c = 2 * np.arctan2(np.sqrt(a), np.sqrt(1-a));

  if not earthRadius:
    earthRadius = getEarthRadius((latLonA[0]+latLonB[0]) / 2)
  d = (earthRadius + altitude) * c;

  return float(d)

def getEarthRadius(lat):
  """
  Compute the earth radius at sea level for the given latitude

  See: https://rechneronline.de/earth-radius/

  Args:
      latitude (float): Latitude in decimal degrees

  Returns:
      float: Earth radius at sea level for the specified latitude in meters
  """
  lat = np.radians(lat)
  r =  ( ( (RADIUS_POLE**2*np.cos(lat))**2
           + (RADIUS_EQUATOR**2*np.sin(lat))**2 )
         / ( (RADIUS_POLE*np.cos(lat))**2
             + (RADIUS_EQUATOR*np.sin(lat))**2 ) )
  r = np.sqrt(r)
  return r
