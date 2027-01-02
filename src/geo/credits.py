# -*- coding: utf-8 -*-
"""
 HikeCraft
 Copyright (c) 2026 georand
 SPDX-License-Identifier: MIT
 source: https://github.com/georand/hikecraft
"""

from utils import common
from settings import *

def getCredits():
  '''
  credits of the current sources: a line for the map, a line for the elevations
  '''
  mapSource = MAP_SOURCES[common.config.getValue('mapSource')]
  demSource = DEM_SOURCES[common.config.getValue('demSource')]
  elevations = [demSource['attribution']]
  # relief drawn on the map, the source can be the same as for the profile
  if mapSource['elevation'] and mapSource['elevation'] not in elevations:
    elevations.append(mapSource['elevation'])
  return mapSource['attribution'] + '\nElevation data: ' + ' | '.join(elevations)
