#!/bin/sh
# Sube la interfaz a Home Assistant y sube la versión; las pantallas la cogen al recargar.
set -e
cd "$(dirname "$0")"
v=$(( $(sed 's/[^0-9]//g' version.json) + 1 )); printf '{"v":%s}\n' "$v" > version.json
node --check --input-type=module < panel.js
tar cf - panel.js cargador.js version.json dia.webp noche.webp | ssh -T friday-datacenter 'cat > /tmp/casa-h.tar && pct push 101 /tmp/casa-h.tar /tmp/casa-h.tar && rm /tmp/casa-h.tar && pct exec 101 -- bash -c "tar xf /tmp/casa-h.tar -C /opt/stacks/homeassistant/config/www/casa --no-same-owner && rm /tmp/casa-h.tar"'
echo "publicada la versión $v"
