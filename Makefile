# Makefile for Namma Space Pipeline
# Usage:
#   make env
#   make ingest ROOM=living
#   make crops ROOM=living
#   make sfm ROOM=living
#   make scale ROOM=living
#   make train ROOM=living
#   make cleanup ROOM=living
#   make export ROOM=living
#   make check ROOM=living

PYTHON ?= python
ROOM ?= living

.PHONY: help env ingest crops sfm scale train cleanup export check all

help:
	@echo "Namma Space 360 -> 3DGS Pipeline"
	@echo "  make env                 - Run environment check (Stage 0)"
	@echo "  make ingest ROOM=living  - Panorama ingest & QC (Stage 1)"
	@echo "  make crops ROOM=living   - Equirectangular -> perspective crops (Stage 2)"
	@echo "  make sfm ROOM=living     - Structure from Motion with COLMAP (Stage 3)"
	@echo "  make scale ROOM=living   - Metric scale & gravity alignment (Stage 4)"
	@echo "  make train ROOM=living   - 3D Gaussian Splatting training (Stage 5)"
	@echo "  make cleanup ROOM=living - Scene volume & floater cleanup (Stage 6)"
	@echo "  make export ROOM=living  - Export scene package (Stage 7)"
	@echo "  make check ROOM=living   - Launch Stage 8 orientation check web viewer"

env:
	$(PYTHON) scripts/check_env.py

ingest:
	$(PYTHON) scripts/pipeline.py ingest --room $(ROOM)

crops:
	$(PYTHON) scripts/pipeline.py crops --room $(ROOM)

sfm:
	$(PYTHON) scripts/pipeline.py sfm --room $(ROOM)

scale:
	$(PYTHON) scripts/pipeline.py scale --room $(ROOM)

train:
	$(PYTHON) scripts/pipeline.py train --room $(ROOM)

cleanup:
	$(PYTHON) scripts/pipeline.py cleanup --room $(ROOM)

export:
	$(PYTHON) scripts/pipeline.py export --room $(ROOM)

check:
	$(PYTHON) scripts/pipeline.py check --room $(ROOM)
