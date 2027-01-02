# -*- coding: utf-8 -*-
"""
 HikeCraft
 Copyright (c) 2026 georand
 SPDX-License-Identifier: MIT
 source: https://github.com/georand/hikecraft
"""

import math

from PySide6.QtCore import (Qt, QPoint, QPointF, QRect, QLine, )
from PySide6.QtGui import (QPainter, QPixmap, QColor, QBrush, QPen, QFont,
                           QFontMetrics, QPolygon, )

from utils import common
from settings import *
from geo.geotools import formatHikingTime

def computeTextSize(font, text='', nbChars=1):
  fontSize = font.pointSize()
  fontMetric = QFontMetrics(font)
  if not text:
    text = 'M'*nbChars
  width = fontMetric.horizontalAdvance(text)
  height = fontMetric.height()
  # adjust due to horizontalAdvance() underevaluation
  width *= 1.2
  height *= 1.5
  return width, height

def formatElevation(elevation):
  return f" {elevation:.0f}m" if elevation != MIN_ELEVATION else " -"

def getDistLabels(distMarkers):
  # texts of the distance markers, with the decimals needed by the 1st one
  if not distMarkers:
    return []
  value = distMarkers[0]['value']
  decimals = 0 if value >= 1000 else 1 if value >= 100 else 2
  return [f"{m['value']/1000:.{decimals}f}km" for m in distMarkers]

def triangle(x, y, height):
  s1 = height
  s2 = (2 * s1) / (3 ** 0.5)
  p1 = QPoint(x, y - (2/3) * s1)
  p2 = QPoint(x - s2 / 2, y + (1/3) * s1)
  p3 = QPoint(x + s2 / 2, y + (1/3) * s1)
  return [p1,p2,p3]

def computeCurve(markers, data, width, height,
                 margin = 0, selectedMarker=None):
  if not markers or not data:
    return None

  curve ={
  'polygon':[],
  'distMarkers':[],
  'timeMarkers':[],
  'markerCenter':None}

  elevations = data['elevations']
  diffEle = data['maxEle'] - data['minEle']
  totalDist = data['totalDistance']
  totalTime = data['totalTime']
  hDStep = (height - 2*margin) / diffEle if diffEle != 0 else 0
  wDStep = (width  - 2*margin) / totalDist  if totalDist else 0
  wTStep = (width - 2*margin) / totalTime  if totalTime else 0
  curve['polygon'] = [QPoint(margin, height + margin)]
  dist, time = 0, 0

  if totalDist > 0 and totalTime > 0:
    # try to select less than 5 full km or hour graduations
    timeGrad = max( 1, int(totalTime /5))
    distGrad = 10**int(math.log(totalDist, 10))
    d = totalDist / distGrad
    if  d < 5:
      distGrad /=2
    elif d >= 10 :
     distGrad *= 10

    d0 = 0
    t0 = 0
    p0 =  QPoint(margin,(data['maxEle'] - elevations[0]) * hDStep + margin)
    m0 = markers[0]
    for m, ele in zip(markers, elevations):
      dist += m.dist
      time += m.time
      # polygone points
      p1 = QPoint(dist * wDStep + margin,
                  (data['maxEle'] - ele) * hDStep + margin)
      curve['polygon'].append(p1)
      # distance lines
      d1 = int(dist / distGrad)
      if d0 != d1 and p0.x() != p1.x():
        for n in range(d0+1, d1+1):
          x = wDStep * distGrad * n + margin
          delta = (x - p0.x()) / (p1.x()-p0.x())
          y = p0.y() +  delta * (p1.y() - p0.y())
          lat = m0.latLon[0] + delta * (m.latLon[0] - m0.latLon[0])
          lon = m0.latLon[1] + delta * (m.latLon[1] - m0.latLon[1])
          curve['distMarkers'].append({'x':x, 'y':y, 'lat':lat, 'lon':lon,
                                       'value':distGrad*n})
        d0 = d1
      # time lines
      t1 = int(time / timeGrad)
      if t1 > t0:
        for n in range(t0+1, t1+1):
          x = wTStep * timeGrad * n + margin
          curve['timeMarkers'].append({'x':x, 'value':timeGrad*n})
        t0 = t1
      # selected marker
      if m == selectedMarker:
        curve['markerCenter'] = p1
      p0 = p1
      m0 = m

  curve['polygon'].append(QPoint(dist * wDStep + margin, height + margin))

  return curve

