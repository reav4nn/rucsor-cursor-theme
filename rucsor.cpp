// The live half of the Rucsor cursor theme.
//
// A cursor file doesn't know which shape came before it or when a button is down.
// Hyprland does, so this plugin plays the frames rucsor.py draws for those moments:
//   close    the old shape folds back into the dot before the new one opens
//   press    the shape squishes under a click and springs back
//   waiting  the dot opens its mouth and starts walking
#include <algorithm>
#include <array>
#include <cmath>
#include <cstring>
#include <filesystem>
#include <map>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <vector>

#include <hyprland/src/event/EventBus.hpp>
#include <hyprland/src/ipc/s1/S1.hpp>
#include <hyprland/src/managers/XCursorManager.hpp>
#include <hyprland/src/plugins/PluginAPI.hpp>
#include <hyprland/src/pointer/cursor/CursorManager.hpp>

using Pointer::Cursor::CCursorManager;
using Shape = SP<SXCursors>;

// Same numbers as in rucsor.py
static constexpr int    STEPS = 16, PRESS = 6, RELEASE = 10, CRUMBS = 8, CHEW = 6;
static constexpr double SQUISH = 0.62;

static CFunctionHook *                              shapeHook = nullptr, *tickHook = nullptr;
static CHyprSignalListener                          buttonListener;
static std::unordered_map<std::string, Shape>       frames;
static int                                          framesSize = 0;
static Shape                                        marker; // changes when the theme is loaded again
static std::map<std::string, Shape>                 joined;
static std::unordered_map<std::string, std::string> names;
static int                                          buttonsDown = 0;

enum eKind {
    OPENING,
    CLOSING,
    SWITCHING,
    CLICK,
};

static struct {
    std::string from, to;
    Shape       shape;
    eKind       kind = OPENING;
    Shape       loop;           // starts turning when this one ends
    int         pressedAt = -1; // click: the press frame it was released on
    bool        released  = false;
} last;

static void clear() {
    last = {};
    joined.clear();
    names.clear();
    frames.clear();
    framesSize = 0;
    marker.reset();
}

static bool ours(CCursorManager* m) {
    return m && m->m_ourBufferConnected && m->m_scaledShapes.empty() && m->m_currentXcursor && m->m_xcursor && m->m_xcursor->m_themeName == "Rucsor";
}

static std::filesystem::path share() {
    const char* home = getenv("HOME");
    return std::filesystem::path(home ? home : "") / ".local/share";
}

// "hand2" -> "pointer", "e-resize" -> "ew-resize"
static const std::string& realName(const std::string& name) {
    if (const auto it = names.find(name); it != names.end())
        return it->second;

    std::string     out;
    std::error_code ec;
    if (!name.empty() && !name.contains('/')) {
        const auto path = share() / "icons/Rucsor/cursors" / name;
        if (std::filesystem::is_symlink(path, ec))
            out = std::filesystem::read_symlink(path, ec).filename().string();
        else if (std::filesystem::exists(path, ec))
            out = name;
    }
    return names[name] = out;
}

static bool loops(const std::string& name) {
    return name == "wait" || name == "progress";
}

// Reads the files itself. loadTheme would also write the folder's name into the
// desktop's cursor setting, and apps would look for their cursors there.
static Shape frame(CCursorManager* m, const std::string& name, int count) {
    const int SIZE = m->m_size * std::ceil(m->m_cursorScale);
    if (SIZE != framesSize) {
        frames.clear();
        framesSize = SIZE;
        try {
            CXCursorManager reader;
            for (const auto& f : reader.loadAllFromDir((share() / "rucsor/frames").string(), SIZE))
                frames[f->shape] = f;
        } catch (const std::exception&) {} // no animations, the cursor still works
    }
    const auto it = frames.find(name);
    return it != frames.end() && (int)it->second->images.size() == count ? it->second : nullptr;
}

static Shape closing(CCursorManager* m, const std::string& name, int loopFrame) {
    if (name == "wait") // come back from wherever it is on the circle
        return frame(m, "close-wait-" + std::to_string((loopFrame + CHEW / 2) / CHEW % CRUMBS), STEPS);
    return frame(m, "close-" + name, STEPS);
}

// From one shape to another: the first closes into the dot, the second opens out of it.
static Shape join(const Shape& close, const Shape& open) {
    if (!close || !open)
        return nullptr;
    auto& f = joined[close->shape + ">" + open->shape];
    if (!f) {
        f        = makeShared<SXCursors>();
        f->shape = close->shape;
        for (int i = 1; i < STEPS - 2; i += 2)
            f->images.push_back(close->images[i]);
        for (int i = 1; i < STEPS; i += 2)
            f->images.push_back(open->images[i]);
    }
    return f;
}

