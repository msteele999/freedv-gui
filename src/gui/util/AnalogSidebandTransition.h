// SPDX-License-Identifier: LGPL-2.1-only
#ifndef FREEDV_ANALOG_SIDEBAND_TRANSITION_H
#define FREEDV_ANALOG_SIDEBAND_TRANSITION_H
#include <chrono>
#include <limits>
#include <memory>
#include "../../rig_control/IRigFrequencyController.h"

// GUI-thread-only intent, never a substitute for CAT confirmation. Identity,
// failures and dial changes invalidate it; pending readbacks cannot overwrite it.
class AnalogSidebandTransition
{
public:
    using Mode = IRigFrequencyController::Mode;
    using Clock = std::chrono::steady_clock;
    static bool compensate(uint64_t dial, Mode from, Mode to, uint64_t& result)
    {
        const auto lower = [](Mode m) { return m == Mode::LSB || m == Mode::DIGL; };
        const auto valid = [&](Mode m) { return lower(m) || m == Mode::USB || m == Mode::DIGU; };
        if (!dial || !valid(from) || !valid(to)) return false;
        result = dial;
        if (lower(from) == lower(to)) return true;
        if (lower(to))
        {
            if (dial > std::numeric_limits<uint64_t>::max() - 3000) return false;
            result += 3000;
        }
        else
        {
            if (dial <= 3000) return false;
            result -= 3000;
        }
        return true;
    }
    void clear() { controller_.reset(); mode_ = Mode::UNKNOWN; }
    void begin(std::shared_ptr<IRigFrequencyController> const& rig, uint64_t dial, Mode mode,
               Clock::time_point now = Clock::now())
    {
        controller_ = rig; dial_ = dial; mode_ = mode;
        failure_ = rig->controlFailureGeneration(); started_ = now; confirmed_ = false;
    }
    Mode mode(std::shared_ptr<IRigFrequencyController> const& rig, uint64_t dial,
              Clock::time_point now = Clock::now())
    {
        if (!rig || controller_.lock() != rig || !rig->isConnected() || dial != dial_ ||
            rig->controlFailureGeneration() != failure_ ||
            (!confirmed_ && now - started_ > std::chrono::seconds(5))) clear();
        return mode_;
    }
    void retainAt(uint64_t dial) { if (dial != dial_) clear(); }
    void observe(std::shared_ptr<IRigFrequencyController> const& rig, uint64_t dial, Mode actual, bool pending)
    {
        if (pending) return;
        if (mode(rig, dial) == Mode::UNKNOWN) return;
        if (actual == mode_) confirmed_ = true;
        else if (confirmed_ || actual == Mode::UNKNOWN) clear();
    }
private:
    std::weak_ptr<IRigFrequencyController> controller_;
    uint64_t dial_ = 0, failure_ = 0;
    Mode mode_ = Mode::UNKNOWN;
    Clock::time_point started_{};
    bool confirmed_ = false;
};
#endif
