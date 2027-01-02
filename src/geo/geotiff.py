# -*- coding: utf-8 -*-
"""
 HikeCraft
 Copyright (c) 2026 georand
 SPDX-License-Identifier: MIT
 source: https://github.com/georand/hikecraft
"""

'''
Minimal GeoTIFF reader, for the Copernicus elevation tiles only:
little endian, one float32 band, stored in blocks compressed with deflate
and the floating point predictor

Documentation
https://www.itu.int/itudoc/itu-t/com16/tiff-fx/docs/tiff6.pdf
http://chriscox.org/TIFFTN3d1.pdf (floating point predictor)
'''

from struct import unpack_from, calcsize, error as StructError
from zlib import decompress, error as ZlibError

import numpy as np

# TIFF tags
WIDTH, HEIGHT, BITS, COMPRESSION, SAMPLES = 256, 257, 258, 259, 277
PREDICTOR, BLOCK_WIDTH, BLOCK_HEIGHT = 317, 322, 323
BLOCK_OFFSETS, BLOCK_SIZES, SAMPLE_FORMAT = 324, 325, 339

# the only supported values: deflate, floating point predictor, 1 float32
EXPECTED = {COMPRESSION: 8, PREDICTOR: 3, SAMPLES: 1, BITS: 32,
            SAMPLE_FORMAT: 3}

TYPES = {3: 'H', 4: 'I'} # uint16, uint32

def readTags(data):
  # read the integer tags of the first image (the next ones are overviews)
  if data[:4] != b'II*\x00':
    raise ValueError("not a little endian TIFF file")
  tags = {}
  start, = unpack_from('<I', data, 4)
  nbTags, = unpack_from('<H', data, start)
  for pos in range(start + 2, start + 2 + nbTags*12, 12):
    tag, dataType, count = unpack_from('<HHI', data, pos)
    if dataType in TYPES:
      dataFormat = f'<{count}{TYPES[dataType]}'
      valuePos = pos + 8
      if calcsize(dataFormat) > 4: # too big for the tag: stored elsewhere
        valuePos, = unpack_from('<I', data, valuePos)
      tags[tag] = unpack_from(dataFormat, data, valuePos)
  return tags

def decodeBlock(data, width, height):
  # return a 2D float32 array
  raw = np.frombuffer(decompress(data), np.uint8).reshape(height, width*4)
  # predictor: each byte is stored as the difference with the previous one...
  raw = np.cumsum(raw, axis=1, dtype=np.uint8)
  # ...and each row contains all the 1st bytes of the floats, then the 2nd...
  raw = raw.reshape(height, 4, width).transpose(0, 2, 1)
  return np.ascontiguousarray(raw).view('>f4')[:, :, 0]

def readGeoTiff(filePath):
  '''
  return a 2D int16 array: the values rounded to the nearest integer
  raise ValueError if the file is corrupted or not supported
  '''
  with open(filePath, 'rb') as f:
    data = f.read()
  try:
    tags = readTags(data)
    for tag, value in EXPECTED.items():
      if tags[tag] != (value,):
        raise ValueError(f"TIFF tag {tag} not supported: {tags[tag]}")

    (width,), (height,) = tags[WIDTH], tags[HEIGHT]
    (blockWidth,), (blockHeight,) = tags[BLOCK_WIDTH], tags[BLOCK_HEIGHT]
    corners = [(y, x) for y in range(0, height, blockHeight)
                      for x in range(0, width, blockWidth)]
    result = np.empty((height, width), np.int16)
    for (y, x), offset, size in zip(corners, tags[BLOCK_OFFSETS],
                                    tags[BLOCK_SIZES], strict=True):
      block = decodeBlock(data[offset:offset+size], blockWidth, blockHeight)
      # the blocks overflow on the right and at the bottom
      area = result[y:y+blockHeight, x:x+blockWidth]
      area[:] = np.rint(block[:area.shape[0], :area.shape[1]])
    return result
  except (StructError, ZlibError, KeyError) as e:
    raise ValueError(f"corrupted TIFF file: {e}") from e
