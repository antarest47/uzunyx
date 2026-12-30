# uzunyx-kbdlight

Plugin de KWin en C++ (`uzunyxkbdlight`, activo por defecto) que enciende las
luces de los teclados iluminados que las tienen conectadas a Bloq Despl.

Muchos teclados iluminados económicos no tienen protocolo propio: su luz sigue
al LED de Bloq Despl. Los mapas de teclado habituales de XKB no le dan ningún
estado a esa tecla, así que en Wayland el LED no se enciende nunca y las luces
tampoco. Visto con un `c0f4:07c0` («USB usb keyboard»).

El plugin enciende ese LED al iniciar la sesión y al conectar un teclado, lo
repone cuando KWin escribe los LED (Bloq Mayús, Bloq Num) y con Bloq Despl lo
apaga o lo enciende. Lo elegido se recuerda en `kwinrc`
(`[UzunyxKeyboardLight] On`). En un teclado común queda encendida la luz de
Bloq Despl; se apaga con la misma tecla.

Es solo el LED: no bloquea ningún modificador y la tecla llega igual a las
apps. Por eso no se usa la opción `scrolllock:mod3` de XKB, que ocupa Mod3 (en
algunas distribuciones, el quinto nivel) y no enciende nada al iniciar. Si el
usuario ya tiene una opción que maneja ese LED (`scrolllock:mod3`,
`grp_led:scroll`), el plugin se aparta en cuanto KWin lo enciende por ella.

No sirve para teclados con protocolo propio (Razer, Corsair, Logitech…): para
esos están OpenRGB, OpenRazer o ckb-next.

Para saber si un teclado es de este tipo, sin root (`inputN` sale de
`/sys/class/leds`):

    busctl call org.freedesktop.login1 /org/freedesktop/login1/session/auto \
      org.freedesktop.login1.Session SetBrightness ssu leds inputN::scrolllock 1

Comprobado en un KWin anidado con teclas simuladas (`org_kde_kwin_fake_input`)
y `QT_LOGGING_RULES='uzunyx.kbdlight.debug=true'`. Comprobado por el usuario en su sesión con el `c0f4:07c0` (2026-12-30).

## Versión de KWin

Como `uzunyx-altguard`: se compila contra el KWin instalado (`kwin-dev`), solo
carga en esa versión exacta y el paquete depende de ella. Recompilar y publicar
tras cada actualización de KWin. Necesita
`kwin-dev cmake extra-cmake-modules libdrm-dev pkgconf libkf6config-dev`.

KWin carga sus plugins al iniciar la sesión. En caliente:
`qdbus6 org.kde.KWin /Plugins org.kde.KWin.Plugins.LoadPlugin uzunyxkbdlight`.
