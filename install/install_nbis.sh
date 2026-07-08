#!/bin/bash
# =============================================================================
# install_nbis.sh — Compila e instala NBIS (mindtct, bozorth3, nfiq) en Ubuntu
# Ejecutar como root en el VPS: bash install/install_nbis.sh
# Tiempo estimado: 15-30 minutos (VPS de 1 vCPU)
#
# Correcciones sobre la versión original:
#   - setup.sh requiere destino como argumento (sin él no genera rules.mak)
#   - Agrega -fcommon en CFLAGS para compatibilidad con GCC 10+ (Ubuntu 24.04)
#   - Instala libx11-dev libxt-dev (requeridas por pcasys)
#   - Log completo en /tmp/nbis_build.log para debugging
#   - PATH persistente via /etc/profile.d/nbis.sh
# =============================================================================
set -euo pipefail

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; NC='\033[0m'

NBIS_DIR="/tmp/nbis_src"
NBIS_INSTALL_DIR="/usr/local/nbis"

echo -e "${YELLOW}══════════════════════════════════════════${NC}"
echo -e "${YELLOW}  Instalando NBIS (mindtct + bozorth3)    ${NC}"
echo -e "${YELLOW}══════════════════════════════════════════${NC}"

# ── Verificar si ya está instalado ───────────────────────────────
if command -v mindtct &>/dev/null && command -v bozorth3 &>/dev/null; then
    echo -e "${GREEN}✓ NBIS ya está instalado${NC}"
    mindtct -version 2>/dev/null || true
    exit 0
fi

# ── Instalar dependencias de compilación ─────────────────────────
echo "[1/5] Instalando dependencias..."
apt-get update -qq
apt-get install -y build-essential cmake git libpng-dev libjpeg-dev zlib1g-dev \
    pkg-config libx11-dev libxt-dev
echo "      ✓ Dependencias OK"

# ── Clonar repositorio NBIS ──────────────────────────────────────
echo "[2/5] Descargando NBIS desde GitHub..."
if [ -d "$NBIS_DIR" ]; then
    echo "      Directorio ya existe, usando el existente"
else
    git clone --depth 1 https://github.com/lessandro/nbis.git "$NBIS_DIR"
fi
echo "      ✓ Fuentes descargadas en $NBIS_DIR"

# ── Configurar entorno de build ───────────────────────────────────
echo "[3/5] Configurando build (setup.sh + rules.mak)..."
cd "$NBIS_DIR"
mkdir -p "$NBIS_INSTALL_DIR"

if [ ! -f rules.mak ]; then
    # setup.sh REQUIERE el directorio destino como argumento; sin él no
    # genera rules.mak y el resto de la compilación falla.
    ./setup.sh "$NBIS_INSTALL_DIR" --64
fi

if [ ! -f rules.mak ]; then
    echo -e "${RED}❌ setup.sh no generó rules.mak. Abortando.${NC}"
    exit 1
fi

# GCC moderno (10+, como el de Ubuntu 24.04) ya no permite por defecto
# variables globales declaradas en múltiples archivos .c (comportamiento
# que el código legacy de NBIS usa). Sin -fcommon, el link falla con
# "multiple definition of ...". Lo agregamos si todavía no está.
if ! grep -q -- '-fcommon' rules.mak; then
    sed -i 's/^\(CFLAGS[[:space:]]*:=[[:space:]]*-O2\)/\1 -fcommon/' rules.mak
fi
grep -q -- '-fcommon' rules.mak && echo "      ✓ -fcommon aplicado en rules.mak"
echo "      ✓ Build configurado"

# ── Compilar ─────────────────────────────────────────────────────
echo "[4/5] Compilando NBIS (esto puede tardar 15-30 min en 1 vCPU)..."
echo "      Log completo en /tmp/nbis_build.log"

make config 2>&1 | tail -5
make it    2>&1 | tee /tmp/nbis_build.log | tail -20
make install 2>&1 | tee -a /tmp/nbis_build.log | tail -20

echo "      ✓ Compilación e instalación completadas"

# ── Agregar al PATH del sistema ───────────────────────────────────
if [ ! -f /etc/profile.d/nbis.sh ]; then
    echo 'export PATH=$PATH:/usr/local/nbis/bin' > /etc/profile.d/nbis.sh
fi
export PATH="$PATH:/usr/local/nbis/bin"

# ── Verificar instalación ─────────────────────────────────────────
echo "[5/5] Verificando instalación..."
FAIL=0
for tool in mindtct bozorth3 nfiq; do
    if command -v "$tool" &>/dev/null; then
        echo -e "      ${GREEN}✓ $tool encontrado: $(which $tool)${NC}"
    else
        echo -e "      ${RED}❌ $tool no encontrado${NC}"
        FAIL=1
    fi
done

if [ $FAIL -eq 0 ]; then
    echo -e "${GREEN}══════════════════════════════════════════${NC}"
    echo -e "${GREEN}  ✅ NBIS instalado correctamente          ${NC}"
    echo -e "${GREEN}══════════════════════════════════════════${NC}"
    echo -e "${YELLOW}Nota: abrí una nueva sesión SSH (o ejecutá 'source /etc/profile.d/nbis.sh')${NC}"
    echo -e "${YELLOW}para que el PATH quede disponible en nuevas shells.${NC}"
else
    echo -e "${RED}══════════════════════════════════════════${NC}"
    echo -e "${RED}  ❌ Algunas herramientas no se instalaron ${NC}"
    echo -e "${RED}     Revisar /tmp/nbis_build.log           ${NC}"
    echo -e "${RED}══════════════════════════════════════════${NC}"
    echo "Buscando binarios en el sistema..."
    find /usr/local /opt -name "mindtct" -o -name "bozorth3" 2>/dev/null | head -5
    exit 1
fi
