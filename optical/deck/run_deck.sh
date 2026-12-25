#!/bin/bash
# usage: run_deck.sh DECK LAYOUT OUTDIR PDK_GDS_DIR PDK_LAYERS [PDK_TECH_PY ...]   (inside lab-sbx)
python3 "$1" "$2" "$3" --pdk-gds-dir "$4" --pdk-layers "${@:5}"; echo "deck rc=$?"
