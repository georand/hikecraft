# -*- coding: utf-8 -*-
"""
 HikeCraft
 Copyright (c) 2026 georand
 SPDX-License-Identifier: MIT
 source: https://github.com/georand/hikecraft
"""

from PySide6.QtWidgets import ( QApplication, QWidget, QLabel, QFrame, QGroupBox,
                                QGridLayout, QHBoxLayout, QVBoxLayout,
                                QSizePolicy, QDoubleSpinBox, )
from PySide6.QtCore import (Qt, Signal, QPoint, QLine)
from PySide6.QtGui import (QPainter, QColor, QPalette, QBrush, QPen, QFont,
                           QFontMetrics, QPolygon)

from utils import common
from settings import *
from gui.dialogs import ( TextLabel, TextEdit, fixedSizePolicy,
                          expandingSizePolicy, computeTextSize, )
from geo.profile import computeCurve
from geo.geotools import formatHikingTime

class Curve(QWidget):
  resized = Signal()

  def __init__(self, parent=None):
    super().__init__(parent=parent)
    self.mainWindow = self.parent().parent()
    self.markerColor = QColor(self.mainWindow.getConfigValue(
                                     'unselectedTrackColor'))
    self.markerRadius = self.mainWindow.getConfigValue('markerWidth')
    self.setSizePolicy(expandingSizePolicy)
    self.curve = None

  def resizeEvent(self, event):
    super().resizeEvent(event)
    self.resized.emit()

  def paintEvent(self, event):
    palette = QPalette()
    painter = QPainter(self)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.fillRect(self.rect(),
                     QBrush(palette.color(QPalette.ColorRole.Dark)))
    self.drawCurve(painter, palette)

  def computeCurve(self, markers, data, selectedMarker=None):
    if selectedMarker and len(markers) > 1:
      self.markers = markers
      self.selectedMarker = selectedMarker
      self.curve = computeCurve(markers, data,
                                self.width(),
                                self.height(),
                                self.markerRadius/2,
                                selectedMarker)
    else:
      self.markers = None
      self.curve = None

  def drawCurve(self, painter, palette):
    if not self.curve:
      painter.end()
      return

    painter.setPen(QPen(Qt.transparent))
    # same color as the selected track on the map
    painter.setBrush(QColor(self.mainWindow.getConfigValue(
                                                 'selectedTrackColor')))
    painter.drawPolygon(self.curve['polygon'])

    painter.setPen(QPen(palette.color(QPalette.Text), 1))
    for m in self.curve['distMarkers']:
      line = QLine(m['x'], self.height(),
                   m['x'], m['y'])
      painter.drawLine(line)

    if self.curve['markerCenter']:
      painter.setBrush(self.markerColor)
      painter.setPen(QPen(Qt.transparent))
      painter.drawEllipse(self.curve['markerCenter'],
                          self.markerRadius/2, self.markerRadius/2)
    painter.end()

  def mousePressEvent(self, event):
    if self.curve:
      # the first and last points only close the polygon,
      # the others correspond to the markers
      points = [p.x() for p in self.curve['polygon'][1:-1]]
      if points:
        idx = self.getClosestPointIndex(points, event.position().x())
        self.mainWindow.itemSelect.emit(self.markers[idx])
      self.setFocus()

  def keyPressEvent(self, event):
    if not self.curve:
      super().keyPressEvent(event)
      return
    key = event.key()
    idx = None
    if key == Qt.Key_Left or key == Qt.Key_Up :
      idx = max (0, self.markers.index(self.selectedMarker) - 1)
      if idx is not None:
        self.mainWindow.itemSelect.emit(self.markers[idx])
    elif key == Qt.Key_Right or key == Qt.Key_Down :
      idx = min(len(self.markers) - 1,
                self.markers.index(self.selectedMarker) + 1)
      if idx is not None:
        self.mainWindow.itemSelect.emit(self.markers[idx])
    else:
      super().keyPressEvent(event)

  def getClosestPointIndex(self, l, value):
    left, right = 0, len(l) - 1
    if value <= l[left]:
      return left
    if value >= l[right]:
      return right
    while left <= right:
      mid = (left + right) // 2
      if l[mid] == value:
        return mid
      elif l[mid] < value:
        left = mid + 1
      else:
        right = mid - 1
    if abs(l[left] - value) < abs(l[right] - value):
      return left
    else:
      return right


