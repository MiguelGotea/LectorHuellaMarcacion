#!/bin/bash
# =============================================================================
# deploy.sh — Primer setup del servicio lector-huella-marcacion en el VPS
#
# Ejecutar UNA SOLA VEZ después del primer rsync de GitHub Actions:
#   ssh root@198.211.97.243
#   cd /opt/lector-huella-marcacion
#   bash install/install_nbis.sh   ← instala mindtct + bozorth3 (~15 min)
#   bash install/deploy.sh         ← este script
#
# Los deploys siguientes son automáticos al hacer push a main.
# =============================================================================
set -euo pipefail

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; NC='\033[0m'
APP_DIR="/opt/lector-huella-marcacion"
SERVICE="lector-huella-marcacion"

echo -e "${YELLOW}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${YELLOW}  Primer Setup: Lector Huella Marcación         ${NC}"
echo -e "${YELLOW}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"

# ── Cargar PATH de NBIS si existe ────────────────────────────────
[ -f /etc/profile.d/nbis.sh ] && source /etc/profile.d/nbis.sh

# ── Verificar NBIS ───────────────────────────────────────────────
echo "[1/4] Verificando NBIS..."
if ! command -v mindtct &>/dev/null || ! command -v bozorth3 &>/dev/null; then
    echo -e "      ${RED}❌ NBIS no encontrado.${NC}"
    echo -e "      ${YELLOW}👉 Ejecuta primero: bash install/install_nbis.sh${NC}"
    exit 1
fi
echo -e "      ${GREEN}✓ mindtct: $(which mindtct)${NC}"
echo -e "      ${GREEN}✓ bozorth3: $(which bozorth3)${NC}"


# ── Python venv ──────────────────────────────────────────────────
echo "[2/4] Configurando Python venv..."
cd "$APP_DIR"
if [ ! -d "venv" ]; then
    python3 -m venv venv
    echo "      ✓ venv creado"
fi
venv/bin/pip install --quiet --upgrade pip
venv/bin/pip install --quiet -r requirements.txt
echo -e "      ${GREEN}✓ Dependencias instaladas${NC}"

# ── .env ─────────────────────────────────────────────────────────
echo "[3/4] Verificando .env..."
if [ ! -f "$APP_DIR/.env" ]; then
    cp "$APP_DIR/.env.example" "$APP_DIR/.env"
    echo -e "      ${YELLOW}⚠  .env creado desde .env.example${NC}"
    echo -e "      ${YELLOW}   IMPORTANTE: edita los tokens antes de continuar:${NC}"
    echo -e "      ${YELLOW}   nano $APP_DIR/.env${NC}"
    echo ""
    echo -e "      ${RED}Edita .env ahora y vuelve a ejecutar deploy.sh para continuar.${NC}"
    exit 0
fi
echo -e "      ${GREEN}✓ .env existe${NC}"

# ── Systemd + UFW ────────────────────────────────────────────────
echo "[4/4] Configurando systemd + firewall..."
cp "$APP_DIR/install/systemd/$SERVICE.service" "/etc/systemd/system/$SERVICE.service"
systemctl daemon-reload
systemctl enable "$SERVICE"
systemctl restart "$SERVICE"
sleep 3

if command -v ufw &>/dev/null; then
    ufw allow 8889/tcp >/dev/null 2>&1 || true
    echo -e "      ${GREEN}✓ Puerto 8889 abierto en UFW${NC}"
fi

# ── Health check ─────────────────────────────────────────────────
if systemctl is-active --quiet "$SERVICE"; then
    RESP=$(curl -s -o /dev/null -w "%{http_code}" --max-time 10 http://localhost:8889/health || echo "000")
    if [ "$RESP" = "200" ]; then
        echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
        echo -e "${GREEN}  ✅ Servicio activo y respondiendo             ${NC}"
        echo -e "${GREEN}     http://198.211.97.243:8889/health          ${NC}"
        echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    else
        echo -e "${RED}❌ Health check falló (HTTP $RESP)${NC}"
        journalctl -u "$SERVICE" -n 20 --no-pager
        exit 1
    fi
else
    echo -e "${RED}❌ Servicio no arrancó${NC}"
    journalctl -u "$SERVICE" -n 30 --no-pager
    exit 1
fi
