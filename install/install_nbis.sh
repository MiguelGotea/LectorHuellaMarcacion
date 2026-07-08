#!/bin/bash
# =============================================================================
# install_nbis.sh — Compila e instala NBIS (mindtct, bozorth3, nfiq) en Ubuntu
# Ejecutar como root en el VPS: bash install_nbis.sh
# Tiempo estimado: 10-15 minutos
# =============================================================================
set -euo pipefail

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; NC='\033[0m'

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
echo "[1/4] Instalando dependencias..."
apt-get update -qq
apt-get install -y build-essential cmake git libpng-dev libjpeg-dev zlib1g-dev pkg-config
echo "      ✓ Dependencias OK"

# ── Clonar repositorio NBIS ──────────────────────────────────────
echo "[2/4] Descargando NBIS desde GitHub..."
NBIS_DIR="/tmp/nbis_src"
if [ -d "$NBIS_DIR" ]; then
    echo "      Directorio ya existe, usando el existente"
else
    git clone --depth 1 https://github.com/lessandro/nbis.git "$NBIS_DIR"
fi
echo "      ✓ Fuentes descargadas en $NBIS_DIR"

# ── Compilar ─────────────────────────────────────────────────────
echo "[3/4] Compilando NBIS (esto tarda ~10 min)..."
cd "$NBIS_DIR"

# El repo lessandro/nbis usa Makefile autoconf-style
if [ -f "setup.sh" ]; then
    bash setup.sh
fi

# Intentar make config; make it (NBIS estándar)
if [ -f "Makefile" ]; then
    make config 2>&1 | tail -5
    make it    2>&1 | tail -10
    make install 2>&1 | tail -5
else
    # Fallback: CMake si el repo usa eso
    mkdir -p build && cd build
    cmake .. -DCMAKE_INSTALL_PREFIX=/usr/local
    make -j$(nproc)
    make install
fi

echo "      ✓ Compilación completada"

# ── Verificar instalación ─────────────────────────────────────────
echo "[4/4] Verificando instalación..."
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
else
    echo -e "${RED}══════════════════════════════════════════${NC}"
    echo -e "${RED}  ❌ Algunas herramientas no se instalaron ${NC}"
    echo -e "${RED}     Revisar logs arriba para más detalle  ${NC}"
    echo -e "${RED}══════════════════════════════════════════${NC}"

    # Intentar buscar los binarios manualmente
    echo "Buscando binarios en el sistema..."
    find /usr/local /opt -name "mindtct" -o -name "bozorth3" 2>/dev/null | head -5
    exit 1
fi
