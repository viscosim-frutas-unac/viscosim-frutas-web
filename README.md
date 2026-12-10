# ViscoSim-Frutas Web (v2.0.0)

Aplicación web en Python (Streamlit) para evaluar datos de viscosimetría rotacional de mermeladas,
ajustar la dependencia térmica de la viscosidad con la ecuación de Arrhenius y simular escenarios
de proceso. Es la versión para servidor web del cuaderno de Google Colab ViscoSim-Frutas 1.1.0
(FIQ-UNAC, 2026) y reproduce sus resultados (ver `tests/`).

**Aplicación en línea:** https://viscosim-frutas.streamlit.app  
**Código fuente:** https://github.com/viscosim-frutas-unac/viscosim-frutas-web (release v2.0.0)

## Cita
Carranza, R.; Saez, F.; Mejía, V.; Espinoza, I.; De la Cruz, A. (2026). *ViscoSim-Frutas: evaluación de datos
de viscosimetría rotacional y simulación térmica de mermeladas comerciales*. Escuela Profesional de
Ingeniería Química, Facultad de Ingeniería Química, Universidad Nacional del Callao, Callao, Perú.

Versiones de la herramienta: Google Colab 1.1.0 (desarrollo, Anexo A del artículo) · DWSIM (verificación
independiente, Anexo B) · **Web 2.0.0 (este repositorio, producto final)**.

## Contenido
| Archivo | Función |
|---|---|
| `app.py` | Interfaz web (8 módulos) |
| `viscosim/core.py` | Núcleo de cálculo (sin interfaz) |
| `data/Datos_Viscosidad_Mermeladas_UNAC2026.xlsx` | Datos del artículo (hoja «Lecturas») y plantilla |
| `tests/test_reproduccion.py` | Pruebas que comparan con las tablas del artículo |
| `.streamlit/config.toml` | Tema y configuración del servidor |
| `requirements.txt` | Dependencias |
| `run_windows.bat`, `run_linux_mac.sh` | Inicio con doble clic / terminal |
| `Dockerfile` | Despliegue en servidor con Docker |

## Ejecutar en una computadora (local)
1. Instale Python 3.10 o superior (en Windows marque «Add Python to PATH»).
2. Descomprima esta carpeta.
3. Windows: doble clic en `run_windows.bat`. Linux/macOS: `./run_linux_mac.sh`.
4. Se abre el navegador en `http://localhost:8501`.

Manual: `python -m pip install -r requirements.txt` y luego `python -m streamlit run app.py`.

## Ejecutar en un servidor web
- **Servidor propio (Linux):** `python3 -m streamlit run app.py --server.address 0.0.0.0 --server.port 8501`
  y abrir `http://IP-del-servidor:8501` (habilitar el puerto 8501 en el firewall).
- **Docker:** `docker build -t viscosim-web .` y `docker run -p 8501:8501 viscosim-web`.
- **Streamlit Community Cloud (gratuito):** subir la carpeta a un repositorio de GitHub, entrar a
  https://share.streamlit.io, elegir el repositorio y `app.py` como archivo principal, y pulsar *Deploy*.
  Se obtiene un enlace público `https://<nombre>.streamlit.app`.

## Pruebas
`python tests/test_reproduccion.py` (o `python -m pytest -q`).

## Licencia
Código: MIT (archivo `LICENSE`). Datos: CC BY 4.0.
