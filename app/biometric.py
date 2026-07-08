"""
biometric.py — Wrapper para NBIS: mindtct (extracción) y bozorth3 (matching)

Flujo para ENROLL:
  1. Recibir imagen raw (384x289 escala de grises) en bytes
  2. Convertir a PGM (formato que acepta mindtct)
  3. Ejecutar mindtct → genera archivos .xyt (minucias)
  4. Leer y retornar el contenido .xyt + calidad

Flujo para IDENTIFY:
  1. Extraer minucias de la imagen query (mismo que enroll)
  2. Para cada plantilla candidata: ejecutar bozorth3 con probe + gallery
  3. Retornar el score más alto + índice del candidato
"""

import os
import subprocess
import tempfile
import struct
import logging
from pathlib import Path
from typing import Optional

log = logging.getLogger('biometric')

# Image dimensions for U.are.U 4000B
IMG_WIDTH  = 384
IMG_HEIGHT = 289
IMG_DPI    = 500  # U.are.U 4000B opera a 500 DPI


def _raw_to_pgm(raw_bytes: bytes) -> bytes:
    """
    Convierte bytes crudos (escala de grises 8-bit, 384x289) a formato PGM P5.
    Los primeros 64 bytes son cabecera del dispositivo — deben venir ya descartados.
    """
    if len(raw_bytes) != IMG_WIDTH * IMG_HEIGHT:
        raise ValueError(
            f"Tamaño incorrecto: esperaba {IMG_WIDTH * IMG_HEIGHT} bytes, "
            f"recibí {len(raw_bytes)}"
        )
    header = f"P5\n{IMG_WIDTH} {IMG_HEIGHT}\n255\n".encode()
    return header + raw_bytes


def extract_minutiae(raw_bytes: bytes) -> dict:
    """
    Extrae minucias de una imagen cruda usando mindtct.

    Args:
        raw_bytes: 111,040 bytes del bulk USB con los 64 bytes de cabecera YA descartados
                   (es decir, exactamente 384*289 = 110,976 bytes)

    Returns:
        dict con:
          - xyt: str  — contenido del archivo .xyt de bozorth3
          - calidad: int — calidad NFIQ (0-100, mayor es mejor)
          - error: str | None
    """
    with tempfile.TemporaryDirectory(prefix='huella_') as tmpdir:
        pgm_path  = os.path.join(tmpdir, 'huella.pgm')
        base_path = os.path.join(tmpdir, 'huella')

        # 1. Escribir PGM
        pgm_data = _raw_to_pgm(raw_bytes)
        with open(pgm_path, 'wb') as f:
            f.write(pgm_data)

        # 2. Ejecutar mindtct
        try:
            result = subprocess.run(
                ['mindtct', pgm_path, base_path],
                capture_output=True, text=True, timeout=30
            )
        except FileNotFoundError:
            raise RuntimeError("mindtct no encontrado — ¿NBIS está instalado?")
        except subprocess.TimeoutExpired:
            raise RuntimeError("mindtct tardó más de 30 segundos")

        if result.returncode != 0:
            raise RuntimeError(f"mindtct falló (rc={result.returncode}): {result.stderr}")

        # 3. Leer archivo .xyt
        xyt_path = base_path + '.xyt'
        if not os.path.exists(xyt_path):
            raise RuntimeError(f"mindtct no generó {xyt_path}. stderr: {result.stderr}")

        with open(xyt_path, 'r') as f:
            xyt_content = f.read().strip()

        # 4. Leer calidad desde .qm (quality map) si existe
        calidad = _leer_calidad(base_path)

        minutiae_count = len([l for l in xyt_content.splitlines() if l.strip()])
        log.info(f"mindtct: {minutiae_count} minucias extraídas, calidad={calidad}")

        return {
            'xyt':     xyt_content,
            'calidad': calidad,
            'error':   None,
        }


def _leer_calidad(base_path: str) -> int:
    """
    Lee el puntaje de calidad del archivo .qm que genera mindtct.
    Retorna un valor entre 0 y 100.
    """
    brw_path = base_path + '.brw'
    if os.path.exists(brw_path):
        try:
            result = subprocess.run(
                ['nfiq', base_path + '.pgm'],
                capture_output=True, text=True, timeout=10
            )
            if result.returncode == 0:
                val = int(result.stdout.strip())
                # nfiq retorna 1-5 (1=mejor) → convertir a 0-100
                # 1→95, 2→75, 3→50, 4→25, 5→5
                mapping = {1: 95, 2: 75, 3: 50, 4: 25, 5: 5}
                return mapping.get(val, 50)
        except Exception:
            pass
    return 50  # valor por defecto si no se puede calcular


def match_minutiae(probe_xyt: str, gallery_xytlist: list[str]) -> list[int]:
    """
    Compara una huella (probe) contra una lista de plantillas (gallery) usando bozorth3.

    Args:
        probe_xyt:     contenido XYT de la huella a identificar
        gallery_xytlist: lista de strings XYT de las plantillas enroladas

    Returns:
        Lista de scores (int) en el mismo orden que gallery_xytlist.
        Score >= 40 se considera coincidencia.
    """
    if not gallery_xytlist:
        return []

    scores = []

    with tempfile.TemporaryDirectory(prefix='boz_') as tmpdir:
        # Escribir probe
        probe_path = os.path.join(tmpdir, 'probe.xyt')
        with open(probe_path, 'w') as f:
            f.write(probe_xyt)

        for i, gallery_xyt in enumerate(gallery_xytlist):
            if not gallery_xyt or not gallery_xyt.strip():
                scores.append(0)
                continue

            gallery_path = os.path.join(tmpdir, f'gallery_{i}.xyt')
            with open(gallery_path, 'w') as f:
                f.write(gallery_xyt)

            try:
                result = subprocess.run(
                    ['bozorth3', probe_path, gallery_path],
                    capture_output=True, text=True, timeout=15
                )
                if result.returncode == 0:
                    score_str = result.stdout.strip().split('\n')[-1].strip()
                    score = int(score_str) if score_str.isdigit() else 0
                else:
                    log.warning(f"bozorth3 falló para gallery_{i}: {result.stderr}")
                    score = 0
            except (subprocess.TimeoutExpired, ValueError, FileNotFoundError) as e:
                log.error(f"bozorth3 error gallery_{i}: {e}")
                score = 0

            scores.append(score)

    return scores
