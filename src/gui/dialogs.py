# -*- coding: utf-8 -*-
"""
 HikeCraft
 Copyright (c) 2026 georand
 SPDX-License-Identifier: MIT
 source: https://github.com/georand/hikecraft
"""

from time import sleep as time_sleep
from base64 import b64encode, b64decode

from PySide6.QtWidgets import ( QApplication, QWidget, QDialog, QListWidget,
                                QFrame, QGroupBox, QFormLayout, QLayout,
                                QStackedLayout, QGridLayout, QHBoxLayout,
                                QVBoxLayout, QLabel, QLineEdit,
                                QDoubleSpinBox, QSpinBox, QPushButton,
                                QCheckBox, QRadioButton, QComboBox,
                                QSpacerItem, QSizePolicy,)
from PySide6.QtGui import (QFont, QFontMetrics, QCursor, QPalette,
                           QDoubleValidator, )
from PySide6.QtCore import (Qt, QCoreApplication, QTimer, Signal)

from utils import common
from settings import *

expandingSizePolicy = QSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
fixedSizePolicy = QSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
hFixedSizePolicy = QSizePolicy(QSizePolicy.Fixed, QSizePolicy.Expanding)
vFixedSizePolicy = QSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

def computeTextSize(font, text='', nbChars=1):
  fontSize = font.pointSize()
  fontMetric = QFontMetrics(font)
  if not text:
    text = 'M'*nbChars
  width = fontMetric.horizontalAdvance(text)
  height = fontMetric.height()
  return width, height

class TextEdit(QLineEdit):
  def __init__(self, fixedSize=0, color=None, alignment=Qt.AlignLeft,
               readOnly=False, parent=None):
    super().__init__(parent=parent)
    self.setAlignment(alignment)
    if color:
      self.setStyleSheet(f"color: {color};")
    if fixedSize:
      textWidth, _ = computeTextSize(self.font(), nbChars=fixedSize)
      self.setFixedWidth(textWidth)
    self.setReadOnly(readOnly)

  def setText(self, text):
    super().setText(text)
    # show the beginning of the text if it is too long
    self.setCursorPosition(0)

######################################################################

class TextLabel(QLabel):
  def __init__(self, text='', color=None,
               fixedSize=False, alignment=Qt.AlignLeft,
               sunken=False, parent=None):
    super().__init__(text, parent=parent)
    self.setAlignment(alignment)
    if color:
      self.setStyleSheet(f"color: {color};")
    if fixedSize and text:
      textWidth, textHeight = computeTextSize(self.font(), text=text)
      self.setFixedSize(textWidth, textHeight)
    if sunken:
      self.setFrameShape(QFrame.Box)
      self.setFrameShadow(QFrame.Sunken)

######################################################################

class ClickableLabel(QLabel):
  clicked = Signal()

  def __init__(self, parent=None):
    super().__init__(parent=parent)
    self.setClickable(True)

  def setClickable(self, clickable):
    self.clickable = clickable
    self.setCursor(Qt.PointingHandCursor if clickable else Qt.ArrowCursor)

  def mousePressEvent(self, event):
    if self.clickable and event.button() == Qt.LeftButton:
      self.clicked.emit()
    else:
      super().mousePressEvent(event)

######################################################################

