# -*- coding: utf-8 -*-
"""
 HikeCraft
 author: georand
 source: https://github.com/georand/hikecraft
 date: 2026
"""

from datetime import datetime, timedelta
import xml.etree.ElementTree as ET
from os.path import exists as ospath_exists
import os

from utils import common

def readGPX(filePath):
  wayPoints = []
  tracks = []

  try:
    if not ospath_exists(filePath):
      raise Exception()
    tree = ET.ElementTree(file=filePath)
    root = tree.getroot()
  except:
    common.logger.warning(f'unable to read gpx file "{filePath}"')
    return None, None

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

  return wayPoints, tracks

def writeGPX(filePath, wayPoints, tracks):

  root = ET.Element('gpx', {'version':'1.0'})

  for wp in wayPoints:
    writeDataElement(root, 'wpt', wp, None, None)

  for trkList in tracks:
    distance = 0
    time = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    trk = ET.SubElement(root, 'trk')
    e=ET.SubElement(trk, 'name')
    e.text = str(trkList['name'])
    trseg = ET.SubElement(trk, 'trkseg')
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
  ele = time = 0
  lon=float(xmlEl.get('lon'))
  lat=float(xmlEl.get('lat'))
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
  '''
  attrib = {'lat':f'{data["lat"]:.5f}','lon':f'{data["lon"]:.5f}'}
  ptEl=ET.SubElement(xmlEl, tag, attrib)
  if 'name' in data and data['name']:
    e = ET.SubElement(ptEl, 'name')
    e.text = str(data['name'])
  if 'ele' in data and data['ele']:
    e = ET.SubElement(ptEl, 'ele')
    e.text = f'{data["ele"]:.0f}'
  if totalTime != None and 'time' in data and data['time']:
    e = ET.SubElement(ptEl, 'time')
    totalTime += timedelta(hours=int(data['time']),
                           minutes=int((data['time'] % 1)*60))
    # floor to millisencond -> [:-3]
    e.text = totalTime.strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3]+'Z'
  if totalDistance != None and 'dist' in data and data['dist']:
    totalDistance += data["dist"]
    ET.SubElement(ptEl, 'extensions', {'km': f'{totalDistance/1000.0:.3f}'})
  ptEl.tail = '\n'
  return totalDistance, totalTime
