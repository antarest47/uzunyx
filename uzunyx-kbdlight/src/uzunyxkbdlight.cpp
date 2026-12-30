/*
    Keyboard light: turns on the lights of keyboards wired to Scroll Lock.

    Many inexpensive backlit keyboards have no protocol of their own: their
    lights follow the Scroll Lock LED. The usual XKB keymaps give Scroll Lock
    no state, so in Wayland that LED never turns on and neither do the lights.
    This plugin keeps the LED on, and the Scroll Lock key toggles it. It is
    only the LED: no modifier is locked and apps still get the key.

    SPDX-License-Identifier: GPL-3.0-or-later
*/

#include "core/inputdevice.h"
#include "input.h"
#include "input_event.h"
#include "input_event_spy.h"
#include "keyboard_input.h"
#include "main.h"
#include "plugin.h"
#include "wayland_server.h"
#include "xkb.h"

#include <KConfigGroup>
#include <KSharedConfig>

#include <QLoggingCategory>

#include <linux/input-event-codes.h>

Q_LOGGING_CATEGORY(KBDLIGHT, "uzunyx.kbdlight", QtWarningMsg)

namespace KWin
{

class KeyboardLight : public Plugin, public InputEventSpy
{
    Q_OBJECT

public:
    KeyboardLight()
        : m_leds(input()->keyboard()->xkb()->leds())
        , m_on(group().readEntry("On", true))
    {
        input()->installInputEventSpy(this);
        // KWin connects its own slot first, so these run after it has
        // written the LEDs without Scroll Lock.
        connect(input()->keyboard(), &KeyboardInputRedirection::ledsChanged, this, &KeyboardLight::ledsChanged);
        connect(input(), &InputRedirection::deviceAdded, this, &KeyboardLight::apply);
        applyAll();
    }

    void keyboardKey(KeyboardKeyEvent *event) override
    {
        if (event->nativeScanCode != KEY_SCROLLLOCK || event->state != KeyboardKeyState::Pressed || m_keymapDriven) {
            return;
        }
        m_on = !m_on;
        // Remembered for the next session.
        KConfigGroup config = group();
        config.writeEntry("On", m_on);
        config.sync();
        applyAll();
    }

private:
    static KConfigGroup group()
    {
        return kwinApp()->config()->group(QStringLiteral("UzunyxKeyboardLight"));
    }

    void ledsChanged(LEDs leds)
    {
        // The user's own keymap handles this LED (scrolllock:mod3,
        // grp_led:scroll…): leave it alone from now on.
        if (leds & LED::ScrollLock) {
            m_keymapDriven = true;
        }
        m_leds = leds;
        applyAll();
    }

    void applyAll()
    {
        const auto devices = input()->devices();
        for (InputDevice *device : devices) {
            apply(device);
        }
    }

    void apply(InputDevice *device)
    {
        if (!device->isKeyboard()) {
            return;
        }
        const bool light = !m_keymapDriven && m_on;
        qCDebug(KBDLIGHT) << device->name() << "light" << light << "keymap" << m_keymapDriven;
        device->setLeds(light ? (m_leds | LED::ScrollLock) : m_leds);
    }

    LEDs m_leds;
    bool m_on;
    bool m_keymapDriven = false;
};

class KeyboardLightFactory : public PluginFactory
{
    Q_OBJECT
    Q_PLUGIN_METADATA(IID PluginFactory_iid FILE "metadata.json")
    Q_INTERFACES(KWin::PluginFactory)

public:
    std::unique_ptr<Plugin> create() const override
    {
        if (!waylandServer()) {
            return nullptr;
        }
        return std::make_unique<KeyboardLight>();
    }
};

} // namespace KWin

#include "uzunyxkbdlight.moc"
