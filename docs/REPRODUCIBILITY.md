# Reproducing everything

Each stage reads `design/params.json` or the output of an earlier stage. Nothing in `results/` or `docs/assets/` is
edited by hand, except the app screenshots in `docs/assets/app/`.

| Stage | Command | Needs | Writes |
|---|---|---|---|
| Set up | `make install` | uv, Node 24 | `.venv`, `node_modules` |
| Tests | `make test` | g++, Node 24 | |
| CAD and drawing | `make cad` | build123d | `hardware/cad/`, `docs/assets/drawing/` |
| Simulations | `make sims` | mosquitto, ngspice, CalculiX (`ccx`) | `results/`, two charts |
| Report and charts | `make report` | Python | `docs/RESULTS.md`, `docs/assets/charts/` |
| Renders and GIF | `make renders` | Blender 5.x, ffmpeg | `docs/assets/`, `blender/drip_sense.blend` |
| Deck, video | `make deck`, `make video` | ffmpeg; `make renders` first | `deliverables/` |
| ESP32 build, emulator | `make firmware`, `make qemu` | ESP-IDF 5.5, `qemu-xtensa` | `build/`, `results/qemu.json` |

## Notes
- Set the Blender path if yours differs: `make renders BLENDER=/path/to/blender`.
- For a quick look, render at half size and low quality:
  `blender -b --factory-startup -P blender/product.py -- stills draft`. Add shot names, such as `inside`, to limit it.
- Simulations use fixed random seeds, so `results/accuracy.json` and `results/ward.json` should not change unless the
  code or parameters do.
- Stress results can move slightly with the mesh generator version.
- Renders use the GPU when Blender finds one.
