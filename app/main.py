"""
main.py — FastAPI: servicio biométrico lector-huella-marcacion

Endpoints:
    POST /api/enroll      Extrae minucias de imagen, retorna XYT + calidad
    POST /api/identify    Extrae minucias y compara contra plantillas enviadas
    GET  /health          Health check
"""

import base64
import logging
from fastapi import FastAPI, HTTPException, Header
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from . import biometric, config

logging.basicConfig(level=logging.INFO)
log = logging.getLogger('main')

app = FastAPI(
    title="Lector Huella Marcación",
    version="1.0.0",
    docs_url=None,
    redoc_url=None,
)


# ── Autenticación ────────────────────────────────────────────────

def _verificar_token(x_huella_token: str | None) -> None:
    """Verifica que el header X-Huella-Token sea válido."""
    token = x_huella_token or ''
    if token not in (config.HUELLA_TOKEN_VPS, config.HUELLA_TOKEN_API):
        raise HTTPException(status_code=401, detail="Token no autorizado")


# ── Modelos ─────────────────────────────────────────────────────

class EnrollRequest(BaseModel):
    """
    imagen_b64: bytes crudos de la imagen (384x289, SIN los 64 bytes de cabecera)
                codificados en base64.
    cod_operario: ID del colaborador (para logging)
    num_muestra: 1, 2 o 3
    """
    imagen_b64: str
    cod_operario: int
    num_muestra: int


class PlantillaItem(BaseModel):
    """Plantilla de un colaborador para comparación en identify."""
    cod_operario: int
    num_muestra: int   # 1, 2 o 3
    xyt: str


class IdentifyRequest(BaseModel):
    """
    imagen_b64: bytes crudos de la imagen (384x289, SIN cabecera), en base64.
    plantillas: lista de todas las plantillas enroladas contra las que comparar.
    umbral: score mínimo para considerar coincidencia (default 40).
    """
    imagen_b64: str
    plantillas: list[PlantillaItem]
    umbral: int = 40


# ── Endpoints ────────────────────────────────────────────────────

@app.post("/api/enroll")
async def enroll(
    body: EnrollRequest,
    x_huella_token: str | None = Header(None, alias="X-Huella-Token"),
):
    """
    Extrae minucias de una imagen de huella.
    No guarda nada — el almacenamiento lo hace el PHP de Hostinger.
    """
    _verificar_token(x_huella_token)

    try:
        raw_bytes = base64.b64decode(body.imagen_b64)
    except Exception:
        raise HTTPException(status_code=400, detail="imagen_b64 no es base64 válido")

    try:
        resultado = biometric.extract_minutiae(raw_bytes)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=str(e))

    log.info(
        f"[enroll] operario={body.cod_operario} muestra={body.num_muestra} "
        f"calidad={resultado['calidad']}"
    )

    return JSONResponse({
        "success":      True,
        "cod_operario": body.cod_operario,
        "num_muestra":  body.num_muestra,
        "xyt":          resultado['xyt'],
        "calidad":      resultado['calidad'],
    })


@app.post("/api/identify")
async def identify(
    body: IdentifyRequest,
    x_huella_token: str | None = Header(None, alias="X-Huella-Token"),
):
    """
    Identifica una huella comparándola contra todas las plantillas enviadas.
    Devuelve el cod_operario con mayor score si supera el umbral.
    Strategy: 1:N — agrupamos por cod_operario y tomamos el mejor score por persona.
    """
    _verificar_token(x_huella_token)

    if not body.plantillas:
        return JSONResponse({
            "success":     True,
            "identificado": False,
            "razon":        "No hay plantillas enroladas",
        })

    try:
        raw_bytes = base64.b64decode(body.imagen_b64)
    except Exception:
        raise HTTPException(status_code=400, detail="imagen_b64 no es base64 válido")

    try:
        probe = biometric.extract_minutiae(raw_bytes)
    except (ValueError, RuntimeError) as e:
        raise HTTPException(status_code=422, detail=str(e))

    # Extraer los XYT de todas las plantillas
    gallery_xyt   = [p.xyt for p in body.plantillas]
    scores_raw    = biometric.match_minutiae(probe['xyt'], gallery_xyt)

    # Agrupar scores por cod_operario (máximo score por persona)
    mejores: dict[int, int] = {}
    for plantilla, score in zip(body.plantillas, scores_raw):
        cod = plantilla.cod_operario
        if cod not in mejores or score > mejores[cod]:
            mejores[cod] = score

    # Encontrar el mejor candidato global
    if not mejores:
        mejor_cod, mejor_score = None, 0
    else:
        mejor_cod  = max(mejores, key=mejores.get)
        mejor_score = mejores[mejor_cod]

    umbral = body.umbral if body.umbral else config.MATCH_THRESHOLD

    log.info(
        f"[identify] probe_calidad={probe['calidad']} "
        f"mejor_candidato={mejor_cod} score={mejor_score} umbral={umbral}"
    )

    if mejor_score >= umbral and mejor_cod is not None:
        return JSONResponse({
            "success":      True,
            "identificado": True,
            "cod_operario": mejor_cod,
            "score":        mejor_score,
            "calidad_probe": probe['calidad'],
        })
    else:
        return JSONResponse({
            "success":      True,
            "identificado": False,
            "score_maximo": mejor_score,
            "umbral":       umbral,
            "calidad_probe": probe['calidad'],
        })


@app.get("/health")
async def health():
    """Health check para monitoreo."""
    return JSONResponse({"status": "ok", "service": "lector-huella-marcacion"})
