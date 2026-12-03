#include "touch_input.h"

#include <algorithm>
#include <cmath>
#include <utility>

namespace touch {

void Input::configure(std::span<const Control> controls, std::int64_t repeat_delay,
                      std::int64_t repeat_interval) {
    slots_.clear();
    slots_.reserve(controls.size());
    for (const auto& control : controls) {
        slots_.push_back({control});
    }
    repeat_delay_ = std::max<std::int64_t>(1, repeat_delay);
    repeat_interval_ = std::max<std::int64_t>(1, repeat_interval);
}

Input::Slot* Input::owner(int pointer) {
    if (pointer < 0) {
        return nullptr;
    }
    auto it = std::find_if(slots_.begin(), slots_.end(), [pointer](const Slot& slot) {
        return slot.pointer == pointer;
    });
    return it == slots_.end() ? nullptr : &*it;
}

bool Input::down(int pointer, float x, float y, std::int64_t time) {
    if (pointer < 0 || !std::isfinite(x) || !std::isfinite(y) || owner(pointer)) {
        return false;
    }
    for (auto& slot : slots_) {
        const auto& control = slot.spec;
        if (slot.pointer != -1 || control.width <= 0 || control.height <= 0 ||
            std::abs(x - control.x) >= control.width / 2 ||
            std::abs(y - control.y) >= control.height / 2) {
            continue;
        }
        slot.pointer = pointer;
        slot.last_x = x;
        slot.last_y = y;
        const bool floating = control.kind == Kind::dynamic || control.kind == Kind::camera;
        slot.origin_x = floating ? x : control.x;
        slot.origin_y = floating ? y : control.y;
        if (control.kind == Kind::press || control.kind == Kind::hold || control.kind == Kind::repeat) {
            ++slot.pulses;
        }
        if (control.kind == Kind::repeat) {
            slot.next_repeat = time + repeat_delay_;
        }
        set_position(slot, x, y);
        return true;
    }
    return false;
}

void Input::set_position(Slot& slot, float x, float y) {
    const auto& control = slot.spec;
    const float sign_x = control.invert_x ? -1.0f : 1.0f;
    const float sign_y = control.invert_y ? -1.0f : 1.0f;
    switch (control.kind) {
        case Kind::camera:
            slot.x += (x - slot.last_x) * sign_x * control.sensitivity / (control.width / 2);
            slot.y += (y - slot.last_y) * sign_y * control.sensitivity / (control.height / 2);
            slot.last_x = x;
            slot.last_y = y;
            break;
        case Kind::slider:
            slot.x = std::clamp(2 * (x - control.x) / control.width, -1.0f, 1.0f) * sign_x;
            break;
        case Kind::fixed:
        case Kind::dynamic:
        case Kind::dpad: {
            const float dx = (x - slot.origin_x) / (control.width / 2) * sign_x;
            const float dy = (y - slot.origin_y) / (control.height / 2) * sign_y;
            const float radius = std::hypot(dx, dy);
            const float dead_zone = std::clamp(control.dead_zone, 0.0f, 0.95f);
            if (radius <= dead_zone) {
                slot.x = slot.y = 0;
                break;
            }
            if (control.kind == Kind::dpad) {
                // Eight directions, with boundaries halfway between cardinal and diagonal axes.
                slot.x = std::abs(dx) < std::abs(dy) * 0.414214f ? 0 : std::copysign(1.0f, dx);
                slot.y = std::abs(dy) < std::abs(dx) * 0.414214f ? 0 : std::copysign(1.0f, dy);
                break;
            }
            const float magnitude = std::clamp((radius - dead_zone) * control.sensitivity / (1 - dead_zone),
                                               0.0f, 1.0f);
            slot.x = dx / radius * magnitude;
            slot.y = dy / radius * magnitude;
            break;
        }
        case Kind::press:
        case Kind::hold:
        case Kind::release:
        case Kind::repeat:
            slot.x = 1;
            break;
    }
}

void Input::move(int pointer, float x, float y) {
    if (auto* slot = owner(pointer); slot && std::isfinite(x) && std::isfinite(y)) {
        set_position(*slot, x, y);
    }
}

void Input::up(int pointer, bool canceled) {
    auto* slot = owner(pointer);
    if (!slot) {
        return;
    }
    if (slot->spec.kind == Kind::release && !canceled) {
        ++slot->pulses;
    }
    slot->pointer = -1;
    if (canceled || slot->spec.kind != Kind::camera) {
        slot->x = slot->y = 0;
    }
    if (canceled) {
        slot->pulses = 0;
    }
}

void Input::cancel() {
    for (auto& slot : slots_) {
        slot = Slot{slot.spec};
    }
}

Sample Input::sample(std::size_t index, std::int64_t time) {
    auto& slot = slots_.at(index);
    if (slot.pointer >= 0 && slot.spec.kind == Kind::repeat && time >= slot.next_repeat) {
        const auto due = 1 + (time - slot.next_repeat) / repeat_interval_;
        slot.next_repeat = time + repeat_interval_ - (time - slot.next_repeat) % repeat_interval_;
        slot.pulses += static_cast<std::uint32_t>(std::min<std::int64_t>(due, 4));
    }
    Sample result{slot.x, slot.y, slot.pointer >= 0, std::exchange(slot.pulses, 0)};
    if (slot.spec.kind == Kind::camera) {
        slot.x = slot.y = 0;
    }
    return result;
}

} // namespace touch
