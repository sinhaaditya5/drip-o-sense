# Changelog

## Unreleased

### Added
- Detailed CAD: 79 parts including fasteners, board components, connectors, charging board, button and display lens.
- Check for clashes between every pair of parts. `make cad` now fails if any two overlap.
- Studio renders, labelled views, dimensioned A3 drawing and three charts, all generated.
- Contributing guide, reproducibility guide, issue and pull request templates, CodeQL and Dependabot.

### Fixed
- The load cell overlapped the metal spine by about 4 mm.
- The buzzer passed through the lid.
- The battery was drawn far too small for its stated 3000 mAh. It is now an 18650 cell.
- Stress model: loads and supports now act on the faces that really touch.

### Changed
- Spine safety factor at 5 kg is 4.4 (was 4.6), because the bolt holes are now modelled and the shelf is thicker.
- Lowest 3.3 V rail with an empty 3.2 V cell is 2.8 V (was 2.9 V), after re-running the corrected circuit simulation.
- `blender/scene.py` holds shared helpers only. Renders come from `blender/product.py`.
