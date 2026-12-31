# BLDI logo

`generate.py` writes the BLDI logo footprints. Each one shows the name and a
step response on an oscilloscope screen, 17.6 x 13 mm.

- `BLDI_Logo`: a white screen. The letters and the grid are cut out of the ink.
- `BLDI_Logo_Outline`: a white frame, white letters and a white grid on the
  board color.

The gold trace is an opening in the solder mask, with no copper of its own.
The board must have a ground pour under the logo, and a gold finish. The
footprint keeps tracks and vias away from the trace, and lets the pour through.

Regenerate in place with a Python that has KiCad's `pcbnew` module. The font
Track must be installed.

```bash
python3 generate.py ../../footprints/GS_Virtual.pretty
```

The output is deterministic (uuid5), so an unchanged regeneration produces no
diff.