class ProfileView(QWidget):
  def __init__(self, parent = None):
    super().__init__(parent=parent)

    self.mainWindow = self.parent()
    self.selectedMarker = None

    self.setupGUI()

  def onCurveResized(self):
    # the curve is computed for the actual size of its widget
    self.updateProfile(self.selectedMarker)

  def setFlatSpeed(self, speed):
    # display the speed without notifying the main window
    self.flatSpeed.blockSignals(True)
    self.flatSpeed.setValue(speed)
    self.flatSpeed.blockSignals(False)

  def updateProfile(self, selectedMarker=None):
    self.selectedMarker = selectedMarker
    if selectedMarker:
      trackID = selectedMarker.trackID
      markers = self.mainWindow.tracks.getMarkers(trackID)
      data = self.mainWindow.tracks.getTrackMetrics(trackID, selectedMarker)
    else:
      markers, data = None, None

    # curve
    self.profile.computeCurve(markers, data, selectedMarker)

    if self.profile.curve:
      # distance graduation
      if self.profile.curve['distMarkers']:
        for c in self.curveBottom.findChildren(QLabel):
          # remove old label
          c.parent=None
          c.deleteLater()
        markers = self.profile.curve['distMarkers']
        s = "{:.0f}km" if markers[0]['value'] >= 1000 else "{:.1f}km"
        if self.profile.curve:
          for m in markers:
            label = TextLabel(s.format(m['value']/1000), fixedSize=True,
                              parent = self.curveBottom)
            label.move(m['x'] - label.width()/2, 0)
            label.show()

      # time graduation
      for c in self.curveTop.findChildren(QLabel):
        # remove old label
        c.parent=None
        c.deleteLater()
      # total time on the right
      totalLabel = TextLabel(formatHikingTime(data['totalTime']),
                             fixedSize=True, alignment=Qt.AlignRight,
                             parent = self.curveTop)
      totalLabel.move(self.profile.width() - totalLabel.width(), 0)
      totalLabel.show()
      fontMetrics = totalLabel.fontMetrics()
      maxRight = ( self.profile.width()
                   - fontMetrics.horizontalAdvance(totalLabel.text())
                   - fontMetrics.horizontalAdvance('0'*TIME_MARK_SPACE) )
      for m in self.profile.curve['timeMarkers']:
        label = TextLabel(f"{m['value']}h", fixedSize=True,
                          parent = self.curveTop)
        label.move(m['x'] - label.width()/2, 0)
        if label.x() + fontMetrics.horizontalAdvance(label.text()) > maxRight:
          label.deleteLater() # overlapped by the total time, or too close
        else:
          label.show()

      # elevation ordinate
      e = f"{data['maxEle']:.0f}m" if data['maxEle'] != MIN_ELEVATION else '-'
      self.curveLeftMax.setText(e)
      e = f"{data['minEle']:.0f}m" if data['minEle'] != MIN_ELEVATION else '-'
      self.curveLeftMin.setText(e)
    else: # not self.profile.curve
        self.curveLeftMax.setText('-')
        self.curveLeftMin.setText('-')
        for c in self.curveBottom.findChildren(QLabel):
          # remove old label
          c.parent=None
          c.deleteLater()
        for c in self.curveTop.findChildren(QLabel):
          # remove old label
          c.parent=None
          c.deleteLater()

    # track information
    if selectedMarker:
      self.totalDistance.setText(f"{data['totalDistance']/1000:.1f}km")
      self.totalAscent.setText(f"+{data['totalAscent']:.0f}m")
      self.totalDescent.setText(f"-{data['totalDescent']:.0f}m")
      self.totalTime.setText(formatHikingTime(data['totalTime']))
    else:
      self.totalDistance.setText('-')
      self.totalAscent.setText('-')
      self.totalDescent.setText('-')
      self.totalTime.setText('-')

    # selected marker information
    if selectedMarker:
      self.markerPos.setText("({:.5f}, {:.5f})".format(
      selectedMarker.latLon[0], selectedMarker.latLon[1]))
      if selectedMarker and selectedMarker.ele!= MIN_ELEVATION:
        self.markerEle.setText(f'{selectedMarker.ele:.0f}m')
      else:
        self.markerEle.setText('')
      self.markerDistance.setText(f"{data['markerDistance']/1000:.1f}km")
      self.markerTime.setText(formatHikingTime(data['markerTime']))
    else:
      self.markerPos.setText('-')
      self.markerEle.setText('-')
      self.markerDistance.setText('-')
      self.markerTime.setText('-')

    self.update()

  def setupGUI(self):

    # track information
    groupBoxT = QGroupBox('Track')
    groupBoxT.setSizePolicy(fixedSizePolicy)
    g1Layout = QGridLayout(groupBoxT)
    g1Layout.addWidget(TextLabel("Total distance:", fixedSize=True), 0, 0)
    self.totalDistance = TextEdit(fixedSize=7, readOnly=True)
    g1Layout.addWidget(self.totalDistance, 0, 1)
    g1Layout.addWidget(TextLabel("Total ascent:", fixedSize=True), 1, 0)
    self.totalAscent = TextEdit(fixedSize=7, readOnly=True)
    g1Layout.addWidget(self.totalAscent, 1, 1)
    g1Layout.addWidget(TextLabel("Total descent:", fixedSize=True), 2, 0)
    self.totalDescent = TextEdit(fixedSize=7, readOnly=True)
    g1Layout.addWidget(self.totalDescent, 2, 1)
    g1Layout.addWidget(TextLabel("Estimated time:", fixedSize=True), 3, 0)
    self.totalTime = TextEdit(fixedSize=7, readOnly=True)
    g1Layout.addWidget(self.totalTime, 3, 1)
    
    g1Layout.addWidget(TextLabel("Flat speed (km/h):", fixedSize=True), 4, 0)
    self.flatSpeed = QDoubleSpinBox()
    # the arrows show that, unlike the other values, this one is editable
    self.flatSpeed.setButtonSymbols(QDoubleSpinBox.UpDownArrows)
    self.flatSpeed.setToolTip("Your walking speed on flat ground.\n"
                              "Change it to update the times of all the tracks")
    self.flatSpeed.setRange(1.0, 40.0)
    self.flatSpeed.setSingleStep(0.1)
    self.flatSpeed.setDecimals(1)
    self.flatSpeed.setFixedWidth(
      computeTextSize(self.totalTime.font(), nbChars=7)[0])
    # notify only when the edition is finished, not at each key stroke
    self.flatSpeed.setKeyboardTracking(False)
    self.setFlatSpeed(self.mainWindow.getConfigValue('flatSpeed'))
    self.flatSpeed.valueChanged.connect(self.mainWindow.flatSpeedChanged)
    g1Layout.addWidget(self.flatSpeed, 4, 1)

    # marker information
    groupBoxM = QGroupBox("Marker")
    groupBoxM.setSizePolicy(fixedSizePolicy)
    g1Layout = QGridLayout(groupBoxM)
    self.markerPos = TextEdit(fixedSize=14, readOnly=True)
    g1Layout.addWidget(self.markerPos, 0, 0, 1, 2)
    g1Layout.addWidget(TextLabel("Elevation:", fixedSize=True), 1, 0)
    self.markerEle = TextEdit(fixedSize=8, readOnly=True)
    g1Layout.addWidget(self.markerEle, 1, 1)
    g1Layout.addWidget(TextLabel("Distance:", fixedSize=True), 2, 0)
    self.markerDistance = TextEdit(fixedSize=8, readOnly=True)
    g1Layout.addWidget(self.markerDistance, 2, 1)
    g1Layout.addWidget(TextLabel("Time:", fixedSize=True), 3, 0)
    self.markerTime = TextEdit(fixedSize=8, readOnly=True)
    g1Layout.addWidget(self.markerTime, 3, 1)

    self.minimumHeight = max (groupBoxT.sizeHint().height(),
                              groupBoxM.sizeHint().height())

    # curve
    g3Layout = QGridLayout()
    self.profile = Curve(parent = self)
    self.profile.resized.connect(self.onCurveResized)
    g3Layout.addWidget(self.profile, 1, 1)
    g3Layout.setRowStretch(1, 2)  # Make row 1 larger
    g3Layout.setColumnStretch(1, 2)  # Make column 1 larger

    # curve elevation left
    v2Layout = QVBoxLayout()
    self.curveLeftMax = TextLabel('8'*6, fixedSize=True,
                                  alignment=Qt.AlignRight)
    self.curveLeftMax.setText('')
    v2Layout.addWidget(self.curveLeftMax)
    v2Layout.addStretch(1)
    self.curveLeftMin = TextLabel(''*6, fixedSize=True,
                                  alignment=Qt.AlignRight)
    self.curveLeftMin.setText('')
    v2Layout.addWidget(self.curveLeftMin)
    g3Layout.addLayout(v2Layout, 1, 0)

    # curve top
    self.curveTop = QLabel()
    g3Layout.addWidget(self.curveTop, 0, 1)

    # curve distance milestones
    self.curveBottom = QLabel()
    g3Layout.addWidget(self.curveBottom, 2, 1)

    hLayout = QHBoxLayout(self)
    hLayout.setSpacing(0)
    hLayout.addWidget(groupBoxT)
    hLayout.addSpacing(20)
    hLayout.addLayout(g3Layout, Qt.AlignCenter)
    hLayout.addSpacing(20)
    hLayout.addWidget(groupBoxM)
    hLayout.setStretch(1, 4)
    self.setLayout(hLayout)
