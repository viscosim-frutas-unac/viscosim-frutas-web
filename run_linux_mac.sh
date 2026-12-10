#!/usr/bin/env bash
# ViscoSim-Frutas Web - inicio en Linux o macOS (requiere Python 3.10 o superior)
cd "$(dirname "$0")"
python3 -m pip install -r requirements.txt
python3 -m streamlit run app.py --server.address 0.0.0.0 --server.port 8501
