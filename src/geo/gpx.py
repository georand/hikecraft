# -*- coding: utf-8 -*-
"""
 HikeCraft
 Copyright (c) 2026 georand
 SPDX-License-Identifier: MIT
 source: https://github.com/georand/hikecraft
"""

from datetime import datetime, timedelta
import xml.etree.ElementTree as ET
from os.path import exists as ospath_exists
import os

from utils import common
from settings import *

GPX_NS = 'http://www.topografix.com/GPX/1/1'
# namespace of the HikeCraft specific data (GPX <extensions> content)
EXT_NS = 'https://github.com/georand/hikecraft'

ET.register_namespace('', GPX_NS)
ET.register_namespace(APP_NAME_LOW, EXT_NS)

# GPX times need a date!
START_TIME = datetime(2000, 1, 1)

def readGPX(filePath):
  wayPoints = []
  tracks = []

  try:
    if not ospath_exists(filePath):
      raise Exception()
    tree = ET.ElementTree(file=filePath)
    root = tree.getroot()

    for i, child in enumerate(root):
      if 'wpt' in child.tag :
        # GPX waypoint tag
        pt=readDataElement(child)
        wayPoints.append(pt)
      elif 'trk' in child.tag or 'rte' in child.tag:
        # GPX trackpoint tag
        name = 'trk'+str(i)
        for data in child:
          if 'name' in data.tag :
            name = data.text
        tracks.append({'name':name, 'filePath':filePath, 'trackPoints':[]})
        for j, trackPt in enumerate(child.findall(".//*[@lat][@lon]")):
          pt=readDataElement(trackPt)
          if not pt['time']:
            time = 0
          tracks[-1]['trackPoints'].append(pt)
  except Exception: # missing file, not an XML file, invalid values...
    common.logger.warning(f'unable to read gpx file "{filePath}"')
    return None, None

  return wayPoints, tracks

def writeGPX(filePath, wayPoints, tracks):

  root = ET.Element(f'{{{GPX_NS}}}gpx',
                    {'version':'1.1', 'creator':f'{APP_NAME} {APP_VER}'})

  for wp in wayPoints:
    writeDataElement(root, 'wpt', wp, None, None)

  for trkList in tracks:
    distance = 0
    time = START_TIME # each track starts at 0:00
    trk = ET.SubElement(root, f'{{{GPX_NS}}}trk')
    e=ET.SubElement(trk, f'{{{GPX_NS}}}name')
    e.text = str(trkList['name'])
    trseg = ET.SubElement(trk, f'{{{GPX_NS}}}trkseg')
    for tp in trkList['trackPoints']:
      distance, time = writeDataElement(trseg, 'trkpt', tp, distance, time)

  try:
    tree = ET.ElementTree(root)
    ET.indent(tree, '  ')
    tree.write(filePath, encoding='utf-8', xml_declaration=True)
  except Exception as e:
    common.logger.warning(f'unable to save  gpx file "{filePath}"')
    return False

  filePath = filePath
  return True

def readDataElement(xmlEl):
  '''
  Process GPX tags
  '''
  name = ''
  ele = None 
  time = 0
  lon=float(xmlEl.get('lon'))
  lat=float(xmlEl.get('lat'))
  if not (-90 <= lat <= 90 and -180 <= lon <= 180):
    raise ValueError('invalid coordinates')
  for data in xmlEl:
    if 'name' in data.tag :
      # tag name
      name = data.text
    elif 'ele' in data.tag :
      # elevation
      ele = float(data.text)
    elif 'time' in data.tag :
      # running time if exist. Try several formatting.
      timeStr = data.text
      time = None
      try:
        time = datetime.strptime(timeStr,'%Y-%m-%dT%H:%M:%S.%fZ')
      except:
        pass
      try:
        if not time:
          time = datetime.strptime(timeStr,'%Y-%m-%dT%H:%M:%SZ')
      except:
        pass
      try:
        if not time:
          time = datetime.strptime(timeStr,'%Y-%m-%d %H:%M:%S.%f')
      except:
        pass
      try:
        if not time:
          time = datetime.strptime(timeStr,'%Y-%m-%d %H:%M:%S')
      except:
        pass
      if time:
        time=time.hour+time.minute/60.
      else:
        common.logger.warning('invalid date-time format'+
                     '(expected format : %Y-%m-%dT%H:%M:%S.%fZ)\n')
  pt={'lon':lon, 'lat':lat, 'name':name, 'ele':ele, 'time':time}
  return pt

def writeDataElement(xmlEl, tag, data, totalDistance, totalTime):
  '''
  Format GPX tags
  (the GPX schema requires this order: ele, time, name, extensions)
  '''
  attrib = {'lat':f'{data["lat"]:.5f}','lon':f'{data["lon"]:.5f}'}
  ptEl=ET.SubElement(xmlEl, f'{{{GPX_NS}}}{tag}', attrib)
  if data.get('ele') is not None and data['ele'] != MIN_ELEVATION:
    e = ET.SubElement(ptEl, f'{{{GPX_NS}}}ele')
    e.text = f'{data["ele"]:.0f}'
  if totalTime is not None:
    totalTime += timedelta(hours=data.get('time') or 0)
    e = ET.SubElement(ptEl, f'{{{GPX_NS}}}time')
    e.text = totalTime.strftime('%Y-%m-%dT%H:%M:%SZ')
  if data.get('name'):
    e = ET.SubElement(ptEl, f'{{{GPX_NS}}}name')
    e.text = str(data['name'])
  if totalDistance is not None:
    totalDistance += data.get('dist') or 0
    ext = ET.SubElement(ptEl, f'{{{GPX_NS}}}extensions')
    e = ET.SubElement(ext, f'{{{EXT_NS}}}km')
    e.text = f'{totalDistance/1000.0:.3f}'
  return totalDistance, totalTime
