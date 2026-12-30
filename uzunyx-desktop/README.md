# uzunyx-desktop

Metapaquete que instala todo Uzunyx (para el instalador o la ISO).

- **Depends:** temas globales Akane y Sora (`uzunyx-lookandfeel`) con su
  esquema de color, decoración, tema de Plasma, botones, iconos Kora y
  fondos; `uzunyx-editions`, `edge-gaps`, `uzunyx-lockkeys`,
  `uzunyx-shortcuts` y `tsunyx-launcher`. También `xdg-user-dirs` (0.1.17), que crea
  Documentos, Descargas y las demás carpetas del usuario: en Debian solo llega como
  recomendado de GLib, y la ISO se arma sin recomendados.
  Y `systemd-zram-generator` (0.1.18, decidido con el usuario el 2026-11-08) con
  `zram/uzunyx.conf` en `/usr/lib/systemd/zram-generator.conf.d/`: swap comprimido en la
  RAM (la mitad, 8 GiB como máximo, zstd) con prioridad sobre el archivo de intercambio
  que propone el instalador. Se cambia en `/etc/systemd/zram-generator.conf`.
  Desde 0.1.26, `sysctl/60-uzunyx-inotify.conf` en `/usr/lib/sysctl.d/`:
  `fs.inotify.max_user_instances = 8192` (el kernel trae 128 y el «Aumentar el límite» de
  KDE escribe 256 en `50-kde-inotify-survey-*.conf`; con unas veinte sesiones de Claude Code,
  5 cada una, KDE avisaba de «Baja capacidad de instancias de inotify»). Va después del de
  KDE para ganarle; el `postinst` lo aplica con `sysctl --system`.
  Desde 0.1.28, el `postinst` genera el idioma de `/etc/default/locale` si falta: hasta
  la ISO 0.2.3, Calamares dejaba sin generar cualquiera que no fuera es_UY, es_ES o en_US.
- **Recommends** (apt los instala por defecto, pero se pueden quitar sin
  llevarse el resto): los efectos y plugins de KWin en C++ (`uzunyx-outline`,
  `uzunyx-openclose`, `uzunyx-genie`, `uzunyx-altguard`, `uzunyx-maxgesture`, `uzunyx-kbdlight`), que van fijados a una versión de
  KWin y hay que quitarlos o recompilarlos cuando KWin se actualiza; la
  pantalla de arranque (`uzunyx-plymouth`) y GRUB (`uzunyx-grub`), que
  cambian cómo arranca el PC.

Los paquetes están en el repositorio APT de Uzunyx (`https://dl.uzunyx.com/repo`,
ver `uzunyx-archive-keyring`), que `uzunyx-installer` y la ISO dejan configurado.
Para probar los que se construyen aquí (`make deb` en cada carpeta, y Tsunyx en
su propio repositorio, al lado de este):

    sudo apt install ./uzunyx-desktop/build/uzunyx-desktop_*_all.deb \
        ./*/build/*.deb ../tsunyx-launcher/build/*.deb

Desde 0.1.21 trae Flatpak y su backend de Discover, y agrega Flathub para todo el sistema
al instalarse (`postinst`). Hace falta conexión; sin ella, lo vuelve a intentar en la
próxima actualización del paquete.

Desde 0.1.22 el `postinst` devuelve `/` a `root:root` con `0755` si no lo está: las
instalaciones desde las ISO hasta la 0.2.2 tenían `/` del primer usuario con `0777`
(ver `uzunyx-iso`). Con eso `systemd-tmpfiles` se negaba a crear `/tmp/.ICE-unix`,
`ksmserver` se caía y la pantalla de carga esperaba 30 s.

Desde 0.1.23 también quita lo que el instalador de la ISO dejaba en el sistema instalado,
fuera de todo paquete, si Calamares ya no está: sobre todo la acción de polkit que dejaba
al usuario activo ejecutar `/usr/libexec/uzunyx-calamares` como root sin contraseña
(revisión del 2026-11-15). La ISO 0.2.2 ya no lo deja (`calamares-sources-final`).
