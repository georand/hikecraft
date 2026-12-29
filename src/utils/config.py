# -*- coding: utf-8 -*-
"""
 HikeCraft
 author: georand
 source: https://github.com/georand/hikecraft
 date: 2026
"""

from os import mkdir as os_mkdir
from os.path import join as ospath_join,  exists as ospath_exists
from  configparser import ConfigParser
import uuid
from pathlib import Path

from utils import common
from settings import *

class Config(ConfigParser):
  def __init__(self, configDir, configFile):
    super().__init__(interpolation=None) # allow '%' in the file paths

    self.configPath = ospath_join(configDir,configFile)
    if (not self.checkConfigDir(configDir)
        or not self.loadConfig(self.configPath)):
      self.setFromDict(DEFAULT_CONFIG)
      self.saveConfig(self.configPath)
    elif not self.check():
      # e.g. new keys after an update: keep the existing values
      self.addMissingValues(DEFAULT_CONFIG)
      self.saveConfig(self.configPath)

  def getSections(self):
    return self.sections()

  def getAsDict(self, flat = False):
    configDict = {}
    for section in self.sections():
      configDict[section] = {}
      value = None
      for k, v in self.items(section):
        configDict[section][k] = self.convertValue(v)
    return configDict

  def getValue(self, key, sections=None):
    ''' get the key value in a list of sections
        if section is empty then look into all the sections
        return the first found key value
    '''

    if not sections:
      sections = self.sections()

    for section in sections:
      for k, v in self.items(section):
        if k == key.lower():
          return self.convertValue(v)
    return None

  def setValue(self, key, value):
    # assuming unique keys among sections
    key = key.lower()
    for section in self.sections():
      for k, v in self.items(section):
        if k == key:
          if isinstance(value, list) or isinstance(value, tuple):
            self[section][key] = ', '.join(map(str, value))
          else:
            self[section][key] = str(value)

  def setFromDict(self, configDict: dict):
    for section in configDict.keys():
      if not section in self.sections():
        self.add_section(section)
      for key, value in configDict[section].items():
        self[section][key] = str(value)

  def addMissingValues(self, configDict: dict):
    for section, values in configDict.items():
      if not section in self.sections():
        self.add_section(section)
      for key, value in values.items():
        if not key in self[section]:
          self[section][key] = str(value)

  def check(self):
    for s, v in DEFAULT_CONFIG.items():
      if not s in self.sections():
        return False
      for k, v in DEFAULT_CONFIG[s].items():
        if not k in self[s]:
          return False
    return True

  def checkConfigDir(self, path):
    if  ospath_exists(path):
      return True
    else:
      try:
        os_mkdir(path)
      except:
        common.logger.error("Unable to create dir: {path}")
    return False

  def loadConfig(self, fileName):
    try:
      with open(fileName, 'r') as configfile:
        self.read_file(configfile)
    except:
      return False
    else:
      return True

  def saveConfig(self, fileName = None):
    if not fileName:
      fileName = self.configPath
    try:
      with open(fileName, 'w') as configfile:
        self.write(configfile)
    except:
      return False
    else:
      return True

  def convertValue(self, s):
    '''
      split the string in elements using ',' as separator
      convert the elements to numbers if applicable
      return a list of the elements or the element if no separator
    '''
    items = s.split(',')
    r=[]
    for e in items:
      e = e.strip()
      v = e
      if e.lower() in ['yes', 'on', 'true']:
        v  =  True
      elif e.lower() in ['no', 'off', 'false']:
        v =  False
      elif e.isnumeric():
        v = int(e)
      else: # try float conversion
        try:
          v = float(e)
        except:
          pass
      r.append(v)

    if len(r) == 1:
      r = r[0]

    return r
