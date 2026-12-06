# uzunyx-outline

Efecto de KWin en C++ que dibuja un borde de 1 px (blanco al 25 %, 12 % sin
foco) con esquinas de 14 px alrededor de las ventanas que dibujan su propio
marco (Firefox, Electron, GTK/libadwaita), igual que el contorno de la
decoración uzunyx. Las ventanas con decoración del servidor no se tocan.

Desde 0.5.0 (pedido por el usuario el 2026-12-06) el radio es 14 px, el de la
decoración y el panel, y el efecto **recorta** esas ventanas a 14 px con
`Window::setBorderRadius` (antes solo las que no tenían decoración,
`noBorder`): sus propias esquinas, de unos 8 px, quedan escondidas dentro de
la curva. El recorte también se come la sombra que esas apps dibujan
alrededor (está en la misma superficie), así que el efecto les pone una
propia, igual a la de la decoración (`RectangularShadow`: 28 px, 6 px más
abajo, 50 % con foco y 30 % sin foco): ocho `ImageItem` detrás de la ventana
(esquinas fijas y bordes de 1 px que se estiran), con la imagen calculada
una vez (desenfoque gaussiano, σ = 8,8, sin nada debajo de la ventana). Se
oculta si la ventana ocupa el área de maximizar; las ventanas sin decoración
del mosaico (`noBorder`) van sin sombra, como antes. Comprobado en un KWin y
un Plasma anidados con GTK4, gedit (GTK3), la Calculadora (libadwaita) y
Firefox.

Sin borde: ventanas con decoración del servidor, a pantalla completa o que
ocupan una pantalla entera sin estarlo (juegos, reproductores), menús y
ventanas emergentes, las superficies de `edge-gaps`, las de Plasma (Tsunyx,
KRunner), la pantalla de inicio (`ksplashqml`) y la de salida
(`ksmserver`); estas dos últimas desde 0.2.1 (el splash mostraba el borde).
Desde 0.4.3, tampoco las de la vista de ventanas de `uzunyx-deco` (título
`Uzunyx window view…`): son el fondo difuminado alrededor del panel y el
borde marcaba sus uniones.

## Cómo funciona

No pinta nada por su cuenta: a cada ventana le cuelga un
`OutlinedBorderItem` (el elemento de escena que KWin usa para el contorno de
las decoraciones, como el de Breeze) como hijo de su `WindowItem`. KWin lo
dibuja en vivo junto con la ventana, también dentro de otros efectos
(lámpara mágica, desvanecido) y lo oculta con ella al minimizar.

Se probó antes con un efecto en JavaScript y un shader: no sirve, porque los
efectos JS aplican el shader a una foto fija de la ventana (ver `CLAUDE.md`).

## Versión de KWin

Se compila contra el KWin instalado (`kwin-dev`) y solo carga en esa versión
exacta: KWin compara la versión en el IID del plugin y rechaza los demás sin
fallar. Por eso el paquete depende de esa versión
(`kwin-wayland (>= 4:6.7.4), (<< 4:6.7.4.~)`) y lleva la versión de KWin en
la suya (`0.1.1+kwin6.7.4`). **Tras cada actualización de KWin hay que
volver a compilarlo e instalarlo.**

## Compilar

    sudo apt install --no-install-recommends kwin-dev cmake extra-cmake-modules
    make deb
    sudo apt install ./build/uzunyx-outline_*.deb

Cargarlo sin cerrar sesión (activo por defecto en las siguientes):

    qdbus6 org.kde.KWin /Effects org.kde.kwin.Effects.loadEffect uzunyxoutline

Con el mosaico encendido (`[Script-uzunyxtiling] Mode` en `kwinrc`), la ventana activa lleva 3 px en el acento de la edición (`[Colors:View] DecorationFocus` de `kdeglobals`). `KConfigWatcher` avisa del cambio: `uzunyx-tiling` escribe con `--notify`. Necesita además `libkf6config-dev`.
