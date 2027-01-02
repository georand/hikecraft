# -*- coding: utf-8 -*-
"""
 HikeCraft
 Copyright (c) 2026 georand
 SPDX-License-Identifier: MIT
 source: https://github.com/georand/hikecraft
"""

from itertools import accumulate
from math import floor as math_floor
from typing import Literal

import numpy as np
from PySide6.QtWidgets import QGraphicsItem
from PySide6.QtCore import Qt, Signal, QObject, QRectF, QLineF, QPointF

from utils import common
from settings import *
from gui.mapitems import Line, MarkerBase, Marker, MarkerStart, MarkerEnd
from geo.geotools import getDistance, getHikingTime
from geo.gpx import readGPX, writeGPX

MarkerType = Literal['start','point','end']

def getDeltaElevation(marker, prevMarker):
  # no elevation change if one of the elevations is unknown
  if MIN_ELEVATION in (marker.ele, prevMarker.ele):
    return 0
  return marker.ele - prevMarker.ele

def getEstimatedElevations(markers):
  '''
  return the elevation of each marker, the unknown ones are estimated from the
  closest known ones, in proportion to the distance
  The markers are not modified: their elevation is still to be downloaded
  '''
  known = [i for i, m in enumerate(markers) if m.ele != MIN_ELEVATION]
  if not known or len(known) == len(markers):
    return [m.ele for m in markers]
  distances = list(accumulate((m.dist for m in markers[1:]), initial=0))
  estimates = np.interp(distances, [distances[i] for i in known],
                        [markers[i].ele for i in known])
  return [m.ele if m.ele != MIN_ELEVATION else float(e)
          for m, e in zip(markers, estimates)]

