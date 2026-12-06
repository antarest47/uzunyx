/*
    SPDX-FileCopyrightText: 2026 emi <285864120+antarest47@users.noreply.github.com>
    SPDX-License-Identifier: GPL-2.0-or-later
*/

#include "uzunyxoutline.h"

#include <effect/effecthandler.h>
#include <effect/effectwindow.h>
#include <scene/borderoutline.h>
#include <scene/imageitem.h>
#include <scene/outlinedborderitem.h>
#include <scene/windowitem.h>
#include <window.h>

#include <KConfigGroup>
#include <KConfigWatcher>

#include <QPainter>
#include <QPainterPath>

#include <array>
#include <cmath>

namespace KWin
{

// Same look as the uzunyx decoration: 1 px, white at 25 % (12 % when
// inactive), following the 14 px rounded corners. The line covers the
// outermost pixel of the window, so its outer edge has the 14 px radius.
static constexpr qreal s_thickness = 1;
// Every window gets it, also the apps that draw their own frame: their own
// corners (8 px in GTK, Firefox, Electron) stay hidden inside the curve.
static constexpr qreal s_radius = 14;
static constexpr qreal s_activeAlpha = 0.25;
static constexpr qreal s_inactiveAlpha = 0.12;
// The active window while the windows are tiled.
static constexpr qreal s_accentThickness = 3;
// Above the shadow and the window contents (both z 0).
static constexpr int s_z = 1;

// Clipping also cuts away the shadow those apps draw around themselves, so
// the effect draws one, like the decoration's RectangularShadow: 28 px
// around, 6 px lower, 50 % (30 % when inactive).
static constexpr int s_shadowSize = 28;
static constexpr int s_shadowOffset = 6;
static constexpr qreal s_shadowActive = 0.5;
static constexpr qreal s_shadowInactive = 0.3;

// The shadow of a rounded square, blurred and 3 px lower, with the window's
// place cut out, in 8 pieces: corners, and 1 px edges that get stretched.
// The square is big enough for its middle to look like a long edge.
static const qreal s_sigma = (s_shadowSize - s_shadowOffset) / 2.5;
static const int s_kernel = int(std::ceil(s_sigma * 3));
static const int s_pad = s_kernel + s_shadowOffset / 2;
static const int s_half = int(s_radius) + s_shadowOffset / 2 + s_kernel;

static const std::array<QImage, 8> &shadowPieces()
{
    static std::array<QImage, 8> pieces;
    if (!pieces[0].isNull()) {
        return pieces;
    }
    const int pad = s_pad, r = int(s_radius), k = s_kernel, off = s_shadowOffset / 2;
    const int core = 2 * s_half + 1;
    const int size = 2 * pad + core;
    QImage mask(size, size, QImage::Format_Alpha8);
    mask.fill(0);
    {
        QPainter p(&mask);
        p.setRenderHint(QPainter::Antialiasing);
        p.setPen(Qt::NoPen);
        p.setBrush(Qt::black);
        p.drawRoundedRect(QRectF(pad, pad + off, core, core), r, r);
    }
    std::vector<double> kernel(2 * k + 1);
    double sum = 0;
    for (int i = -k; i <= k; ++i) {
        sum += kernel[i + k] = std::exp(-i * i / (2 * s_sigma * s_sigma));
    }
    std::vector<double> a(size * size), b(size * size);
    for (int y = 0; y < size; ++y) {
        for (int x = 0; x < size; ++x) {
            a[y * size + x] = mask.constScanLine(y)[x] / 255.0;
        }
    }
    for (int y = 0; y < size; ++y) {
        for (int x = 0; x < size; ++x) {
            double v = 0;
            for (int i = -k; i <= k; ++i) {
                const int xx = x + i;
                if (xx >= 0 && xx < size) {
                    v += a[y * size + xx] * kernel[i + k];
                }
            }
            b[y * size + x] = v / sum;
        }
    }
    QImage shadow(size, size, QImage::Format_ARGB32_Premultiplied);
    for (int y = 0; y < size; ++y) {
        auto *line = reinterpret_cast<QRgb *>(shadow.scanLine(y));
        for (int x = 0; x < size; ++x) {
            double v = 0;
            for (int i = -k; i <= k; ++i) {
                const int yy = y + i;
                if (yy >= 0 && yy < size) {
                    v += b[yy * size + x] * kernel[i + k];
                }
            }
            line[x] = qRgba(0, 0, 0, qBound(0, int(std::lround(v / sum * 255)), 255));
        }
    }
    {
        // Nothing under the window itself (it may be translucent).
        QPainter p(&shadow);
        p.setRenderHint(QPainter::Antialiasing);
        p.setCompositionMode(QPainter::CompositionMode_Clear);
        p.setPen(Qt::NoPen);
        p.setBrush(Qt::black);
        p.drawRoundedRect(QRectF(pad, pad, core, core), r, r);
    }
    const int c = pad + s_half; // corner piece size, and the 1 px middle
    // Order: top-left, top, top-right, right, bottom-right, bottom, bottom-left, left.
    pieces[0] = shadow.copy(0, 0, c, c);
    pieces[1] = shadow.copy(c, 0, 1, c);
    pieces[2] = shadow.copy(c + 1, 0, c, c);
    pieces[3] = shadow.copy(c + 1, c, c, 1);
    pieces[4] = shadow.copy(c + 1, c + 1, c, c);
    pieces[5] = shadow.copy(c, c + 1, 1, c);
    pieces[6] = shadow.copy(0, c + 1, c, c);
    pieces[7] = shadow.copy(0, c, c, 1);
    return pieces;
}

UzunyxOutlineEffect::UzunyxOutlineEffect()
{
    connect(effects, &EffectsHandler::windowAdded, this, &UzunyxOutlineEffect::addWindow);
    connect(effects, &EffectsHandler::windowDeleted, this, &UzunyxOutlineEffect::removeWindow);
    connect(effects, &EffectsHandler::windowActivated, this, &UzunyxOutlineEffect::updateAll);

    m_kwinConfig = KSharedConfig::openConfig(QStringLiteral("kwinrc"));
    m_globalConfig = KSharedConfig::openConfig(QStringLiteral("kdeglobals"));
    readSettings();
    // uzunyx-tiling and the edition change write these with a notification.
    for (const KSharedConfigPtr &config : {m_kwinConfig, m_globalConfig}) {
        const KConfigWatcher::Ptr watcher = KConfigWatcher::create(config);
        connect(watcher.data(), &KConfigWatcher::configChanged, this, [this, watcher]() {
            readSettings();
            updateAll();
        });
    }

    const auto windows = effects->stackingOrder();
    for (EffectWindow *window : windows) {
        addWindow(window);
    }
}

UzunyxOutlineEffect::~UzunyxOutlineEffect() = default;

bool UzunyxOutlineEffect::isActive() const
{
    // KWin draws the outline items; this effect never paints.
    return false;
}

void UzunyxOutlineEffect::readSettings()
{
    m_kwinConfig->reparseConfiguration();
    m_globalConfig->reparseConfiguration();
    m_tiling = KConfigGroup(m_kwinConfig, QStringLiteral("Script-uzunyxtiling")).readEntry("Mode", QStringLiteral("off")) != QLatin1String("off");
    m_accent = KConfigGroup(m_globalConfig, QStringLiteral("Colors:View")).readEntry("DecorationFocus", QColor(Qt::white));
}

void UzunyxOutlineEffect::updateAll()
{
    // updateWindow() may drop entries; walk a copy.
    std::vector<EffectWindow *> windows;
    for (const auto &[window, item] : m_outlines) {
        windows.push_back(window);
    }
    for (EffectWindow *window : windows) {
        updateWindow(window);
    }
}

bool UzunyxOutlineEffect::wantsAccent(EffectWindow *window) const
{
    return m_tiling && window == effects->activeWindow();
}

void UzunyxOutlineEffect::addWindow(EffectWindow *window)
{
    connect(window, &EffectWindow::windowDecorationChanged, this, &UzunyxOutlineEffect::updateWindow);
    connect(window, &EffectWindow::windowFullScreenChanged, this, &UzunyxOutlineEffect::updateWindow);
    connect(window, &EffectWindow::windowFrameGeometryChanged, this, &UzunyxOutlineEffect::updateGeometry);
    updateWindow(window);
}

void UzunyxOutlineEffect::removeWindow(EffectWindow *window)
{
    // Must happen before the WindowItem goes away: the item unlinks itself
    // from its parent when destroyed.
    m_outlines.erase(window);
    m_rounded.erase(window);
    m_shadows.erase(window);
}

bool UzunyxOutlineEffect::wantsOutline(EffectWindow *window) const
{
    if (window->hasDecoration() || window->isFullScreen()) {
        return false;
    }
    if (!window->isNormalWindow() && !window->isDialog()) {
        return false;
    }
    if (window->isSpecialWindow() || window->isPopupWindow() || window->isOutline() || window->isLockScreen()) {
        return false;
    }
    // edge-gaps surfaces (1 px) and other tiny windows.
    if (window->width() < 32 || window->height() < 32) {
        return false;
    }
    // Plasma's own windows (Tsunyx menu, KRunner…), the startup splash and
    // the logout screen are not app frames.
    const QString windowClass = window->windowClass();
    static const QLatin1String skipped[] = {QLatin1String("plasmashell"), QLatin1String("krunner"),
                                            QLatin1String("ksplashqml"), QLatin1String("ksmserver")};
    for (const QLatin1String &name : skipped) {
        if (windowClass.contains(name)) {
            return false;
        }
    }
    // The window view's own windows (uzunyxwindowview, uzunyx-deco): the
    // blurred wallpaper around the panel, not app frames.
    if (window->caption().startsWith(QLatin1String("Uzunyx window view"))) {
        return false;
    }
    // Borderless windows covering a whole screen (games, players, splash
    // screens) without being in the fullscreen state.
    const RectF screen = effects->clientArea(FullScreenArea, window);
    return window->frameGeometry() != screen;
}

void UzunyxOutlineEffect::updateRadius(EffectWindow *window, bool wanted)
{
    // Windows without a server-side decoration: apps that draw their own
    // frame, and those that had their decoration removed (noBorder, the
    // tiling, which go without a shadow, like the decoration had none).
    const bool round = wanted;
    updateShadow(window, round && !window->window()->noBorder());
    if (round) {
        window->window()->setBorderRadius(BorderRadius(s_radius));
        m_rounded.insert(window);
    } else if (m_rounded.erase(window)) {
        // Only what this effect set: the decoration has its own radius.
        window->window()->setBorderRadius(BorderRadius());
    }
}

void UzunyxOutlineEffect::updateWindow(EffectWindow *window)
{
    // A closed window keeps its outline while it fades out.
    if (window->isDeleted()) {
        return;
    }
    if (!wantsOutline(window)) {
        m_outlines.erase(window);
        updateRadius(window, false);
        return;
    }
    updateRadius(window, true);

    // KWin's border shader blends with premultiplied alpha.
    const qreal alpha = window == effects->activeWindow() ? s_activeAlpha : s_inactiveAlpha;
    const bool accent = wantsAccent(window);
    const QColor color = accent ? m_accent : QColor::fromRgbF(alpha, alpha, alpha, alpha);
    const qreal thickness = accent ? s_accentThickness : s_thickness;
    const BorderOutline outline(thickness, color, BorderRadius(s_radius - thickness));

    auto &item = m_outlines[window];
    if (!item) {
        item = std::make_unique<OutlinedBorderItem>(RectF(), outline, window->windowItem());
        item->setZ(s_z);
    } else {
        item->setOutline(outline);
    }
    updateGeometry(window);
}

void UzunyxOutlineEffect::updateGeometry(EffectWindow *window)
{
    const auto it = m_outlines.find(window);
    const bool wanted = !window->isDeleted() && wantsOutline(window);
    if (it == m_outlines.end()) {
        // Small windows can grow into wanting an outline.
        if (wanted) {
            updateWindow(window);
        }
        return;
    }
    // A window resized to cover the screen loses it (not while closing).
    if (!window->isDeleted() && !wanted) {
        m_outlines.erase(it);
        updateRadius(window, false);
        return;
    }
    // WindowItem coordinates start at the frame's top-left corner.
    const QSizeF size = window->frameGeometry().size();
    const qreal thickness = wantsAccent(window) ? s_accentThickness : s_thickness;
    placeShadow(window);
    it->second->setInnerRect(RectF(thickness, thickness, size.width() - 2 * thickness, size.height() - 2 * thickness));
}

void UzunyxOutlineEffect::updateShadow(EffectWindow *window, bool wanted)
{
    if (!wanted) {
        m_shadows.erase(window);
        return;
    }
    auto &shadow = m_shadows[window];
    if (!shadow.pieces[0]) {
        const auto &images = shadowPieces();
        for (int i = 0; i < 8; ++i) {
            shadow.pieces[i] = std::make_unique<ImageItem>(window->windowItem());
            shadow.pieces[i]->setImage(images[i]);
            shadow.pieces[i]->setZ(-1);
        }
    }
    const qreal opacity = window == effects->activeWindow() ? s_shadowActive : s_shadowInactive;
    for (auto &piece : shadow.pieces) {
        piece->setOpacity(opacity);
    }
    placeShadow(window);
}

void UzunyxOutlineEffect::placeShadow(EffectWindow *window)
{
    const auto it = m_shadows.find(window);
    if (it == m_shadows.end()) {
        return;
    }
    const QSizeF size = window->frameGeometry().size();
    const bool maximized = window->frameGeometry() == effects->clientArea(MaximizeArea, window);
    const qreal c = s_pad + s_half;
    const qreal w = size.width(), h = size.height();
    // The window's top-left corner is at (pad, pad) of the shadow image.
    const qreal x0 = -s_pad, y0 = -s_pad;
    const qreal mw = std::max<qreal>(w - 2 * s_half, 0), mh = std::max<qreal>(h - 2 * s_half, 0);
    const RectF rects[8] = {
        RectF(x0, y0, c, c),
        RectF(x0 + c, y0, mw, c),
        RectF(x0 + c + mw, y0, c, c),
        RectF(x0 + c + mw, y0 + c, c, mh),
        RectF(x0 + c + mw, y0 + c + mh, c, c),
        RectF(x0 + c, y0 + c + mh, mw, c),
        RectF(x0, y0 + c + mh, c, c),
        RectF(x0, y0 + c, c, mh),
    };
    for (int i = 0; i < 8; ++i) {
        it->second.pieces[i]->setPosition(rects[i].topLeft());
        it->second.pieces[i]->setSize(rects[i].size());
        it->second.pieces[i]->setVisible(!maximized);
    }
}

} // namespace KWin
