# Lector Huella Marcación

Servicio biométrico 1:N para marcación de personal por huella dactilar.
Usa NBIS (`mindtct` + `bozorth3`) para extracción y matching de minucias.

## Stack
- **FastAPI** + uvicorn (Python 3.12)
- **NBIS** (NIST Biometric Image Software) — compilado en el VPS
- Expuesto en el VPS en `http://198.211.97.243:8889` (solo servidor a servidor)
- Proxy PHP en `api.batidospitaya.com/api/lector_huella/`

## Hardware
Lector **Microsoft Fingerprint Reader** / Digital Persona U.are.U 4000B
- USB VID `0x045e`, PID `0x00bd`
- Captura vía **WebUSB** desde Chrome/Edge
- Driver: WinUSB instalado con Zadig (Windows) o nativo (Linux/Android)

## Endpoints del VPS

| Método | Ruta | Descripción |
|--------|------|-------------|
| `POST` | `/api/enroll` | Extrae minucias XYT de una imagen |
| `POST` | `/api/identify` | Identifica huella contra plantillas |
| `GET` | `/health` | Health check |

## Autenticación
Header `X-Huella-Token` con los tokens definidos en `auth.php` / `.env`.

## Instalación en el VPS

```bash
# 1. Primer push a main → GitHub Actions sincroniza archivos al VPS automáticamente
#    (ver .github/workflows/deploy.yml)

# 2. Una sola vez — compilar NBIS (15-30 min en 1 vCPU)
ssh root@198.211.97.243
bash /opt/lector-huella-marcacion/install/install_nbis.sh

# 3. Primer setup — venv + systemd + firewall
nano /opt/lector-huella-marcacion/.env   # poner tokens reales
bash /opt/lector-huella-marcacion/install/deploy.sh

# 4. Verificar
curl http://localhost:8889/health
# → {"status":"ok","service":"lector-huella-marcacion"}
```

### Notas de compilación NBIS (Ubuntu 22.04 / 24.04)

- **`setup.sh` requiere argumento de destino** — sin `./setup.sh /usr/local/nbis --64` no genera `rules.mak`
- **GCC 10+ / Ubuntu 24.04** — se inyecta `-fcommon` en `rules.mak` para evitar errores de "multiple definition" con código legacy de NBIS
- **`libx11-dev libxt-dev`** — requeridas por el módulo `pcasys` de NBIS
- **Log completo** disponible en `/tmp/nbis_build.log` si algo falla
- **PATH persistente** via `/etc/profile.d/nbis.sh` (nueva sesión SSH para que tome efecto)

## Instalación del driver en Windows (Zadig)

1. Descargar [Zadig](https://zadig.akeo.ie/)
2. Options → List All Devices
3. Seleccionar **Microsoft Fingerprint Reader** (VID_045E, PID_00BD)
4. Seleccionar **WinUSB** como driver de destino
5. Clic en "Replace Driver"

## Imagen PGM

La imagen que captura el lector es:
- **384 × 289 px**, escala de grises 8-bit
- El bulk transfer retorna 111,040 bytes = 64 bytes cabecera + 110,976 imagen
- Se descarta la cabecera antes de enviar al backend

## Herramienta de prueba

`erp.batidospitaya.com/modulos/sucursales/testlectorhuella.php`
- **Sección validación**: conectar lector → capturar → identifica automáticamente
- **Sección enrolamiento**: buscar colaborador → capturar 3 muestras → guardar

## Push rápido

```powershell
# Desde Windows:
.\.scripts\gitpush.ps1 "descripción del cambio"
# Esto hace: git add . → commit → pull --rebase → push
# GitHub Actions despliega automáticamente al VPS.
```

## Notas

- Chrome/Edge obligatorio (WebUSB no soportado en Firefox/Safari)
- HTTPS obligatorio en producción (Hostinger ya tiene SSL)
- Android + adaptador USB-OTG funciona igual que escritorio
