# Drip-Sense. `make help` lists targets.
PY      ?= .venv/bin/python
BLENDER ?= blender
IDF_PATH ?= $(HOME)/esp/esp-idf

.DEFAULT_GOAL := help
.PHONY: art explainer help site install params test sims cad renders video dashboard firmware qemu wokwi report deck demo all

help: ## Show this help
	@grep -E '^[a-z]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "} {printf "  %-10s %s\n", $$1, $$2}'

install: ## Python and Node dependencies
	test -d .venv || uv venv -p 3.12 .venv
	VIRTUAL_ENV=.venv uv pip install -r requirements.txt
	npm ci --prefix hub
	npm ci --prefix dashboard

params: ## Regenerate the firmware parameter header
	$(PY) tools/gen_params.py

test: params ## Firmware core, hub and dashboard tests
	mkdir -p build
	g++ -std=c++17 -Wall -Wextra -Werror -O2 -Ifirmware/components/core/include firmware/components/core/src/monitor.cpp firmware/test/test_monitor.cpp -o build/test_monitor
	./build/test_monitor
	npm test --prefix hub
	npm run typecheck --prefix hub
	npm test --prefix dashboard

cad: ## STEP, STL and drawing (build123d)
	$(PY) hardware/cad/model.py
	$(PY) hardware/cad/sheet.py

sims: cad ## Accuracy, ward, end-to-end, circuit (ngspice) and structure (CalculiX)
	$(PY) sim/accuracy.py
	$(PY) sim/ward.py
	$(PY) sim/e2e.py
	$(PY) sim/spice_run.py
	$(PY) sim/fem/run.py

renders: cad ## Blender stills, animation frames and GIF
	"$(BLENDER)" -b --factory-startup -P blender/product.py -- all
	$(PY) tools/annotate.py
	"$(BLENDER)" -b --factory-startup -P blender/web.py
	ffmpeg -v error -y -framerate 12 -i build/frames/%04d.png -vf "scale=720:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=160[p];[b][p]paletteuse=dither=bayer:bayer_scale=4" docs/assets/turntable.gif

dashboard: ## Build the 3D web app
	npm run build --prefix dashboard

firmware: params ## Build for ESP32
	. $(IDF_PATH)/export.sh && idf.py -C firmware -B build/fw -D SDKCONFIG=$(CURDIR)/build/fw/sdkconfig build

qemu: params ## Boot the firmware in Espressif QEMU
	. $(IDF_PATH)/export.sh && $(PY) sim/qemu_run.py

wokwi: params ## One flash image for the Wokwi simulator (see wokwi/README.md)
	. $(IDF_PATH)/export.sh && idf.py -C firmware -B build/fw-wokwi -D SDKCONFIG=$(CURDIR)/build/fw-wokwi/sdkconfig -D "SDKCONFIG_DEFAULTS=sdkconfig.defaults;sdkconfig.wokwi" build && cd build/fw-wokwi && esptool.py --chip esp32 merge_bin -o drip_sense_wokwi.bin @flash_args && cp drip_sense_wokwi.bin $(CURDIR)/wokwi/

report: sims ## Charts and docs/RESULTS.md from results/*.json
	$(PY) tools/charts.py
	$(PY) tools/report.py

deck: report sims renders ## Investor deck (.pptx)
	$(PY) tools/deck.py

video: renders ## Captioned demo video (needs frames from `make renders`)
	$(PY) tools/video.py

demo: dashboard ## Serve the web app; open http://localhost:4173/?demo
	npm exec --prefix dashboard -- vite preview dashboard --port 4173

all: test sims dashboard renders report deck video ## Everything except the ESP32 builds

art: ## Website illustrations and 3D ward pieces (Blender)
	"$(BLENDER)" -b --factory-startup -P blender/art.py -- final
	"$(BLENDER)" -b --factory-startup -P blender/ward.py
	$(PY) tools/art_webp.py

site: ## Build the public website into site/dripsense_server/web/app
	npm ci
	npm run build --workspace @drip-sense/contracts
	npm run build --workspace @drip-sense/sim-core --workspace @drip-sense/ui
	npm run build:site --prefix dashboard
	npm run build:demo --workspace @drip-sense/dashboard

explainer: ## Website explainer video (Blender + ffmpeg)
	rm -rf build/explainer
	"$(BLENDER)" -b --factory-startup -P blender/explainer.py -- all
	ffmpeg -v error -y -framerate 12 -i build/explainer/%04d.png -c:v libx264 -crf 24 -pix_fmt yuv420p -movflags +faststart dashboard/public/media/explainer.mp4
	ffmpeg -v error -y -i build/explainer/0121.png -q:v 4 dashboard/public/media/explainer.jpg