// How far open a shape is at a frame, and how big it is during a click.
static double openAt(bool closing, int i) {
    const double t = (i + 1.0) / STEPS;
    return closing ? std::pow(1 - t, 3) : 1 + 2 * std::pow(t - 1, 3) + std::pow(t - 1, 2);
}

static double pressSize(int i) {
    return 1 - (1 - SQUISH) * (1 - std::pow(1 - (i + 1.0) / PRESS, 2));
}

static double releaseSize(int i) {
    return SQUISH + (1 - SQUISH) * (1 - std::pow(1 - (i + 1.0) / RELEASE, 3));
}

template <typename F>
static int closest(int count, double target, F&& value) {
    int best = 0;
    for (int i = 1; i < count; ++i)
        if (std::abs(value(i) - target) < std::abs(value(best) - target))
            best = i;
    return best;
}

static void show(CCursorManager* m, const Shape& f, int i) {
    m->m_currentXcursor        = f;
    m->m_currentAnimationFrame = std::clamp(i, 0, (int)f->images.size() - 1) - 1;
    ((void (*)(CCursorManager*))tickHook->m_original)(m); // steps to the next frame, which is i
}

static void onTick(CCursorManager* m) {
    if (last.loop && m->m_currentXcursor == last.shape && m->m_currentAnimationFrame >= (int)last.shape->images.size() - 1) {
        // the opening ends on the first frame of the loop
        last.shape                 = last.loop;
        m->m_currentXcursor        = last.loop;
        m->m_currentAnimationFrame = 0;
        last.loop.reset();
    }
    ((void (*)(CCursorManager*))tickHook->m_original)(m);
}

static void onShape(CCursorManager* m, const std::string& name) {
    const auto OLDNAME  = m->m_lastCursorName;
    const auto OLDSHAPE = m->m_currentXcursor;
    const int  AT       = m->m_currentAnimationFrame;
    const bool VISIBLE  = ours(m);

    ((void (*)(CCursorManager*, const std::string&))shapeHook->m_original)(m, name);

    if (!ours(m)) {
        if (marker)
            clear();
        return;
    }

    const auto PLAIN = m->m_xcursor->getShape("default", m->m_size, m->m_cursorScale);
    if (PLAIN != marker) {
        clear();
        marker = PLAIN;
    }

    const std::string from = realName(OLDNAME), to = realName(name);
    const auto        OLD     = last;
    const auto        next    = m->m_currentXcursor;
    const bool        PLAYING = OLDSHAPE == OLD.shape && OLDSHAPE && AT >= 0 && AT < (int)OLDSHAPE->images.size();
    last                      = {.from = from, .to = to, .shape = next};
    if (!VISIBLE || from.empty() || to.empty())
        return;

    if (from == to) { // same shape again: carry on instead of starting over
        if (PLAYING) {
            last = OLD;
            show(m, OLDSHAPE, AT);
        } else if (!loops(to))
            show(m, next, (int)next->images.size() - 1);
        return;
    }

    // turning back halfway: start from the frame that looks the same
    const bool HALFWAY = PLAYING && OLD.from == to && OLD.to == from && AT < STEPS - 1;
    const auto OPEN    = loops(to) ? frame(m, "open-" + to, STEPS) : (int)next->images.size() == STEPS ? next : nullptr;
    if (!OPEN)
        return;

    // still opening its mouth means it hasn't left the start of the circle
    const int LOOPFRAME = PLAYING && OLD.kind == OPENING && !OLD.loop && loops(from) ? AT : 0;

    if (to == "default") {
        if (const auto f = closing(m, from, LOOPFRAME)) {
            last.shape        = f;
            last.kind         = CLOSING;
            const bool OPENED = HALFWAY && OLD.kind == OPENING && (!loops(from) || OLD.loop);
            show(m, f, OPENED ? closest(STEPS, openAt(false, AT), [](int i) { return openAt(true, i); }) : 0);
        }
        return;
    }

    if (from == "default") {
        last.shape = OPEN;
        if (loops(to))
            last.loop = next;
        if (HALFWAY && OLD.kind == CLOSING)
            show(m, OPEN, closest(STEPS, openAt(true, AT), [](int i) { return openAt(false, i); }));
        else if (last.loop)
            show(m, OPEN, 0);
        return;
    }

    if (const auto f = join(closing(m, from, LOOPFRAME), OPEN)) {
        last.shape = f;
        last.kind  = SWITCHING;
        if (loops(to))
            last.loop = next;
        show(m, f, 0);
    }
}

