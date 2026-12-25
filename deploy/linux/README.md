# Ultron en Linux

Para Ubuntu Desktop 24.04 o más nuevo (recomendado: 26.04 LTS).

## Instalar

Abre **Terminal** en el escritorio y pega esto, sin `sudo`:

```bash
bash <(wget -qO- https://raw.githubusercontent.com/saidnavarro54321-cpu/OpenUltron/claude/confident-cori-ka4txr/deploy/linux/instalar-ultron.sh)
```

Pide tu clave de Linux una vez y al final dice **LISTO**. Si dice **SE DETUVO**, pega la
misma línea otra vez: sigue donde quedó. La misma línea también lo actualiza.

Luego abre **Ultron** desde el menú de aplicaciones. Se enciende solo cada vez que entras
a tu sesión, y solo escucha en ese equipo (`127.0.0.1:8000`).

## Qué funciona

| Función | Linux |
|---|---|
| Panel, voz, español, modelo local, correo, calendario, recordatorios | Sí |
| Abrir y cerrar apps, archivos, volumen, música, brillo, portapapeles | Sí |
| Bloquear, suspender, reiniciar y apagar (los tres últimos piden un "sí") | Sí |
| Orbe flotante y palabra de activación "Ultron" fuera del panel | No, solo Windows |
| Pilot y clics en ventanas de otras apps; tiempo de uso por app | No, solo Windows |
| Leer la pantalla por voz | Depende del escritorio; con Wayland puede fallar |

La voz de Ultron necesita internet. El modelo que piensa corre en el equipo.

## Órdenes útiles

```bash
systemctl --user restart ultron      # reiniciar
systemctl --user stop ultron         # apagar
journalctl --user -u ultron -n 50    # ver qué pasó
```

Las claves opcionales van en `~/.openjarvis/cloud-keys.env`, nunca en el repo.
