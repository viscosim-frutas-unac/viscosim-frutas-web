@echo off
REM ViscoSim-Frutas Web - inicio en Windows (requiere Python 3.10 o superior)
cd /d %~dp0
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.port 8501
pause
