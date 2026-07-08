"""
biometric.py — Wrapper NBIS: mindtct (extracción) y bozorth3 (matching)

Detecta automáticamente la ruta de los binarios NBIS:
  1. En PATH (si el servicio tiene /usr/local/nbis/bin en su entorno)
  2. En /usr/local/nbis/bin (ruta de instalación por defecto)
  3. Fallback: busca en /usr/local/bin
"""

import os
import subprocess
import tempfile
import shutil
import logging

log = logging.getLogger('biometric')

IMG_WIDTH  = 384
IMG_HEIGHT = 289
IMG_BYTES  = IMG_WIDTH * IMG_HEIGHT

# ── Detección automática de binarios NBIS ────────────────────────
_NBIS_SEARCH_DIRS = [
    '/usr/local/nbis/bin',
    '/usr/local/bin',
    '/usr/bin',
]

def _find_tool(name: str) -> str:
    """Devuelve la ruta completa del binario NBIS o lanza RuntimeError."""
    # Primero buscar en PATH normal
    found = shutil.which(name)
    if found:
        return found
    # Luego buscar en directorios conocidos de NBIS
    for d in _NBIS_SEARCH_DIRS:
        candidate = os.path.join(d, name)
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            log.info(f"Herramienta {name} encontrada en {candidate} (fuera de PATH)")
            return candidate
    raise RuntimeError(
        f"'{name}' no encontrado — ¿NBIS está instalado? "
        f"PATH actual: {os.environ.get('PATH', 'vacío')}"
    )

# Cachear rutas al importar el módulo
try:
    MINDTCT  = _find_tool('mindtct')
    BOZORTH3 = _find_tool('bozorth3')
    CWSQ     = _find_tool('cwsq')
    NFIQ     = shutil.which('nfiq') or _find_tool('nfiq') if any(
        os.path.isfile(os.path.join(d, 'nfiq')) for d in _NBIS_SEARCH_DIRS
    ) else None
    log.info(f"NBIS encontrado — mindtct={MINDTCT} bozorth3={BOZORTH3} cwsq={CWSQ} nfiq={NFIQ}")
except RuntimeError as e:
    log.warning(f"NBIS no disponible al importar: {e}")
    MINDTCT = BOZORTH3 = CWSQ = NFIQ = None


def extract_minutiae(raw_bytes: bytes) -> dict:
    """
    Extrae minucias XYT de una imagen cruda 384×289 usando mindtct.
    Returns: {'xyt': str, 'calidad': int}
    """
    if len(raw_bytes) != IMG_BYTES:
        raise ValueError(
            f"Tamaño incorrecto: esperaba {IMG_BYTES} bytes, recibí {len(raw_bytes)}"
        )

    # Resolver ruta en tiempo de ejecución por si PATH cambia
    mindtct_bin = MINDTCT or _find_tool('mindtct')
    cwsq_bin = CWSQ or _find_tool('cwsq')

    with tempfile.TemporaryDirectory(prefix='huella_') as tmpdir:
        raw_path  = os.path.join(tmpdir, 'h.raw')
        wsq_path  = os.path.join(tmpdir, 'h.wsq')
        base_path = os.path.join(tmpdir, 'h')

        with open(raw_path, 'wb') as f:
            f.write(raw_bytes)

        # Convertir RAW a WSQ usando cwsq para que NBIS lo procese correctamente
        cmd_cwsq = [
            cwsq_bin, ".75", "wsq", raw_path,
            "-raw_in", f"{IMG_WIDTH},{IMG_HEIGHT},8,500"
        ]
        try:
            subprocess.run(cmd_cwsq, capture_output=True, text=True, check=True, timeout=10)
        except subprocess.CalledProcessError as e:
            raise RuntimeError(f"cwsq falló (rc={e.returncode}): {e.stderr[:300]}")
        except subprocess.TimeoutExpired:
            raise RuntimeError("cwsq tardó más de 10 segundos")

        try:
            result = subprocess.run(
                [mindtct_bin, wsq_path, base_path],
                capture_output=True, text=True, timeout=30
            )
        except subprocess.TimeoutExpired:
            raise RuntimeError("mindtct tardó más de 30 segundos")

        if result.returncode != 0:
            raise RuntimeError(
                f"mindtct falló (rc={result.returncode}): {result.stderr[:300]}"
            )

        xyt_path = base_path + '.xyt'
        if not os.path.exists(xyt_path):
            raise RuntimeError(f"mindtct no generó .xyt. stderr: {result.stderr[:200]}")

        with open(xyt_path, 'r') as f:
            xyt_content = f.read().strip()

        calidad = _calidad_nfiq(wsq_path)
        n = len([l for l in xyt_content.splitlines() if l.strip()])
        log.info(f"mindtct: {n} minucias extraídas, calidad={calidad}")

        return {'xyt': xyt_content, 'calidad': calidad}


def _calidad_nfiq(pgm_path: str) -> int:
    """Calcula calidad NFIQ (1-5) y la convierte a escala 0-100."""
    if not NFIQ:
        return 50
    try:
        result = subprocess.run(
            [NFIQ, pgm_path],
            capture_output=True, text=True, timeout=10
        )
        if result.returncode == 0:
            v = int(result.stdout.strip())
            return {1: 95, 2: 75, 3: 50, 4: 25, 5: 5}.get(v, 50)
    except Exception:
        pass
    return 50


# ── Matching 1:N ─────────────────────────────────────────────────

def match_minutiae(probe_xyt: str, gallery_xytlist: list) -> list:
    """
    Compara probe contra una lista de plantillas usando bozorth3.
    Retorna lista de scores (int) en el mismo orden que gallery_xytlist.
    Score >= 40 = coincidencia.
    """
    if not gallery_xytlist:
        return []

    bozorth3_bin = BOZORTH3 or _find_tool('bozorth3')
    scores = []

    with tempfile.TemporaryDirectory(prefix='boz_') as tmpdir:
        probe_path = os.path.join(tmpdir, 'probe.xyt')
        with open(probe_path, 'w') as f:
            f.write(probe_xyt)

        for i, gallery_xyt in enumerate(gallery_xytlist):
            if not (gallery_xyt and gallery_xyt.strip()):
                scores.append(0)
                continue

            gallery_path = os.path.join(tmpdir, f'g{i}.xyt')
            with open(gallery_path, 'w') as f:
                f.write(gallery_xyt)

            try:
                result = subprocess.run(
                    [bozorth3_bin, probe_path, gallery_path],
                    capture_output=True, text=True, timeout=15
                )
                if result.returncode == 0:
                    s = result.stdout.strip().split('\n')[-1].strip()
                    scores.append(int(s) if s.isdigit() else 0)
                else:
                    log.warning(f"bozorth3 rc={result.returncode} gallery_{i}")
                    scores.append(0)
            except Exception as e:
                log.error(f"bozorth3 error gallery_{i}: {e}")
                scores.append(0)

    return scores
