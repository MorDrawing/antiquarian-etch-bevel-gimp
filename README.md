# Antiquarian Etch Bevel

A GIMP 3.2 plugin that adds a Photoshop/Krita-style Bevel & Emboss layer effect to RGBA layers, with a chiseled, etched-stone aesthetic suited to vintage typography. Appears under Filters > Layer Styles > Bevel and Emboss...

The bevel is computed in pure Python with NumPy and SciPy. Height map via iterative binary erosion (equivalent to Krita's KisShrinkSelectionFilter), surface normals from Sobel gradients, lighting via dot product against the light vector, split into highlight (Screen) and shadow (Multiply) passes.

## Install

Requires GIMP 3.2+, numpy, scipy.

On Arch: sudo pacman -S python-numpy python-scipy
Otherwise: pip install numpy scipy --break-system-packages

Then:
mkdir -p ~/.config/GIMP/3.2/plug-ins/bevel_emboss_plugin
cp *.py ~/.config/GIMP/3.2/plug-ins/bevel_emboss_plugin/
chmod +x ~/.config/GIMP/3.2/plug-ins/bevel_emboss_plugin/bevel_emboss_plugin.py

Restart GIMP. The filter appears under Filters > Layer Styles > Bevel and Emboss...

## Credits

Algorithm derived from Krita's kis_ls_bevel_emboss_filter.cpp by Dmitry Kazakov, gimp_bump_map.cpp (Federico Mena Quintero, Jens Lautenbacher, Sven Neumann, 1997), and the LayerFX GIMP plugin by Jonathan Stipe (2008).

## License

GPL-2.0-or-later — same as Krita. See LICENSE.