static void onButton(bool down) {
    buttonsDown = down ? buttonsDown + 1 : std::max(0, buttonsDown - 1);
    if (buttonsDown != (down ? 1 : 0)) // a second button while the first is held
        return;

    const auto& mgr = Pointer::Cursor::mgr();
    const auto  m   = mgr.get();
    if (!ours(m))
        return;

    const auto name = realName(m->m_lastCursorName);
    if (name.empty() || loops(name))
        return;

    const int  AT       = m->m_currentAnimationFrame;
    const bool CLICKING = last.kind == CLICK && m->m_currentXcursor == last.shape && last.to == name;

    if (down) {
        int at = 0;
        if (CLICKING && last.released) {
            // double click: squish from the size it has now
            const int    PRESSLEFT = PRESS - 1 - last.pressedAt;
            const double NOW       = AT < PRESSLEFT ? pressSize(last.pressedAt + 1 + AT) : releaseSize(AT - PRESSLEFT);
            at                     = closest(PRESS, NOW, pressSize);
        } else if (AT < STEPS / 2 && m->m_currentXcursor->images.size() != 1)
            return; // still opening, leave it alone
        if (const auto f = frame(m, "press-" + name, PRESS)) {
            last = {.from = name, .to = name, .shape = f, .kind = CLICK};
            show(m, f, at);
        }
        return;
    }

    if (!CLICKING || last.released)
        return;

    // a quick tap still finishes the squish, otherwise nobody sees it
    const int  K     = std::clamp(AT, 0, PRESS - 1);
    const auto press = frame(m, "press-" + name, PRESS), release = frame(m, "release-" + name, RELEASE);
    if (!press || !release)
        return;
    auto& f = joined["click-" + name + std::to_string(K)];
    if (!f) {
        f        = makeShared<SXCursors>();
        f->shape = "click-" + name;
        for (int i = K + 1; i < PRESS; ++i) {
            f->images.push_back(press->images[i]);
            f->images.back().delay = press->images[0].delay;
        }
        f->images.insert(f->images.end(), release->images.begin(), release->images.end());
    }
    last.shape     = f;
    last.released  = true;
    last.pressedAt = K;
    show(m, f, 0);
}

// "hyprctl rucsor-reload": picks up new theme files without a flicker
static IPC::Socket1::SResponse reload(const IPC::Socket1::SRequest&) {
    const auto& m = Pointer::Cursor::mgr();
    if (!m || !m->m_xcursor || m->m_xcursor->m_themeName != "Rucsor")
        return "Rucsor is not the current cursor theme";
    clear();
    m->m_xcursor->m_lastLoadSize = 0; // same name and size, but read the files again
    m->changeTheme("Rucsor", m->m_size);
    return "ok";
}

template <typename T>
static CFunctionHook* hook(HANDLE handle, T target, void* replacement) {
    void* address = nullptr;
    static_assert(sizeof(target) >= sizeof(address));
    std::memcpy(&address, &target, sizeof(address));
    const auto h = HyprlandAPI::createFunctionHook(handle, address, replacement);
    if (!h || !h->hook())
        throw std::runtime_error("[rucsor] could not hook the cursor manager");
    return h;
}

APICALL EXPORT std::string PLUGIN_API_VERSION() {
    return HYPRLAND_API_VERSION;
}

APICALL EXPORT PLUGIN_DESCRIPTION_INFO PLUGIN_INIT(HANDLE handle) {
    if (std::string{__hyprland_api_get_hash()} != __hyprland_api_get_client_hash())
        throw std::runtime_error("[rucsor] built for another Hyprland version, run load.sh again");

    tickHook       = hook(handle, &CCursorManager::tickAnimatedCursor, (void*)&onTick);
    shapeHook      = hook(handle, &CCursorManager::setCursorFromName, (void*)&onShape);
    buttonListener = Event::bus()->m_events.input.mouse.button.listen(
        [](IPointer::SButtonEvent e, Event::SCallbackInfo&) { onButton(e.state == WL_POINTER_BUTTON_STATE_PRESSED); });
    HyprlandAPI::registerHyprCtlCommand(handle, {.name = "rucsor-reload", .handler = reload});

    return {"rucsor", "Animations for the Rucsor cursor theme", "reav4nn", "1.0.0"};
}

APICALL EXPORT void PLUGIN_EXIT() {
    buttonListener.reset();
    if (shapeHook)
        shapeHook->unhook();
    if (tickHook)
        tickHook->unhook();
    // don't leave frames made here in Hyprland's hands
    if (const auto& m = Pointer::Cursor::mgr()) {
        if (m->m_ourBufferConnected)
            m->setCursorFromName(std::string{m->m_lastCursorName});
        else
            m->m_currentXcursor.reset();
    }
    clear();
}
