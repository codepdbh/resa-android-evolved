#include "touch_input.h"

#include <cassert>
#include <cmath>
#include <limits>

void test_touch_input() {
    using namespace touch;
    const Control controls[] = {
        {50, 50, 90, 90, Kind::dynamic}, {150, 50, 40, 40, Kind::press},
        {250, 50, 40, 40, Kind::repeat}, {350, 50, 40, 40, Kind::release},
        {450, 50, 40, 40, Kind::camera}, {550, 50, 40, 40, Kind::hold},
        {650, 50, 40, 40, Kind::dpad}, {750, 50, 40, 40, Kind::slider, 1, 0, true},
    };
    Input input;
    input.configure(controls);
    assert(input.down(17, 35, 45, 0));
    assert(input.sample(0, 0).x == 0);
    input.move(17, 37, 46);
    assert(input.sample(0, 0).x == 0);
    assert(input.down(2, 150, 50, 0));
    assert(!input.down(3, 150, 50, 0));
    assert(!input.down(17, 250, 50, 0));
    input.move(17, 80, 0);
    Sample axis = input.sample(0, 2);
    assert(axis.captured && axis.x > 0 && axis.y < 0 && std::abs(std::hypot(axis.x, axis.y) - 1) < 1e-5);
    input.up(2, false);
    assert(input.sample(1, 2).pulses == 1);
    assert(input.sample(1, 2).pulses == 0);
    assert(input.down(23, 250, 50, 0));
    assert(input.sample(2, 0).pulses == 1);
    assert(input.sample(2, 349).pulses == 0);
    assert(input.sample(2, 451).pulses == 2);
    assert(input.sample(2, 10'000).pulses == 4);
    assert(input.sample(2, 10'000).pulses == 0);
    input.up(23, false);
    assert(input.sample(2, 10'900).pulses == 0);
    assert(input.down(41, 350, 50, 0));
    input.up(41, true);
    assert(input.sample(3, 0).pulses == 0);
    assert(input.down(41, 350, 50, 0));
    input.up(41, false);
    assert(input.sample(3, 0).pulses == 1);
    assert(input.down(55, 450, 50, 0));
    input.move(55, 458, 46);
    input.move(55, 460, 42);
    input.up(55, false);
    Sample camera = input.sample(4, 0);
    assert(!camera.captured && std::abs(camera.x - .5f) < 1e-5 && std::abs(camera.y + .4f) < 1e-5);
    assert(input.sample(4, 0).x == 0);
    assert(input.down(7, 550, 50, 0));
    input.move(7, 900, 80);
    Sample held = input.sample(5, 0);
    assert(held.x == 1 && held.pulses == 1);
    assert(input.sample(5, 0).pulses == 0);
    input.up(7, false);
    assert(input.down(7, 550, 50, 0));
    input.up(7, false);
    Sample tapped = input.sample(5, 0);
    assert(tapped.x == 0 && tapped.pulses == 1);
    assert(input.down(80, 651, 30.1f, 0));
    assert(input.sample(6, 0).x == 0 && input.sample(6, 0).y == -1);
    assert(input.down(70, 760, 50, 0));
    assert(input.sample(7, 0).x == -.5f);
    assert(!input.down(100, std::numeric_limits<float>::quiet_NaN(), 50, 0));
    input.cancel();
    for (std::size_t index = 0; index < std::size(controls); ++index) {
        const auto sample = input.sample(index, 100);
        assert(!sample.captured && sample.x == 0 && sample.y == 0 && sample.pulses == 0);
    }
    assert(input.down(2, 150, 50, 100));
    input.configure(controls);
    assert(!input.sample(1, 100).captured && input.sample(1, 100).pulses == 0);
}

#ifndef __ANDROID__
int main() { test_touch_input(); }
#endif
