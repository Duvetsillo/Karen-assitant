# Salud de las máquinas

- `colector.py`: Datacenter y Casa, cada minuto (`ha-homelab-metrics.timer`). Va en `/usr/local/libexec/ha-homelab-collector.py`.
- `salud_servidor.py`: temperatura y discos. En el servidor de Karen se ejecuta con `--avisar` cada 30 s (`karen-salud.timer`).
- `pc_salud.py`: la PC, cada 20 s (tarea programada «Karen PC Salud»).

Karen y la PC avisan a Home Assistant por un webhook que solo acepta la red de casa. Sus direcciones son privadas:
`/etc/karen-salud.json` y `pc_salud.json`, fuera del repositorio.
