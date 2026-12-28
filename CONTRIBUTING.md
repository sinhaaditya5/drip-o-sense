# Contributing

Thanks for helping. This is an unvalidated prototype, **not a medical device**. Never test it on a patient.

## Set up
```bash
make install   # needs uv and Node 24
make test
```
`make help` lists every stage. External tools and outputs are in [docs/REPRODUCIBILITY.md](docs/REPRODUCIBILITY.md).

## Rules
- **One source of truth.** Pins, thresholds and dimensions live in `design/params.json`. Do not copy them elsewhere.
- **Do not edit generated files.** Change the source, then re-run the stage: `docs/RESULTS.md`, `results/`,
  `docs/assets/`, `hardware/cad/*.step`.
- **Alarm changes need a test** in `firmware/test/` and a fresh `make sims`.
- **Say "simulated"** wherever a number was not measured on hardware.
- Do not describe the device as certified, clinically tested or safe for patient use.
- No secrets and no patient information in code, issues or logs.

## Pull requests
Branch from `main`, keep one topic per pull request, and use prefixes such as `feat:`, `fix:` and `docs:`.

The repository has no licence yet, so all rights are reserved. Ask the team lead before contributing anything substantial.
