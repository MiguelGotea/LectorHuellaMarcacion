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
# 1. Clonar repo
mkdir -p /opt/lector-huella-marcacion
cd /opt/lector-huella-marcacion
git clone <repo_url> .

# 2. Ejecutar setup (instala NBIS + venv + systemd + UFW)
bash install/setup_vps.sh

# 3. Configurar .env
cp .env.example .env
nano .env  # poner tokens reales

# 4. Reiniciar servicio
systemctl restart lector-huella-marcacion
```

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

## Notas

- Chrome/Edge obligatorio (WebUSB no soportado en Firefox/Safari)
- HTTPS obligatorio en producción (Hostinger ya tiene SSL)
- Android + adaptador USB-OTG funciona igual que escritorio