class Tracks():
  def __init__(self):
    self.tracks = {}
    self.trackList = []

  def initialize(self, scene, demTiles):
    self.scene = scene
    self.demTiles = demTiles
    self.trackIDIncrement = 0

  def createTrack(self, marker=None, trackName=None):
    self.trackIDIncrement += 1
    trackID = self.trackIDIncrement
    if not trackName:
      trackName = 'Track-{:02d}'.format(trackID)
    track = {'name':trackName, 'markers':[], 'lines':[]}
    self.tracks[trackID] = track
    self.trackList.append(trackID)
    if marker:
      marker.trackID = trackID
      self.scene.addItem(marker)
      track['markers'].append(marker)
      self.updateGeoData(marker)
    return trackID

  def deleteTrack(self, trackID):
    track = self.tracks[trackID]
    while track['markers']:
      self.removeMarker(track['markers'][0])
      # removing the last marker remove the track automatically

  def addMarker(self, trackID, scenePos, pos:MarkerType='end'):
    track = self.tracks[trackID]
    markers = track['markers']
    lines = track['lines']
    if not markers:
      marker = MarkerStart(pos=scenePos, trackID=trackID)
      markers.append(marker)
    else:
      if pos == 'end':
        # add line
        line = Line(markers[-1].sceneBoundingRect().center(),
                    scenePos, trackID)
        lines.append(line)
        # add marker
        marker = MarkerEnd(pos=scenePos, trackID=trackID)
        markers.append(marker)
        # change the shape of the previous last marker
        if len(markers) > 2:
          self.changeMarkerType(markers[-2],'point')
          markers[-2].select(False)
      elif pos == 'start':
        # add line
        line = Line(scenePos, markers[0].sceneBoundingRect().center(), trackID)
        lines.insert(0, line)
        # add marker
        marker = MarkerStart(pos=scenePos, trackID=trackID)
        markers.insert(0, marker)
        # change the shape of the previous marker
        if len(markers) > 2:
          # previous first marker becomes a point
          self.changeMarkerType(markers[1],'point')
          markers[1].select(False)
      else:
        return
      self.scene.addItem(line)
    self.scene.addItem(marker)
    self.updateGeoData(marker)
    return marker

  def insertMarker(self, item):
    markers = self.tracks[item.trackID]['markers']
    if len(markers) <= 1:
      return None
    lines = self.tracks[item.trackID]['lines']
    if isinstance(item, MarkerBase) and len(markers) > 1:
      idx = markers.index(item)
      if idx ==0:
        marker1 = item
        marker2 = markers[idx+1]
      else:
        marker1 = markers[idx-1]
        marker2 = item
    elif isinstance(item, Line) and len(markers) > 1:
      idx = lines.index(item)
      marker1 = markers[idx]
      marker2 = markers[idx+1]

    center1 = marker1.sceneBoundingRect().center()
    center2 = marker2.sceneBoundingRect().center()
    pos = QPointF((center1.x()+center2.x()) / 2,
                  (center1.y()+center2.y()) / 2)
    marker = Marker(pos=pos, trackID=item.trackID)
    idx = markers.index(marker1)
    markers.insert(idx+1, marker)
    self.scene.addItem(marker)
    self.updateGeoData(marker)
    # remove line
    self.scene.removeItem(lines[idx])
    lines.pop(idx)
    # create lines
    line = Line(center1, pos, item.trackID)
    lines.insert(idx, line)
    self.scene.addItem(line)
    line = Line(pos, center2, item.trackID)
    lines.insert(idx+1, line)
    self.scene.addItem(line)

    return marker

  def removeMarker(self, marker):
    trackID = marker.trackID
    track = self.tracks[trackID]
    markers = track['markers']
    lines = track['lines']
    markerIdx = markers.index(marker)

    # rearange lines
    if lines:
      if markerIdx == 0:
          lineIdx = 0
      elif markerIdx == len(markers) - 1:
          lineIdx = markerIdx - 1
      else:
        lines[markerIdx-1].setLine(QLineF(
          markers[markerIdx-1].sceneBoundingRect().center(),
          markers[markerIdx+1].sceneBoundingRect().center()))
        lineIdx = markerIdx
      self.scene.removeItem(lines[lineIdx])
      lines.pop(lineIdx)

    # remove marker
    self.scene.removeItem(markers[markerIdx])
    markers.pop(markerIdx)

    if track['markers']:
      # update geodata for the nearest marker
      idx = min (markerIdx, len(track['markers']) - 1)
      self.updateGeoData(markers[idx])
      # update first and last marker
      self.changeMarkerType(markers[-1], 'end')
      self.changeMarkerType(markers[0], 'start')
      if len(markers) == 1:
        markers[0].name = '' # a single point uses the name of the track
      return(markers[idx])
    else:
      # no more marker -> remove track
      del self.tracks[trackID]
      self.trackList.remove(trackID)
      return None

  def changeMarkerType(self, marker,
                   markerType: MarkerType='point'):
    self.scene.removeItem(marker)
    markers = self.tracks[marker.trackID]['markers']
    idx = markers.index(marker)
    if markerType == 'start':
      markers[idx] = MarkerStart.fromMarker(marker)
    elif markerType == 'end':
      markers[idx] = MarkerEnd.fromMarker(marker)
    else:
      markers[idx] = Marker.fromMarker(marker)
    self.scene.addItem(markers[idx])
    markers[idx].update()

  def selectTrack(self, trackID, selected):
    for m in self.tracks[trackID]['markers']:
      m.select(False, selected)
    for l in self.tracks[trackID]['lines']:
      l.select(selected)

  def renameTrack(self, trackID, name):
    self.tracks[trackID]['name'] = name

  def extendTrack(self, marker, nextMarkerScenePos):
    track = self.tracks[marker.trackID]
    markers = track['markers']
    idx = markers.index(marker)
    pos = 'start' if idx == 0 and len(markers) > 1 else 'end'
    newMarker = self.addMarker(marker.trackID, nextMarkerScenePos, pos=pos)
    return newMarker

  def splitTrack(self, splitMarker):
    '''
    split a track in two, the split point belongs to both tracks
    return the end of the first track and the start of the second one
    or (None, None) if the track has no intermediate point
    '''
    splitTrackID = splitMarker.trackID
    splitTrack = self.tracks[splitTrackID]
    splitMarkers = splitTrack['markers']
    if len(splitMarkers) < 3:
      return None, None
    # the extremities can not be split: use the closest intermediate point
    splitIndex = min(max(splitMarkers.index(splitMarker), 1),
                     len(splitMarkers) - 2)
    newTrackID = self.createTrack(trackName=splitTrack['name']+"-split")
    l = splitMarkers[splitIndex:]

    # add markers to the second track
    speed = common.config.getValue("flatspeed")
    prevMarker = None
    for m in l:
      mCenter = m.sceneBoundingRect().center()
      newMarker = self.addMarker(newTrackID, mCenter)
      newMarker.name = m.name
      if prevMarker:
        newMarker.dist = getDistance(newMarker.latLon, prevMarker.latLon)
        deltaEle = getDeltaElevation(newMarker, prevMarker)
        newMarker.time = getHikingTime(newMarker.dist, deltaEle, speed)
      newMarker.select(False)
      prevMarker = newMarker

    # remove the markers following the split point from the first track
    for m in range(len(splitMarkers) - splitIndex - 1):
      self.removeMarker(splitMarkers[-1])

    return (self.tracks[splitTrackID]['markers'][-1],
            self.tracks[newTrackID]['markers'][0])

  def joinTracks(self, marker1, marker2):

    markers1 = self.tracks[marker1.trackID]['markers']
    markers2 = self.tracks[marker2.trackID]['markers']
    marker1Index = markers1.index(marker1)
    marker2Index = markers2.index(marker2)

    # set the insertion method
    if marker1Index == 0:
      insert='start'
    else:
      insert='end'

    # marker2 must be the first one to be added: revert markers2 if necessary
    if marker2Index != 0:
      l = markers2[::-1]
    else:
      l = markers2[:]

    # append marker from track2 to track1
    # (addMarker computes the distances and times)
    for m in l:
      mCenter = m.sceneBoundingRect().center()
      marker = self.addMarker(marker1.trackID, mCenter, insert)
      marker.name = m.name
      marker.select(False)

    # remove track2
    for m in range(len(markers2)):
      self.removeMarker(markers2[-1])

    return markers1[-1] if marker1Index else markers1[0]

  def invert(self, trackID):
    # keep in memory the selected marker
    selectedMarker = self.getSelectedMarker(trackID)
    if selectedMarker:
      selectedIndex = self.tracks[trackID]['markers'].index(selectedMarker)

    # invert the marker list
    self.tracks[trackID]['markers'] = self.tracks[trackID]['markers'][::-1]

    # swap the marker type of the extermities
    markers = self.tracks[trackID]['markers']
    self.changeMarkerType(markers[0], 'start')
    self.changeMarkerType(markers[-1], 'end')

    # recompute the distance and delta_elevation
    speed = common.config.getValue("flatspeed")
    prevMarker = self.tracks[trackID]['markers'][0]
    for marker in self.tracks[trackID]['markers']:
      if prevMarker:
        marker.dist = getDistance(marker.latLon, prevMarker.latLon)
        deltaEle = getDeltaElevation(marker, prevMarker)
        marker.time = getHikingTime(marker.dist, deltaEle, speed)
      prevMarker = marker


    # swap the selected marker if it is an extremity
    if selectedMarker:
      if selectedIndex == 0:
        selectedMarker = markers[-1]
      elif selectedIndex == len(markers) - 1:
        selectedMarker = markers[0]

    # invert the lines and their order
    for l in self.tracks[trackID]['lines']:
      l.invert()
    self.tracks[trackID]['lines'] = self.tracks[trackID]['lines'][::-1]

    return selectedMarker

  def reorderTracks(self, trackIDList):
    self.trackList = trackIDList

  def updateLines(self, marker):
    track = self.tracks[marker.trackID]
    markers = track['markers']
    lines = track['lines']
    if len(lines) == 0:
      return
    idx = markers.index(marker)
    # if idx < len(markers) and idx != 0:
    if idx != 0:
      lines[idx-1].setPoints(
        lines[idx-1].line().p1(),
        marker.sceneBoundingRect().center())
    if idx != len(markers) - 1:
      lines[idx].setPoints(
        marker.sceneBoundingRect().center(),
        lines[idx].line().p2())

  def updateGeoData(self, marker):
    # update marker position and elevation
    marker.latLon = self.scene.getLatLonFromXY(
      marker.sceneBoundingRect().center())
    marker.ele = self.demTiles.getElevation(marker.latLon)
    marker.dist, marker.time = 0, 0

    # update dist/time to previous
    markers = self.tracks[marker.trackID]['markers']
    idx = markers.index(marker)
    if idx > 0:
      prevMarker = markers[max(0, idx-1)]
      marker.dist = getDistance(marker.latLon, prevMarker.latLon)
      marker.time = getHikingTime(marker.dist,
                                  getDeltaElevation(marker, prevMarker),
                                  common.config.getValue("flatspeed"))
    # idem for the next marker
    if idx+1 < len(markers):
        nextMarker = markers[idx+1]
        nextMarker.dist = getDistance(marker.latLon, nextMarker.latLon)
        nextMarker.time = getHikingTime(nextMarker.dist,
                                        getDeltaElevation(nextMarker, marker),
                                        common.config.getValue("flatspeed"))

  def updateHikingTimes(self):
    # recompute the time of all the tracks, e.g. when the flat speed changes
    speed = common.config.getValue("flatspeed")
    for track in self.tracks.values():
      prevMarker = None
      for marker in track['markers']:
        if prevMarker:
          marker.time = getHikingTime(marker.dist,
                                      getDeltaElevation(marker, prevMarker),
                                      speed)
        else:
          marker.time = 0
        prevMarker = marker

  def getTrackMetrics(self, trackID, marker=None):
    '''
    Calculate track total distance up to the given marker
    or for the whole track if no marker is specified
    '''
    if not trackID in self.tracks.keys():
      return None
    track = self.tracks[trackID]
    if not marker:
      marker = track['markers'][-1]
    data = {'name': self.tracks[trackID]['name']}
    data['totalDistance'] = 0
    data['totalTime'] = 0
    data['markerDistance'] = 0
    data['markerTime'] = 0
    data['totalAscent'] = 0
    data['totalDescent'] =  0
    # all equal to MIN_ELEVATION if no elevation is known
    elevations = getEstimatedElevations(track['markers'])
    data['elevations'] = elevations
    data['minEle'] = min(elevations)
    data['minEle'] = max(data['minEle'], MIN_ELEVATION)
    data['maxEle'] = max(elevations)
    data['maxEle'] = min(data['maxEle'], MAX_ELEVATION)
    data['minLat'] = min(m.latLon[0] for m in track['markers'])
    data['maxLat'] = max(m.latLon[0] for m in track['markers'])
    data['minLon'] = min(m.latLon[1] for m in track['markers'])
    data['maxLon'] = max(m.latLon[1] for m in track['markers'])
    e0 = elevations[0]
    for m, e1 in zip(track['markers'][1:], elevations[1:]):
      data['totalDistance'] += m.dist
      data['totalTime'] += m.time
      data['totalAscent'] += e1 - e0 if e1 > e0 else 0
      data['totalDescent'] += e0 - e1  if e1 < e0 else 0
      e0 = e1
      if m == marker:
        data['markerDistance'] = data['totalDistance']
        data['markerTime'] = data['totalTime']

    return data

  def getMissingDemTiles(self):
    # IDs of the DEM tiles of the markers whose elevation is unknown
    return { (math_floor(m.latLon[0]), math_floor(m.latLon[1]))
             for track in self.tracks.values() for m in track['markers']
             if m.ele == MIN_ELEVATION }

  def requestMissingElevations(self):
    for tileID in self.getMissingDemTiles():
      self.demTiles.downloadTile(tileID)

  def updateElevationWithNewDemTile(self, tileID):
    for key, track in self.tracks.items():
      marker = None
      for marker in track['markers']:
        if ( math_floor(marker.latLon[0]) == tileID[0]
             and math_floor(marker.latLon[1]) == tileID[1] ):
          self.updateGeoData(marker)

  def getNearbyMarker(self, item):
    if isinstance(item, MarkerBase):
      return item
    elif isinstance(item, Line):
      track = self.tracks[item.trackID]
      index = track['lines'].index(item)
      if item == track['lines'][-1]:
        index = track['lines'].index(item)
      else:
        index = track['lines'].index(item) + 1
      return track['markers'][index]
    else:
      return None

  def importGPX(self, filePath):
    trackIDs = []
    gpxWayPoints, gpxTracks =  readGPX(filePath)
    marker = None
    if gpxWayPoints:
      for w in gpxWayPoints:
        trackID = self.createTrack(trackName=w['name'])
        pos = self.scene.getXYFromLatLon([w['lat'], w['lon']])
        marker = self.addMarker(trackID, pos)
        marker.setData(w)
        marker.name = '' # a single point uses the name of the track
        trackIDs.append(trackID)
        self.selectTrack(trackID,False)
    if gpxTracks:
      for gpxTrack in gpxTracks:
        trackPoints = gpxTrack['trackPoints']
        if trackPoints:
          trackID = self.createTrack(trackName=gpxTrack['name'])
          prevMarker = None
          for p in trackPoints:
            pos = self.scene.getXYFromLatLon([p['lat'], p['lon']])
            marker = self.addMarker(trackID, pos)
            marker.setData(p)
            if prevMarker:
              marker.dist = getDistance(marker.latLon, prevMarker.latLon)
              marker.time = getHikingTime(marker.dist,
                                          getDeltaElevation(marker, prevMarker),
                                          common.config.getValue("flatspeed"))
            else:
              # first point: ignore the clock time read from the file
              marker.dist, marker.time = 0, 0
            prevMarker = marker
          self.selectTrack(trackID,False)
          trackIDs.append(trackID)

    return trackIDs

  def exportGPX(self, filePath, trackID=None):
    """
    Export tracks in a GPX file
    If trackID is None: all the tracks are saved
    If trackID is a signle ID or a list of ID,
      export only the corresponding tracks
    Return True if the file has been written
    """
    saved = False
    gpxWayPoints, gpxTracks = [], []
    if trackID:
      if isinstance(trackID, list):
        trackList = trackID
      else:
        trackList = [trackID]
    else:
      trackList = self.getTrackIds()

    for tID in trackList:
      track = self.tracks[tID]
      if not track['markers']:
        continue
      if len(track['markers']) == 1:
        pt = track['markers'][0]
        gpxWayPoints.append({'lon':pt.latLon[1],
                             'lat':pt.latLon[0],
                             'name':track['name'],
                             'ele':pt.ele})
      else:
        tr = {'name':track['name'] if track['name'] else '', 'trackPoints':[]}
        for pt in track['markers']:
          tr['trackPoints'].append({'lon':pt.latLon[1],
                                    'lat':pt.latLon[0],
                                    'name':pt.name,
                                    'ele':pt.ele,
                                    'time':pt.time,
                                    'dist':pt.dist})
        gpxTracks.append(tr)

      saved = writeGPX(filePath, gpxWayPoints, gpxTracks)

    return saved

  def getNearbyMarker(self, item):
    if isinstance(item, MarkerBase):
      return item
    elif isinstance(item, Line):
      track = self.tracks[item.trackID]
      index = track['lines'].index(item) + 1
      return track['markers'][index]
    else:
      return None

  def getTrack(self, trackID):
    if trackID in self.tracks.keys():
      return self.tracks[trackID]
    else:
      return None

  def getMarkers(self, trackID):
    if trackID in self.tracks.keys():
      return self.tracks[trackID]['markers']
    else:
      return None

  def getLines(self, trackID):
    if trackID in self.tracks.keys():
      return self.tracks[trackID]['lines']
    else:
      return None

  def getName(self, trackID):
    if trackID in self.tracks.keys():
      return self.tracks[trackID]['name']
    else:
      return None

  def getItemName(self, item):
    # name of a marker or a line: the own name of a track point if it has one,
    # or else the name of the track (or of the single point)
    if isinstance(item, MarkerBase) and item.name:
      return item.name
    return self.getName(item.trackID)

  def getNbTrackPoints(self, trackID):
    if trackID in self.tracks.keys():
      return len(self.tracks[trackID]['markers'])
    else:
      return 0

  def getTrackIds(self, excludeMarkers = False):
    if excludeMarkers:
      l = []
      for tID in self.trackList:
        if len(self.tracks[tID]['markers']) > 1:
          l.append(tID)
      return l
    else:
      return self.trackList

  def getSelectedMarker(self, trackID):
    for m in self.tracks[trackID]['markers']:
      if m.isMarkerSelected():
        return m
    return None

  def isPoint(self, trackID):
    return ( len(self.tracks[trackID]['lines']) == 0)
