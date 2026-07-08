# Lector Huella Marcación 

Servicio biométrico 1:N para marcación de personal por huella dactilar integrado desde navegadores web (WebUSB).
Usa el paquete de software del Instituto Nacional de Estándares y Tecnología de EE.UU. (**NBIS**) para la extracción de minucias y el emparejamiento biométrico, envuelto en una API FastAPI de alto rendimiento.

## 🚀 Arquitectura y Tecnologías
- **Frontend (WebUSB)**: Control y lectura directa del hardware USB desde Chrome/Edge mediante vanilla JavaScript.
- **Backend (Hostinger PHP)**: Proxy seguro para validación de origen y enrutamiento a la intranet del VPS.
- **Microservicio (DigitalOcean VPS)**: API en FastAPI + uvicorn (Python 3.12).
- **Core Biométrico (NBIS)**:
  - `cwsq`: Compresión optimizada para huellas de RAW 8-bit a formato estándar WSQ.
  - `mindtct`: Localización de crestas y extracción del mapa de minucias (XYT).
  - `bozorth3`: Algoritmo de emparejamiento 1:N.
  - `nfiq`: Calificador oficial de calidad de huellas.

## 🔌 Hardware y Configuración USB
**Lector Soportado**: Microsoft Fingerprint Reader / Digital Persona U.are.U 4000B
- **USB VID**: `0x045e`
- **USB PID**: `0x00bd`

### En Windows (Obligatorio)
Debes reemplazar el driver propietario por **WinUSB** para permitir el acceso por WebUSB:
1. Descargar [Zadig](https://zadig.akeo.ie/).
2. Ir a *Options* → *List All Devices*.
3. Seleccionar **Microsoft Fingerprint Reader** (`VID_045E`, `PID_00BD`).
4. En driver destino, seleccionar **WinUSB**.
5. Clic en **Replace Driver**.

### En Linux/Android
- **Android**: Funciona nativo (Plug & Play) vía adaptador USB-OTG desde Chrome.
- **Linux (ej. Ubuntu)**: Requiere regla udev para permisos: `SUBSYSTEM=="usb", ATTR{idVendor}=="045e", ATTR{idProduct}=="00bd", MODE="0666"`.

---

## 🛠️ Cómo Integrar en Nuevas Herramientas Web

Para reutilizar este lector de huellas en futuros módulos del ERP:

### 1. Parámetros del Lector (WebUSB)
Deberás implementar la conexión WebUSB con estos parámetros exactos:
```javascript
const VENDOR_ID    = 0x045e;
const PRODUCT_ID   = 0x00bd;
const IMG_WIDTH    = 384;
const IMG_HEIGHT   = 289;
const IMG_BYTES    = IMG_WIDTH * IMG_HEIGHT;  // 110,976 bytes (tamaño real de imagen)
const BULK_SIZE    = 0x1b340;                 // 111,040 bytes
const HEADER_SIZE  = 64;                      // 64 bytes de cabecera a descartar
```

### 2. Flujo de Lectura
1. **Conexión**: `navigator.usb.requestDevice(...)`, luego `open()`, `selectConfiguration(1)`, `claimInterface(0)`.
2. **Registro de Estado**: Leer status enviando *Control Transfer IN* (addr: `0x07`).
3. **Modo Espera (Wait)**: Enviar *Control Transfer OUT* con valor `0x10` al registro `0x4e`.
4. **Detectar Dedo**: Escuchar *Interrupt Transfer IN* (endpoint `1`). Cuando retorna `0x0101`, el dedo ha sido colocado.
5. **Captura**: Enviar *Control Transfer OUT* con valor `0x20` al registro `0x4e`.
6. **Descargar Imagen**: Solicitar *Bulk Transfer IN* (endpoint `2`) de `111,040` bytes. 
7. **Limpieza**: Descartar los primeros 64 bytes. Codificar a Base64 el resto (`110,976` bytes). 

### 3. Petición a la API (api.batidospitaya.com)
Manda el base64 a tus scripts de enrolar o identificar de la API. *No llames al VPS directamente desde el navegador, usa el API de Hostinger como intermediario seguro.*
Ejemplo del intermediario:
```php
CURLOPT_HTTPHEADER => [
    'Content-Type: application/json',
    'X-Huella-Token: ' . HUELLA_TOKEN_ERP, // Auth validado de tu lado
],
```

---

## 💻 Instalación en el VPS (DigitalOcean)

### Pasos Iniciales (Única Vez)
Dado que el microservicio requiere la instalación física de **NBIS** a bajo nivel, deberás conectarte por SSH la primera vez.  
*NOTA: Todos los posteriores despliegues de actualización de código se hacen sólos vía GitHub Actions.*

```bash
# 1. Compilar NBIS (15-30 min en 1 vCPU)
ssh root@198.211.97.243
bash /opt/lector-huella-marcacion/install/install_nbis.sh

# 2. Configurar entorno y tokens
nano /opt/lector-huella-marcacion/.env   # Ingresar HUELLA_TOKEN_VPS y HUELLA_TOKEN_API reales

# 3. Primer Deploy (crea venv, systemd, y habilita el puerto 8889)
bash /opt/lector-huella-marcacion/install/deploy.sh

# 4. Verificación
curl http://localhost:8889/health
# → {"status":"ok","service":"lector-huella-marcacion"}
```

### Notas de NBIS
- La pipeline de imágenes incluye ahora conversión **RAW 8-bit → WSQ** vía `cwsq` configurado a 500ppi, eliminando falsos rechazos en la lectura de minucias en comparación a la clásica cabecera PGM plana que daba errores de `mindtct`.
- **`setup.sh` requiere argumento de destino**, por eso usamos `--64` automático.
- Para versiones recientes de Linux, se inyecta `-fcommon` al compilador GCC 10+ para tolerar globals compartidos.
- Se ha enlazado dinámicamente dependencias de X11 necesarias para la subrutina `pcasys`.

## 📦 Despliegue de actualizaciones (CI/CD)
Puedes hacer push normal usando GitHub de escritorio, o a través del script rápido desde PowerShell:
```powershell
.\.scripts\gitpush.ps1 "mensaje descriptivo"
```
Esto dispara la Acción de GitHub que sincroniza los cambios en el droplet y auto-reinicia el servicio de uvicorn respetando el `venv`.

## 📌 Detalles del Flujo Completo
Al invocar `identificar.php` en Hostinger:
1. El script lee el JSON guardado en `Operarios.minucias_huella`.
2. Se serializa la imagen Base64 y todas las huellas al VPS (FastAPI).
3. FastAPI decodifica la imagen entrante, usa `cwsq` para volverlo WSQ, luego extrae las características (minucias) en memoria usando `mindtct`.
4. El extractor computa un Quality Score de 1 al 100% usando el motor `nfiq`.
5. Se corren miles paralelos contra `bozorth3` (1:N)
6. Se devuelve a Hostinger aquél con el algoritmo de match empírico mayor o igual a **40pts**, descartando todos los del umbral inferior.
