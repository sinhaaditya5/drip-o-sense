<div align="center">

<img src="docs/assets/banner.jpg" alt="Drip-Sense: exploded render of the monitor" width="100%">

<br>

[![CI](https://github.com/sinhaaditya5/drip-o-sense/actions/workflows/ci.yml/badge.svg)](https://github.com/sinhaaditya5/drip-o-sense/actions/workflows/ci.yml)
![Status](https://img.shields.io/badge/status-unvalidated%20prototype-b3261e)
![ESP-IDF](https://img.shields.io/badge/ESP--IDF-5.5-e7352c)
![Node](https://img.shields.io/badge/node-24-339933)
![Python](https://img.shields.io/badge/python-3.12-3776AB)

**A clip-on monitor that tells the ward when an IV bag is about to run out.**<br>
Firmware, ward hub, 3D web app, parametric CAD and open-source simulations, from one set of parameters.

[Quickstart](#quickstart) ·
[Results](#results-at-a-glance) ·
[Gallery](#gallery) ·
[Architecture](#architecture) ·
[Deliverables](#deliverables) ·
[Roadmap](#roadmap)

</div>

---

> [!WARNING]
> **Not a medical device.** No hardware has been built or tested. Every result here is simulated.
> Do not use it on a patient, and do not rely on it instead of checking drips.

## Overview

Gravity IV drips are checked by eye. A bag can run dry or stop without anyone noticing. How often this happens in our
target hospitals, and what they would pay to fix it, is **not yet known**.

The bag hangs from a load cell. The device turns weight change into remaining volume, flow rate and time to empty,
shows it locally, sounds a buzzer, and reports to a screen at the nursing station.

| Part | What is here |
|---|---|
| [`firmware/`](firmware) | ESP32 application; alarm logic in plain C++ with host tests |
| [`hub/`](hub) | Ward service: MQTT, SQLite, logins, live events, append-only audit log |
| [`dashboard/`](dashboard) | 3D web app: live ward, exploded device, bed list, history, demo mode |
| [`site/`](site/dripsense_server) | Public website on Serverpod: 3D story, explainer video, demo ward |
| [`hardware/`](hardware) | build123d CAD, STEP, STL, drawing |
| [`blender/`](blender) | Renders and animation |
| [`sim/`](sim) | Drip and sensor model, ward, ngspice, CalculiX, QEMU, end to end |

## Second implementation in this repo

`apps/`, `packages/`, `deploy/` and `start.sh` hold a separate TypeScript monorepo with its own hub, dashboard,
simulator and showcase website. Run it with `./start.sh`. It overlaps with `hub/` and `dashboard/` above, and the
team has not yet chosen which to keep.

## Results at a glance

All **simulated**. Full tables and method: [docs/RESULTS.md](docs/RESULTS.md).

| Test | Result |
|---|---|
| Volume error after 10 minutes, 10 to 250 mL/h | under 1 mL |
| Rate error, 95th percentile, 50 mL/h and above | 2.2 % or less |
| Nearly-empty alarm, 100 runs | none missed |
| 10 beds for 72 hours | 0 of 136 empty alarms missed; 39 blocked lines detected; 0 false alarms |
| Time to flag a blocked line | about 2 minutes at 100 mL/h, **6 minutes at 20 mL/h** |
| Firmware in QEMU; devices to broker to hub | pass |
| Load path at 5 kg | lowest safety factor 4.6 (metal spine) |
| 3.3 V rail at 3.2 V cell | drops to 2.9 V; low-battery alarm fires first, at about 3.4 V |

A model that passes its own targets is not proof. The noise and drift values are assumptions until measured.

## Gallery

| In use | Exploded | Inside |
|:--:|:--:|:--:|
| <img src="docs/assets/renders/in_use.png" alt="Render of the monitor between a pole and an IV bag" width="100%"> | <img src="docs/assets/renders/exploded.png" alt="Exploded render of the parts" width="100%"> | <img src="docs/assets/renders/inside.png" alt="Render with the lid removed" width="100%"> |

| 3D ward (demo data) | Device viewer |
|:--:|:--:|
| <img src="docs/assets/app/ward.jpg" alt="3D ward view with bed list" width="100%"> | <img src="docs/assets/app/device.jpg" alt="Exploded 3D device in the web app" width="100%"> |

| Turntable | One simulated bag |
|:--:|:--:|
| <img src="docs/assets/turntable.gif" alt="Turntable animation" width="100%"> | <img src="docs/assets/charts/fig_run.png" alt="Simulated volume, rate and flags for one bag" width="100%"> |

## Wokwi simulation

The firmware running on a virtual ESP32 in [Wokwi](https://wokwi.com). Wiring, flash image and steps are in [`wokwi/`](wokwi/README.md).

| Monitoring | No flow |
|---|---|
| ![Monitoring](docs/assets/wokwi/monitoring.jpg) | ![No flow](docs/assets/wokwi/no_flow.jpg) |

| Nearly empty | Bag empty |
|---|---|
| ![Nearly empty](docs/assets/wokwi/nearly_empty.jpg) | ![Bag empty](docs/assets/wokwi/bag_empty.jpg) |

The load is a manual slider, so these show that the firmware, display and alarms work together. They say nothing about accuracy, and Wokwi's ESP32 simulator is not open source.

## Architecture

```mermaid
flowchart LR
  subgraph Bed
    L[Load cell + HX711] --> E[ESP32]
    E --> A[OLED, LEDs, buzzer]
  end
  subgraph Ward
    M[Mosquitto] --> S[Hub] --> DB[(SQLite)]
    S --> W[3D web app]
  end
  E -- MQTT/TLS --> M
```

The device alarms on its own. The network only adds a central view, so losing Wi-Fi never silences it.

```mermaid
flowchart LR
  P[design/params.json] --> F[firmware] & C[CAD] & S[simulations]
  C --> B[Blender] & W[web viewer] & FEM[CalculiX]
  F --> S --> R[results/] --> D[report, deck]
```

## Quickstart

```bash
git clone https://github.com/sinhaaditya5/drip-o-sense.git
cd drip-o-sense
make install    # Python and Node dependencies (needs uv and Node 24)
make test       # firmware core, hub, dashboard
make demo       # then open http://localhost:4173/?demo
```

| Command | Does | Needs |
|---|---|---|
| `make sims` | Accuracy, ward, end to end, circuit, structure | mosquitto, ngspice, CalculiX (`ccx`) |
| `make firmware` · `make qemu` | Build and emulate the ESP32 | ESP-IDF 5.5, `qemu-xtensa` |
| `make cad` · `make renders` | CAD, Blender stills and GIF | Blender 5.x, ffmpeg |
| `make report` · `make deck` · `make video` | Results, investor deck, demo video | |

To run the ward for real: start Mosquitto, then in `hub/` run
`DS_PASSWORD=<your password> npm run add-user -- <name> admin` and `npm start`. Build the dashboard first; the hub
serves it at `http://127.0.0.1:8080`. Beds and devices are added through `/api/admin`; there is no screen for it yet.

### Website

Live at [drip-o-sense.kraditya9241.workers.dev](https://drip-o-sense.kraditya9241.workers.dev), with simulated data only.
It is a static build on Cloudflare Workers, set up in [`wrangler.jsonc`](wrangler.jsonc). Pushing does not update it. To deploy:

```bash
npm ci --prefix dashboard
make site
npx wrangler deploy    # needs `npx wrangler login` once
```

## Hardware

| Part | Choice | Pin |
|---|---|---|
| Controller | ESP32-WROOM-32 | |
| Weight sensing | 5 kg load cell, HX711 | DT 19, SCK 18 |
| Display | I2C OLED, SSD1306 | SDA 21, SCL 22 |
| Buzzer, LEDs | Active buzzer via NPN and flyback diode | 25, 26, 27 |
| Button, battery sense | | 33, 34 |

### Fix these before wiring anything

The original concept deck has errors. Do not build from its schematics.

| Problem | Effect | Fix |
|---|---|---|
| Buzzer transistor collector tied to VCC, buzzer across the supply | Buzzer always on; transistor shorts the supply | Buzzer between VCC and collector; emitter to ground |
| Servo capacitors on the PWM line | Signal destroyed | Capacitors between servo VCC and ground only |
| MP1584 step-down fed from 5 V through a diode | Cannot produce a 5 V rail | Higher input, or a boost or power-path design |
| AMS1117 with little headroom | May reset when Wi-Fi draws current | Low-dropout regulator |
| Bill of materials says about ₹2,800 | Listed items add to ₹1,850 and omit the display | Reprice from supplier quotes |

**No automatic clamp.** Stopping a drip can harm a patient, and a clamp makes this a controller with a much heavier
approval burden.

## Deliverables

| File | What it is |
|---|---|
| [Investor deck](deliverables/drip_sense_deck.pptx) | 10 slides; add your team details |
| [Demo video](deliverables/drip_sense_demo.mp4) | 30 seconds, captioned, silent |
| [STEP assembly](hardware/cad/assembly.step) · [drawing](hardware/cad/general_arrangement.dxf) | CAD exchange files |
| [Blender scene](blender/drip_sense.blend) | Source of the renders |
| [Results](docs/RESULTS.md) | Every simulated result and what it changed |

## Roadmap

| Phase | Done when | State |
|---|---|---|
| 1. Prove it | Accuracy measured; 2 hospitals want a pilot | Software ready. **No hardware, no interviews yet** |
| 2. Ward prototype | 5 units run 72 hours with no missed empty-bag alarm | Software and CAD ready. No PCB or units |
| 3. Supervised pilot | Pilot report with missed and false alarm rates | Not started |
| 4. Licensing and sales | Licence granted, first paid installation | [Planned](docs/PHASE_4_PLAN.md) |

India: secondary sources list an electronic gravity-infusion monitor as **Class C** under the Medical Device Rules 2017.
Confirm with CDSCO and a consultant.

## Competition and business

Products already exist: [Dripo](https://www.indiamart.com/proddetail/dripo-smart-infusion-monitor-23397459973.html),
[Accuflow](https://www.indiamart.com/proddetail/accuflow-drip-monitor-2851226703012.html),
[DipDop](https://dipdopsmartcare.com/pages/buy-now), [DripAssist](https://www.shiftlabs.com/dripassist-for-global-health).
Weight-and-ESP32 monitors are a common student project, so the idea is not a moat. A much cheaper device with an
offline ward view is a hypothesis. See [competitors](docs/COMPETITOR_ANALYSIS.md) and
[business model](docs/BUSINESS_MODEL.md).

## Open questions

1. What are the real noise, creep and temperature drift of the chosen load cell?
2. What happens when tubing is tugged or a hand rests on the bag?
3. Is 6 minutes to flag a blocked slow drip acceptable to nurses?
4. How often do bags run dry in target wards, and who would pay?
5. How long does the battery last with Wi-Fi on?

## Claims boundary

| Shown | **Not** claimed |
|---|---|
| Alarm logic behaves as designed on modelled signals | Accuracy on a real bag |
| Firmware boots and alarms in an emulator | That it runs on the physical board |
| Load path has margin in a simplified analysis | That it is safe to hang over a patient |
| Ward software works end to end on one computer | Clinical benefit, safety or approval |

## Documents

[Product](docs/PRD.md) · [MVP scope](docs/MVP_SCOPE.md) · [Technical](docs/TRD.md) ·
[Architecture](docs/SYSTEM_ARCHITECTURE.md) · [Database](docs/DATABASE.md) · [API](docs/API.md) ·
[Security](docs/SECURITY.md) · [Plan](docs/DEVELOPMENT_PLAN.md) · [Phase 4](docs/PHASE_4_PLAN.md)

## Team

**Team Square** · Team Lead: Saba Saeed

| Name | Email |
|---|---|
| Saba Saeed | sabasaid726@gmail.com |
| Aditya | kraditya9241@gmail.com |
| Pritam Singh | pritamsingh.unstoppable@gmail.com |
| Salman Khurshid | salmanksd1@gmail.com |

No licence chosen yet, so all rights are reserved.
