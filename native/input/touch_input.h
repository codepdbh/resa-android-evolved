#pragma once

#include <cstdint>
#include <span>
#include <vector>

namespace touch {

enum class Kind { press, hold, release, repeat, fixed, dynamic, dpad, slider, camera };

struct Control {
    float x, y, width, height;
    Kind kind;
    float sensitivity = 1.0f;
    float dead_zone = 0.12f;
    bool invert_x = false;
    bool invert_y = false;
};

struct Sample {
    float x, y;
    bool captured;
    std::uint32_t pulses;
};

class Input {
public:
    void configure(std::span<const Control> controls, std::int64_t repeat_delay = 350,
                   std::int64_t repeat_interval = 100);
    bool down(int pointer, float x, float y, std::int64_t time);
    void move(int pointer, float x, float y);
    void up(int pointer, bool canceled);
    void cancel();
    Sample sample(std::size_t index, std::int64_t time);

private:
    struct Slot {
        Control spec;
        int pointer = -1;
        float origin_x = 0, origin_y = 0, last_x = 0, last_y = 0;
        float x = 0, y = 0;
        std::int64_t next_repeat = 0;
        std::uint32_t pulses = 0;
    };

    std::vector<Slot> slots_;
    std::int64_t repeat_delay_ = 350;
    std::int64_t repeat_interval_ = 100;

    Slot* owner(int pointer);
    static void set_position(Slot& slot, float x, float y);
};

} // namespace touch