class BaseDialog(QDialog):
  def __init__(self, text, buttons,
               default=None, parent=None):
    """
    A custom MessageBox

    Args:
      text: HTML-formatted text to display
      buttons: List of button labels
      default: index of the deault button
      parent: Parent widget
    """
    super().__init__(parent)

    self.setWindowTitle(APP_NAME)

    self.textLabel = self._setupText(text)
    buttonLayout = self._setupButtons(buttons, default)

    self.layout = QVBoxLayout(self)
    self.layout.addWidget(self.textLabel, 2, Qt.AlignCenter)
    self.layout.addItem(QSpacerItem(10, 10, QSizePolicy.Fixed,
                               QSizePolicy.Fixed))
    self.layout.addLayout(buttonLayout, 1)

    self.setLayout(self.layout)

    self.setModal(True)

  def _setupText(self, text):
    palette = QApplication.palette()
    self.setStyleSheet(f"""
      QLabel {{
        border: 2px solid {palette.color(QPalette.Mid).name()};
        border-radius: 5px;
        background-color: {palette.color(QPalette.Base).name()};
        color: {palette.color(QPalette.Text).name()};
        padding: 5px;
       }}
       """)
    label = QLabel()
    label.setTextFormat(Qt.RichText)
    label.setOpenExternalLinks(True)
    label.setText(text)
    label.setAlignment(Qt.AlignTop| Qt.AlignHCenter)
    label.setSizePolicy(expandingSizePolicy)

    return label

  def _setupButtons(self, buttons, default):
    buttonLayout = QHBoxLayout()
    buttonLayout.setSizeConstraint(QLayout.SetMinimumSize)
    buttonLayout.addStretch(1)

    self.button_list = []
    for index, buttonText in enumerate(buttons):
      button = QPushButton(buttonText)
      button.setSizePolicy(fixedSizePolicy)
      if buttonText.lower() == 'ok':
        button.setDefault(True)
        button.setFocus()
      if buttonText.lower() == 'cancel':
        button.clicked.connect(self.reject)
      else:
        button.clicked.connect(lambda checked,
                               idx=index: self._onButtonClicked(idx))

      buttonLayout.addWidget(button, Qt.AlignCenter)
      self.button_list.append(button)

    buttonLayout.addStretch(1)

    if default:
      self.button_list[default].setDefault(True)
      self.button_list[default].setFocus()

    return buttonLayout

  def _onButtonClicked(self, index):
    self.selectedButton = index
    self.accept()


class MessageBox(BaseDialog):
  def __init__(self, text, parent=None):
    super().__init__(text, ["Cancel", "Ok"], default=1, parent=parent)


class MessageBoxWithOk(BaseDialog):
  def __init__(self, text, parent=None):
    super().__init__(text, ["Ok"], default=0, parent=parent)

class MessageBoxWithCancel(BaseDialog):
  def __init__(self, text, parent=None):
    super().__init__(text, ["Cancel"], default=0, parent=parent)

class SaveOnQuit(BaseDialog):
  def __init__(self, text, buttons, default=None, parent=None):
    super().__init__(text, buttons, default, parent=parent)

    dontAskCheckbox = QCheckBox("Don't ask again")
    dontAskCheckbox.setChecked(not common.config.getValue('askSaveOnExit'))
    dontAskCheckbox.stateChanged.connect(self._onDontAskChanged)
    self.layout.insertWidget(2, dontAskCheckbox, 1, Qt.AlignCenter)

  def _onDontAskChanged(self, state):
    common.config.setValue('askSaveOnExit', (state == Qt.Checked))

class GotoDialog(BaseDialog):
  def __init__(self, parent, buttons=["Cancel", "Ok"]):
    super().__init__(TEXT_GOTO, buttons, parent=parent)

    self.latLon = QLineEdit()
    self.latLon.setPlaceholderText("48.8534, 2.3488")
    self.latLon.setSizePolicy(expandingSizePolicy)
    self.layout.insertWidget(1, self.latLon, Qt.AlignCenter)

    self.setWindowTitle("Go to...")

  def getLalon(self):
    try:
      latitude, longitude = map(float, self.latLon.text().split(','))
    except:
      latitude, longitude = None, None
    return latitude, longitude

class RenameDialog(BaseDialog):
  def __init__(self, title, name, parent=None):
    super().__init__(TEXT_RENAME, ["Cancel", "Ok"], parent=parent)

    self.name = QLineEdit(name)
    self.name.setMinimumWidth(300)
    self.name.selectAll()
    self.layout.insertWidget(1, self.name)
    self.name.setFocus()

    self.setWindowTitle(title)

  def getName(self):
    return self.name.text().strip()

######################################################################

