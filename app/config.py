"""
config.py — Variables de entorno para lector-huella-marcacion
"""
import os
from dotenv import load_dotenv
from pathlib import Path

# Cargar .env desde la raíz del proyecto
load_dotenv(Path(__file__).parent.parent / '.env')

# ── Autenticación ──────────────────────────────────────────────
# Token que el VPS presenta ante api.batidospitaya.com
HUELLA_TOKEN_VPS: str = os.environ['HUELLA_TOKEN_VPS']

# Token que api.batidospitaya.com usa para llamar al VPS
HUELLA_TOKEN_API: str = os.environ['HUELLA_TOKEN_API']

# ── Servidor ──────────────────────────────────────────────────
PORT: int = int(os.getenv('PORT', '8889'))

# ── NBIS ──────────────────────────────────────────────────────
# Directorio temporal para archivos intermedios de NBIS
WORK_DIR: str = os.getenv('WORK_DIR', '/tmp/huella_work')

# Umbral de score bozorth3 para considerar coincidencia
MATCH_THRESHOLD: int = int(os.getenv('MATCH_THRESHOLD', '40'))
