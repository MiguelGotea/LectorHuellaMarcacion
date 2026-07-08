#!/bin/bash
# =============================================================================
# setup_vps.sh — Referencia de configuración inicial del VPS (solo documentación)
#
# El flujo correcto de deploy es:
#   1. Crear el repo en GitHub como "LectorHuellaMarcacion"
#   2. Configurar Secrets en GitHub:
#        DO_HOST    = 198.211.97.243
#        DO_USER    = root
#        DO_SSH_KEY = <llave privada SSH del VPS>
#        DO_PATH    = /opt/lector-huella-marcacion
#   3. Push a main → GitHub Actions hace rsync automático al VPS
#   4. PRIMERA VEZ (una sola vez por SSH):
#        ssh root@198.211.97.243
#        bash /opt/lector-huella-marcacion/install/install_nbis.sh
#        bash /opt/lector-huella-marcacion/install/deploy.sh
#   5. Deploys siguientes: solo push a main
# =============================================================================
echo "Ver .github/workflows/deploy.yml para el flujo completo de CI/CD"
echo "Ver install/install_nbis.sh para compilar NBIS"
echo "Ver install/deploy.sh para el primer setup"