class Settings(QDialog):
  def __init__(self, startingPage=None, parent = None):
    super().__init__(parent= parent)
    self.mainWindow = QCoreApplication.instance().mainWindow
    self.sections = DEFAULT_CONFIG.keys()
    self.sections = [s for s in self.sections if not s.startswith('_')]

    # overall layout
    self.setWindowTitle("Settings")
    self.layout = QGridLayout(self)
    self.sectionList = QListWidget()
    self.dialogLayout = QStackedLayout()
    self.layout.addLayout(self.dialogLayout,0,1)

    # left panel list
    self.sectionList.addItems(self.sections)
    self.sectionList.setMaximumWidth(
      self.sectionList.sizeHintForColumn(0)
      + self.sectionList.verticalScrollBar().sizeHint().width())
    self.layout.addWidget(self.sectionList,0,0)

    # button bar
    self.okButton = QPushButton('&OK')
    self.okButton.setSizePolicy(fixedSizePolicy)
    self.okButton.clicked.connect(self.accept)
    self.okButton.setDefault(True)
    self.cancelButton = QPushButton('&Cancel')
    self.cancelButton.setSizePolicy(fixedSizePolicy)
    self.cancelButton.clicked.connect(self.reject)
    self.buttonLayout = QHBoxLayout()
    self.buttonLayout.addWidget(self.okButton)
    self.buttonLayout.addWidget(self.cancelButton)
    self.layout.addLayout(self.buttonLayout,1,1)

    # right dialog panels
    self.page = {}
    for s in self.sections:
      widget = QGroupBox(self)
      widget.setSizePolicy(fixedSizePolicy)
      layout = QGridLayout(widget)
      layout.setHorizontalSpacing(1)
      layout.setVerticalSpacing(1)
      self.page[s] = widget
      self.dialogLayout.addWidget(widget)

    page = self.page['LocalStorage']
    self.cacheDir = TextEdit(readOnly=True)
    self.clearCacheButton = QPushButton('C&lear cache')
    self.clearCacheButton.setSizePolicy(fixedSizePolicy)
    self.clearCacheButton.setToolTip(
      "The maps and elevations will be downloaded again when needed")
    self.clearCacheButton.clicked.connect(self.onClearCache)
    self.cacheSize = QLabel()
    cacheLayout = QHBoxLayout()
    cacheLayout.setSpacing(10)
    cacheLayout.addWidget(self.clearCacheButton)
    cacheLayout.addWidget(self.cacheSize, 1)
    self.openLastFile = QCheckBox("Reopen the last file at startup")
    layout = page.layout()
    layout.setVerticalSpacing(5)
    layout.addWidget(QLabel("Cache directory:"), 0, 0)
    layout.addWidget(self.cacheDir, 1, 0)
    layout.addLayout(cacheLayout, 2, 0)
    layout.addWidget(self.openLastFile, 3, 0)
    layout.setRowStretch(4, 2)

    page = self.page['Appearance']
    self.selectedTrackColor = QLineEdit()
    self.unselectedTrackColor = QLineEdit()
    self.trackWidth = QSpinBox()
    self.trackWidth.setRange(1, 50)
    self.markerWidth = QSpinBox()
    self.markerWidth.setRange(1, 50)
    self.mapSource = QComboBox()
    self.mapSource.addItems([MAP_SOURCES[e]['name'] for e in MAP_SOURCES])
    self.mapSource.currentIndexChanged.connect(self.onMapChanged)
    gBox1 = QGroupBox('Track Color')
    layout1 = QGridLayout(gBox1)
    layout1.addWidget(QLabel("Selected: "),0,0)
    layout1.addWidget(self.selectedTrackColor,0,1)
    layout1.addWidget(QLabel("UnSelected: "),1,0)
    layout1.addWidget(self.unselectedTrackColor,1,1)
    gBox2 = QGroupBox('Item widths')
    layout2 = QGridLayout(gBox2)
    layout2.addWidget(QLabel("Track width: "),0,0)
    layout2.addWidget(self.trackWidth, 0, 1)
    layout2.addWidget(QLabel("Marker width: "),1,0)
    layout2.addWidget(self.markerWidth, 1, 1)
    layout = page.layout()
    layout.addWidget(gBox1,     0, 0)
    layout.addWidget(gBox2,     1, 0)
    layout.setRowStretch(5,2)
    layout.setColumnStretch(5,2)

    page = self.page['StartValues']
    self.memorizePosition = QRadioButton("Memorize last position")
    self.memorizePosition.toggled.connect(self.onStartupPositionRadioBox)
    self.lastPosition = QRadioButton("Use default position")
    self.lastPosition.toggled.connect(self.onStartupPositionRadioBox)
    self.labelLat = QLabel("Latitude")
    self.labelLon = QLabel("Longitude")
    self.labelZoom = QLabel("Zoom")
    self.centerLat = QLineEdit()
    validator = QDoubleValidator()
    self.centerLat.setValidator(validator)
    self.centerLon = QLineEdit()
    validator = QDoubleValidator()
    self.centerLon.setValidator(validator)
    self.zoom = QSpinBox()
    self.labelCurrentPos = QLabel("Get current position:")
    self.buttonMapCenter = QPushButton(self)
    self.buttonMapCenter.setText('&Map')
    self.buttonMapCenter.setSizePolicy(fixedSizePolicy)
    self.buttonMapCenter.clicked.connect(self.onGetCenter)
    self.saveAskCheckbox = QCheckBox("Remind to save on exit")
    gBox11 = QGroupBox()
    gBox11.setSizePolicy(fixedSizePolicy)
    layout11 = QGridLayout(gBox11)
    layout11.addWidget(self.labelLat,         0, 1)
    layout11.addWidget(self.labelLon,         0, 2)
    layout11.addWidget(self.labelZoom,        0, 3)
    layout11.addWidget(self.centerLat,        1, 1)
    layout11.addWidget(self.centerLon,        1, 2)
    layout11.addWidget(self.zoom,             1, 3)
    layout11.addWidget(self.labelCurrentPos,  2, 1)
    layout11.addWidget(self.buttonMapCenter,     2, 2)
    gBox1 = QGroupBox()
    layout1 = QGridLayout(gBox1)
    layout1.addWidget(self.memorizePosition, 0, 0)
    layout1.addWidget(self.lastPosition,     1, 0)
    layout1.addWidget(gBox11,                 2, 0)
    gBox2 = QGroupBox('')
    layout2 = QHBoxLayout(gBox2)
    layout2.addWidget(self.saveAskCheckbox)
    layout = page.layout()
    layout.addWidget(gBox1,                 0, 0)
    layout.addWidget(gBox2,                 1, 0)
    layout.setRowStretch(5,2)
    layout.setColumnStretch(5,2)

    page = self.page['Map']
    self.mapSource = QComboBox()
    self.mapSource.addItems([MAP_SOURCES[e]['name'] for e in MAP_SOURCES])
    self.mapSource.currentIndexChanged.connect(self.onMapChanged)
    layout = page.layout()
    layout.addWidget(QLabel("MapSource: "), 0, 0)
    layout.addWidget(self.mapSource, 0, 1)
    layout.setRowStretch(5, 2)
    layout.setColumnStretch(5, 2)

    page = self.page['Elevation']
    self.demSource = QComboBox()
    for key, source in DEM_SOURCES.items():
      self.demSource.addItem(source['label'], key)
    self.demSource.currentIndexChanged.connect(self.onDemSourceChanged)
    self.demDescription = QLabel()
    sourceLayout = QHBoxLayout()
    sourceLayout.setSpacing(10)
    sourceLayout.addWidget(QLabel("Elevation source:"))
    sourceLayout.addWidget(self.demSource, 1)
    self.username = QLineEdit()
    self.username.editingFinished.connect(self.onDemAuthChanged)
    self.password = QLineEdit()
    self.password.editingFinished.connect(self.onDemAuthChanged)
    self.verifyButton = QPushButton('&Verify')
    self.verifyButton.setSizePolicy(fixedSizePolicy)
    self.verifyButton.clicked.connect(self.onVerifyDemAuth)
    self.demRegisterUrlLabel = QLabel()
    self.demRegisterUrlLabel.setOpenExternalLinks(True)
    gBox1 = QGroupBox("1) Register at")
    gBox1.setSizePolicy(fixedSizePolicy)
    layout1 = QGridLayout(gBox1)
    layout1.addWidget(self.demRegisterUrlLabel, 0,0)
    gBox2 = QGroupBox("2) Enter your credentials")
    gBox2.setSizePolicy(fixedSizePolicy)
    layout2 = QGridLayout(gBox2)
    layout2.addWidget(QLabel("Username:"), 0,0)
    layout2.addWidget(self.username, 0,1)
    # self.passwordInput.setEchoMode(QLineEdit.EchoMode.Password)
    layout2.addWidget(QLabel("Password:"), 1,0)
    layout2.addWidget(self.password, 1,1)
    gBox3 = QGroupBox("3) Test your credentials")
    gBox3.setSizePolicy(fixedSizePolicy)
    layout3 = QGridLayout(gBox3)
    layout3.addWidget(self.verifyButton, 0,0)
    self.verifyLayout = QStackedLayout()
    self.verifyLayout.addWidget(TextLabel("Credentials unverified"))
    self.verifyLayout.addWidget(TextLabel("Verifying..."))
    self.verifyLayout.addWidget(TextLabel("Wrong credentials", color='red'))
    self.verifyLayout.addWidget(TextLabel("Credentials verified ",
                                          color='green'))
    self.verifyError = TextLabel("", color='red')
    self.verifyLayout.addWidget(self.verifyError)
    self.verifyLayout.setCurrentIndex(0)
    layout3.addLayout(self.verifyLayout, 0,1)
    # only displayed for the sources that need an account
    self.demAccount = QWidget()
    accountLayout = QVBoxLayout(self.demAccount)
    accountLayout.setContentsMargins(0, 0, 0, 0)
    accountLayout.addWidget(gBox1)
    accountLayout.addWidget(gBox2)
    accountLayout.addWidget(gBox3)
    # keep the same window size for all the sources
    sizePolicy = self.demAccount.sizePolicy()
    sizePolicy.setRetainSizeWhenHidden(True)
    self.demAccount.setSizePolicy(sizePolicy)
    layout = page.layout()
    layout.setVerticalSpacing(10)
    layout.addLayout(sourceLayout, 0,0)
    layout.addWidget(self.demDescription, 1,0)
    layout.addWidget(self.demAccount, 2,0)
    layout.setRowStretch(5,2)
    layout.setColumnStretch(5,2)

    page = self.page['Hiking']
    self.flatSpeed = QDoubleSpinBox()
    self.flatSpeed.setRange(1.0, 10.0)
    self.flatSpeed.setSingleStep(0.1)
    self.flatSpeed.setDecimals(1)
    layout = page.layout()
    layout.addWidget(QLabel("Hiking flat speed (km/h): "), 0, 0)
    layout.addWidget(self.flatSpeed, 0, 1)
    layout.setRowStretch(5, 2)
    layout.setColumnStretch(5, 2)


    self.okButton.clicked.disconnect()
    self.okButton.clicked.connect(self.onAccept) # -> 0

    self.sectionList.currentItemChanged.connect(self.onChangeForm)

    index = self.sections.index(startingPage) if startingPage else 0
    self.sectionList.setCurrentRow(index)
    self.dialogLayout.setCurrentIndex(index)
    self.initValues()

  def onAccept(self):
    self.storeValues()
    super().accept()

  def onChangeForm(self):
    index = self.sectionList.currentRow()
    self.dialogLayout.setCurrentIndex(index)

  def onStartupPositionRadioBox(self):
    checked = self.lastPosition.isChecked()
    self.labelLat.setEnabled(checked)
    self.labelLon.setEnabled(checked)
    self.labelZoom.setEnabled(checked)
    self.centerLat.setEnabled(checked)
    self.centerLat.setEnabled(checked)
    self.centerLon.setEnabled(checked)
    self.zoom.setEnabled(checked)
    self.labelCurrentPos.setEnabled(checked)
    self.buttonMapCenter.setEnabled(checked)

  def onGetCenter(self):
    latLon = self.mainWindow.getCenterLatLon()
    self.centerLat.setText(f"{latLon[0]:.5f}")
    self.centerLon.setText(f"{latLon[1]:.5f}")

  def onMapChanged(self):
    mapKey = [k for k, v in MAP_SOURCES.items()
                 if v['name'] == self.mapSource.currentText()][0]
    mapSource = MAP_SOURCES[mapKey]
    self.zoom.setRange(mapSource['minZoom'], mapSource['maxZoom'])

  def onClearCache(self):
    # the directory is shared by the map and elevation tiles
    QApplication.setOverrideCursor(Qt.WaitCursor)
    self.mainWindow.mapTiles.cache.clear()
    self.updateCacheSize()
    QApplication.restoreOverrideCursor()

  def updateCacheSize(self):
    size = self.mainWindow.mapTiles.cache.getSize()
    self.cacheSize.setText(f"{size/1024/1024:.1f} MB used")
    self.clearCacheButton.setEnabled(size > 0)

  def onDemSourceChanged(self):
    demSource = DEM_SOURCES[self.demSource.currentData()]
    self.demDescription.setText(demSource['description'])
    url = demSource['registerUrl']
    if url:
      self.demRegisterUrlLabel.setText(f"<a href='{url}'> {url}</a>")
    self.demAccount.setVisible(bool(url))
    self.verifyLayout.setCurrentIndex(0)

  def onDemAuthChanged(self):
    self.verifyLayout.setCurrentIndex(0)

  def onVerifyDemAuth(self):
    self.verifyLayout.setCurrentIndex(1)
    QApplication.processEvents()
    error = self.mainWindow.checkDemAuth(self.username.text(),
                                         self.password.text(),
                                         self.demSource.currentData())
    if error == 401:
      self.verifyLayout.setCurrentIndex(2)
    elif error:
      # the credentials may be correct
      if error == 408:
        self.verifyError.setText("Server unreachable")
      else:
        self.verifyError.setText(f"Unable to verify (error {error})")
      self.verifyLayout.setCurrentIndex(4)
    else:
      self.verifyLayout.setCurrentIndex(3)
      # wait 1 second and emulate ok button
      QTimer.singleShot(1000, self.onAccept)

  def initValues(self):

    config = common.config

    # LocalStorage
    self.cacheDir.setText(str(common.cacheDir))
    self.cacheDir.setToolTip(str(common.cacheDir))
    self.updateCacheSize()
    self.openLastFile.setChecked(config.getValue('openLastFileOnStart'))

    # Appearance
    self.selectedTrackColor.setText(
      config.getValue('selectedTrackColor'))
    self.unselectedTrackColor.setText(
      config.getValue('unselectedTrackColor'))
    self.trackWidth.setValue(config.getValue('trackWidth'))
    self.markerWidth.setValue(config.getValue('markerWidth'))

    # StartValues
    self.memorizePosition.setChecked(config.getValue('memorizePosition'))
    self.lastPosition.setChecked(not config.getValue('memorizePosition'))
    self.centerLat.setText(f"{config.getValue('center')[0]:.5f}")
    self.centerLon.setText(f"{config.getValue('center')[1]:.5f}")
    self.zoom.setValue(config.getValue('zoom'))
    mapKey = [k for k, v in MAP_SOURCES.items()
                 if v['name'] == self.mapSource.currentText()][0]
    mapSource = MAP_SOURCES[mapKey]
    self.zoom.setRange(mapSource['minZoom'], mapSource['maxZoom'])
    self.saveAskCheckbox.setChecked(config.getValue('askSaveOnExit'))

    # map
    data = config.getValue('mapSource')
    if data in list(MAP_SOURCES.keys()):
      self.mapSource.setCurrentText(MAP_SOURCES[data]['name'])
    else:
      self.mapSource.setCurrentIndex(0)

    # Elevation
    self.demSource.setCurrentIndex(
      self.demSource.findData(config.getValue('demSource')))
    self.onDemSourceChanged() # no signal if the index is the same
    data = config.getValue('earthdataAuth')
    if data:
      auth = tuple(b64decode(data).decode('utf-8').split(':', 1))
    else:
      auth = ('', '')
    self.username.setText(auth[0])
    self.password.setText(auth[1])

    # Hiking
    self.flatSpeed.setValue(config.getValue('flatSpeed'))

  def storeValues(self):

    config = common.config

    # LocalStorage
    config.setValue('openLastFileOnStart', self.openLastFile.isChecked())

    # Appearance
    config.setValue('selectedTrackColor',
                    self.selectedTrackColor.text())
    config.setValue('unselectedTrackColor',
                    self.unselectedTrackColor.text())
    config.setValue('trackWidth', self.trackWidth.value())
    config.setValue('markerWidth', self.markerWidth.value())

    # StartupExit
    config.setValue('memorizePosition', self.memorizePosition.isChecked() )

    config.setValue('center', [round(float(self.centerLat.text()), 5),
                               round(float(self.centerLon.text()), 5)] )
    config.setValue('zoom', self.zoom.value())
    config.setValue('askSaveOnExit', self.saveAskCheckbox.isChecked())

    # map
    mapKey = [k for k, v in MAP_SOURCES.items()
              if v['name'] == self.mapSource.currentText()][0]
    config.setValue('mapSource', mapKey)

    # Elevation
    config.setValue('demSource', self.demSource.currentData())
    data = self.username.text()+':'+self.password.text()
    data = b64encode(data.encode('utf-8')).decode('ascii')
    config.setValue('earthdataAuth', data)

    # Hiking
    config.setValue('flatSpeed', self.flatSpeed.value())
