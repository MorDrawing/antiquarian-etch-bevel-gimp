# SPDX-License-Identifier: GPL-2.0-or-later
#
# Antiquarian Etch Bevel — Bevel & Emboss layer style for GIMP 3.2
# Copyright (C) 2026 MoribundMurdoch
#
# Algorithm derived from Krita's kis_ls_bevel_emboss_filter.cpp
# Copyright (C) 2014 Dmitry Kazakov
# and the LayerFX GIMP plugin (2008) by Jonathan Stipe.
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 2 of the License, or
# (at your option) any later version.

#!/usr/bin/env python3
"""
ls_engine.py — Bevel & Emboss, Chisel Hard
Pure Python/NumPy implementation, runs inside GIMP via GEGL buffer I/O.
"""
import gi, math
gi.require_version('Gimp', '3.0')
gi.require_version('Gegl', '0.4')
from gi.repository import Gimp, Gegl

import numpy as np
from scipy.ndimage import gaussian_filter, sobel, binary_erosion

LOG = __import__('os').path.expanduser("~/.config/GIMP/3.2/bevel_debug.log")
def log(msg):
    with open(LOG, "a") as f:
        f.write(msg + "\n")

# ---------------------------------------------------------------------------
# GEGL buffer ↔ numpy
# ---------------------------------------------------------------------------

def buf_to_numpy(buf, w, h):
    """Read a GEGL buffer as numpy RGBA uint8 array (h, w, 4)."""
    rect = Gegl.Rectangle()
    rect.x, rect.y, rect.width, rect.height = 0, 0, w, h
    data = buf.get(rect, 1.0, "R'G'B'A u8", Gegl.AbyssPolicy.NONE)
    return np.frombuffer(bytes(data), dtype=np.uint8).reshape(h, w, 4).copy()

def numpy_to_buf(arr, buf, w, h):
    """Write a numpy RGBA uint8 array to a GEGL buffer."""
    rect = Gegl.Rectangle()
    rect.x, rect.y, rect.width, rect.height = 0, 0, w, h
    buf.set(rect, "R'G'B'A u8", arr.astype(np.uint8).tobytes())

# ---------------------------------------------------------------------------
# Chisel Hard bevel — exact algorithm from bevel_app.py (verified)
# ---------------------------------------------------------------------------

def compute_bevel(rgba, size, soften, angle, altitude, depth,
                  hi_opacity, sh_opacity):
    h, w = rgba.shape[:2]
    alpha = rgba[:, :, 3].astype(np.float32) / 255.0

    # Iterative erosion = sharp linear ramp height map (chisel)
    height = np.zeros((h, w), dtype=np.float32)
    current = alpha > 0.5
    struct = np.ones((3, 3), dtype=bool)
    for i in range(size):
        if not current.any():
            break
        height[current] = (i + 1) / size
        current = binary_erosion(current, structure=struct)

    if soften > 0:
        height = gaussian_filter(height, sigma=soften / 4.0)

    # Surface normals from Sobel (matches gimp_bump_map.cpp)
    depth_scale = depth / 50.0
    gx = sobel(height, axis=1) * depth_scale
    gy = sobel(height, axis=0) * depth_scale
    denom = np.sqrt(gx**2 + gy**2 + 1.0)
    nx, ny, nz = gx/denom, gy/denom, 1.0/denom

    # Light vector
    az  = math.radians(angle)
    alt = math.radians(altitude)
    lx  =  math.cos(az) * math.cos(alt)
    ly  = -math.sin(az) * math.cos(alt)
    lz  =  math.sin(alt)

    lighting = np.clip(nx*lx + ny*ly + nz*lz, 0.0, 1.0) * alpha

    # Krita's HighlightsFetchOp / ShadowsFetchOp split
    hi_map = np.clip((lighting - 0.5) * 2.0, 0.0, 1.0) * hi_opacity
    sh_map = np.clip((0.5 - lighting) * 2.0, 0.0, 1.0) * sh_opacity
    hi_map = hi_map[:, :, np.newaxis]
    sh_map = sh_map[:, :, np.newaxis]

    src = rgba[:, :, :3].astype(np.float32) / 255.0
    al  = rgba[:, :, 3:4].astype(np.float32) / 255.0

    # Screen highlight, Multiply shadow
    hi_rgb = np.clip(1.0 - (1.0 - src) * (1.0 - hi_map), 0.0, 1.0)
    sh_rgb = np.clip(src * (1.0 - sh_map),                0.0, 1.0)

    hi_rgba = np.concatenate([hi_rgb, al], axis=2)
    sh_rgba = np.concatenate([sh_rgb, al], axis=2)

    return ((hi_rgba * 255).astype(np.uint8),
            (sh_rgba * 255).astype(np.uint8))

# ---------------------------------------------------------------------------
# Plugin entry
# ---------------------------------------------------------------------------

def apply_bevel_emboss(drawable, config):
    log("started")
    Gegl.init(None)

    size       = int(config['size'])
    soften     = int(config['soften'])
    angle      = float(config['angle'])
    altitude   = float(config['altitude'])
    depth      = int(config['depth'])
    hi_opacity = config['highlight_opacity']
    sh_opacity = config['shadow_opacity']

    image     = drawable.get_image()
    w         = drawable.get_width()
    h         = drawable.get_height()
    _, ox, oy = drawable.get_offsets()
    pos       = image.get_item_position(drawable)

    rgba = buf_to_numpy(drawable.get_buffer(), w, h)
    log("pixels read: %dx%d" % (w, h))

    hi_arr, sh_arr = compute_bevel(rgba, size, soften, angle, altitude, depth,
                                    hi_opacity, sh_opacity)
    log("bevel computed")

    hi_layer = Gimp.Layer.new(image, "bevel-hi", w, h,
                              Gimp.ImageType.RGBA_IMAGE, 100.0,
                              Gimp.LayerMode.NORMAL)
    image.insert_layer(hi_layer, None, pos)
    hi_layer.set_offsets(ox, oy)
    numpy_to_buf(hi_arr, hi_layer.get_buffer(), w, h)
    hi_layer.update(0, 0, w, h)
    log("hi layer written")

    sh_layer = Gimp.Layer.new(image, "bevel-sh", w, h,
                              Gimp.ImageType.RGBA_IMAGE, 100.0,
                              Gimp.LayerMode.NORMAL)
    image.insert_layer(sh_layer, None, pos)
    sh_layer.set_offsets(ox, oy)
    numpy_to_buf(sh_arr, sh_layer.get_buffer(), w, h)
    sh_layer.update(0, 0, w, h)
    log("sh layer written")

    Gimp.displays_flush()
    log("done")