class Profile():
  def __init__(self, markers, data, width, height, font):
    self.font = font
    self.textDim = computeTextSize(self.font, nbChars=6)
    self.width = width  - self.textDim[0]
    self.height = height - 2*self.textDim[1]
    self.curve = computeCurve(markers, data, self.width, self.height,
                         selectedMarker=None)

  def drawProfile(self, painter, colors, data, bbox):
    pixmap = QPixmap(self.width, self.height)
    pixmap.fill(QColor(colors[3]))

    pixPainter = QPainter(pixmap)
    pixPainter.setPen(QPen(Qt.transparent))
    pixPainter.setBrush(QBrush(QColor(colors[0])))

    # curve
    pixPainter.drawPolygon(self.curve['polygon'])

    # distance increments
    markers = self.curve['distMarkers']
    for m, text in zip(markers, getDistLabels(markers)):
      line = QLine(m['x'], pixmap.rect().height(),
                   m['x'], m['y'])
      pixPainter.setPen(QPen(QColor(colors[2]), 3))
      pixPainter.drawLine(line)
      w, h = computeTextSize(self.font, text)
      painter.setPen(QPen(QColor(colors[1]), 1))
      # keep the last one inside the frame
      maxX = bbox.right() - painter.fontMetrics().horizontalAdvance(text) - 6
      pos = QPoint (min(bbox.left() + self.textDim[0] + m['x'] - w/2, maxX),
                    bbox.bottom() - h/4)
      painter.drawText(pos, text)

    pixPainter.end()
    painter.drawPixmap(QPoint(bbox.x() + self.textDim[0],
                              bbox.y() + self.textDim[1]),
                       pixmap, pixmap.rect())

    # same dots as on the map
    painter.setPen(QPen(Qt.white, 2))
    painter.setBrush(QColor(colors[0]))
    for m in markers:
      painter.drawEllipse(QPointF(bbox.x() + self.textDim[0] + m['x'],
                                  bbox.y() + self.textDim[1] + m['y']), 7, 7)

    # total time on the right
    painter.setPen(QPen(QColor(colors[1]), 1))
    s = formatHikingTime(data['totalTime'])
    w, h = computeTextSize(self.font, s)
    # real text size in the document
    fontMetrics = painter.fontMetrics()
    totalLeft = ( bbox.left() + self.textDim[0] + self.width
                  - fontMetrics.horizontalAdvance(s) )
    painter.drawText(QPoint(totalLeft, bbox.top() + h*3/4), s)
    maxRight = totalLeft - fontMetrics.horizontalAdvance('0'*TIME_MARK_SPACE)

    # time increments
    for m in self.curve['timeMarkers']:
      s = f"{m['value']}h"
      w, h = computeTextSize(self.font, s)
      pos = QPoint (bbox.left() + self.textDim[0] + m['x'] - w/2,
                    bbox.top() + h*3/4)
      # skip the ones overlapped by the total time, or too close
      if pos.x() + fontMetrics.horizontalAdvance(s) <= maxRight:
        painter.drawText(pos, s)

    # elevation
    s = formatElevation(data['maxEle'])
    w, h = computeTextSize(self.font, s)
    pos = QPoint(bbox.left(), bbox.top() + self.textDim[1] + h)
    painter.setPen(QPen(QColor(colors[1]), 1))
    painter.drawText(pos, s)
    s = formatElevation(data['minEle'])
    w, h = computeTextSize(self.font, s)
    pos = QPoint(bbox.left(), bbox.bottom() - self.textDim[1])
    painter.setPen(QPen(QColor(colors[1]), 1))
    painter.drawText(pos, s)
