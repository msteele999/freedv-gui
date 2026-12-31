#include "../AnalogSidebandTransition.h"
#include "../FrequencyOps.h"
#include "../../../test/UnitTestCommon.h"

// By convention, voice on the amateur bands uses lower sideband below 10 MHz
// and upper sideband above, with 60 meters being the one exception.

namespace {

using Mode = HamlibRigController::Mode;

bool modeIs(uint64_t frequency, bool useAnalog, bool inAnalog, Mode expected)
{
    Mode actual = GetModeForFrequency(frequency, useAnalog, inAnalog);
    if (actual != expected)
    {
        std::cout << "[" << frequency << " Hz (" << (useAnalog ? "analog" : "digital") << "): got mode " 
                  << actual << ", expected " << expected << "] ";
        return false;
    }
    return true;
}

// Checks with the radio's analog modes both in use and not. While receiving
// analog, the sideband's analog mode is used either way; the digital (data)
// modes are only for RADE.
bool sidebandIs(uint64_t frequency, bool analog, bool upper)
{
    Mode analogMode = upper ? HamlibRigController::USB : HamlibRigController::LSB;
    Mode digitalMode = upper ? HamlibRigController::DIGU : HamlibRigController::DIGL;

    bool result = true;
    result &= modeIs(frequency, false, analog, analog ? analogMode : digitalMode);
    result &= modeIs(frequency, true, analog, analogMode);
    return result;
}

bool upperSidebandBelow10MHzDigital()
{
    bool result = true;
    result &= sidebandIs(1997000, false, true); // 160m
    result &= sidebandIs(3625000, false, true); // 80m
    result &= sidebandIs(7177000, false, true); // 40m
    result &= sidebandIs(9999999, false, true);
    return result;
}

bool lowerSidebandBelow10MHzAnalog()
{
    bool result = true;
    result &= sidebandIs(1997000, true, false); // 160m
    result &= sidebandIs(3625000, true, false); // 80m
    result &= sidebandIs(7177000, true, false); // 40m
    result &= sidebandIs(9999999, true, false);
    return result;
}

bool upperSidebandFrom10MHzDigital()
{
    bool result = true;
    result &= sidebandIs(10000000, false, true);
    result &= sidebandIs(10136000, false, true);  // 30m
    result &= sidebandIs(14236000, false, true);  // 20m
    result &= sidebandIs(28330000, false, true);  // 10m
    result &= sidebandIs(50313000, false, true);  // 6m
    result &= sidebandIs(144200000, false, true); // 2m
    return result;
}

bool upperSidebandFrom10MHzAnalog()
{
    bool result = true;
    result &= sidebandIs(10000000, true, true);
    result &= sidebandIs(10136000, true, true);  // 30m
    result &= sidebandIs(14236000, true, true);  // 20m
    result &= sidebandIs(28330000, true, true);  // 10m
    result &= sidebandIs(50313000, true, true);  // 6m
    result &= sidebandIs(144200000, true, true); // 2m
    return result;
}

bool upperSidebandOn60MetersAnalog()
{
    bool result = true;
    result &= sidebandIs(5250000, true, true); // bottom edge
    result &= sidebandIs(5403500, true, true);
    result &= sidebandIs(5450000, true, true); // top edge
    return result;
}

bool upperSidebandOn60MetersDigital()
{
    bool result = true;
    result &= sidebandIs(5250000, false, true); // bottom edge
    result &= sidebandIs(5403500, false, true);
    result &= sidebandIs(5450000, false, true); // top edge
    return result;
}

bool lowerSidebandJustOutside60MetersAnalog()
{
    bool result = true;
    result &= sidebandIs(5249999, true, false);
    result &= sidebandIs(5450001, true, false);
    return result;
}

bool upperSidebandJustOutside60MetersDigital()
{
    bool result = true;
    result &= sidebandIs(5249999, false, true);
    result &= sidebandIs(5450001, false, true);
    return result;
}

bool radioSidebandOverride()
{
    for (const uint64_t frequency : {1997000ULL, 5250000ULL, 5450000ULL, 5451000ULL, 7177000ULL,
                                   9999999ULL, 10000000ULL, 14236000ULL, 144200000ULL})
    {
        for (const bool analogModes : {false, true})
        {
            if (GetModeForFrequency(frequency, analogModes, false, RadioSideband::LSB) !=
                (analogModes ? Mode::LSB : Mode::DIGL)) return false;
            if (GetModeForFrequency(frequency, analogModes, false, RadioSideband::Default) !=
                (analogModes ? Mode::USB : Mode::DIGU)) return false;
            // Voice policy, including 60m and the 10MHz boundary, is invariant.
            if (GetModeForFrequency(frequency, analogModes, true, RadioSideband::LSB) !=
                GetModeForFrequency(frequency, analogModes, true)) return false;
        }
    }
    return true;
}

bool radioModeLabels()
{
    return std::string(RadioSidebandModeLabel(Mode::DIGU)) == "DIG-U" &&
        std::string(RadioSidebandModeLabel(Mode::DIGL)) == "DIG-L" &&
        std::string(RadioSidebandModeLabel(Mode::USB)) == "USB" &&
        std::string(RadioSidebandModeLabel(Mode::LSB)) == "LSB" &&
        std::string(RadioSidebandModeLabel(Mode::UNKNOWN)) == "Unknown" &&
        std::string(RadioSidebandModeLabel(Mode::FM)) == "Unknown";
}

// Going to a station on the sideband it's said it's on: that sideband,
// whatever the band's usual one, in the same kind of mode (data or not) as
// GetModeForFrequency() would use. Not known, or in analog (which listens on
// the band's usual sideband): as GetModeForFrequency().
bool followsGivenSideband()
{
    using Sideband = IReporter::Sideband;
    bool result = true;
    for (uint64_t frequency : { 7177000ULL, 5403500ULL, 14236000ULL })
    {
        for (bool useAnalog : { false, true })
        {
            for (bool inAnalog : { false, true })
            {
                bool analogMode = useAnalog || inAnalog;
                auto usual = GetModeForFrequency(frequency, useAnalog, inAnalog);
                result &= (GetModeForSideband(frequency, Sideband::LSB, useAnalog, inAnalog) ==
                           (!inAnalog ? (analogMode ? HamlibRigController::LSB : HamlibRigController::DIGL) : usual));
                result &= (GetModeForSideband(frequency, Sideband::USB, useAnalog, inAnalog) ==
                           (!inAnalog ? (analogMode ? HamlibRigController::USB : HamlibRigController::DIGU) : usual));
                result &= (GetModeForSideband(frequency, Sideband::UNKNOWN, useAnalog, inAnalog) == usual);
                result &= (GetModeForSideband(frequency, Sideband::UNKNOWN, useAnalog, inAnalog, RadioSideband::LSB) ==
                           GetModeForFrequency(frequency, useAnalog, inAnalog, RadioSideband::LSB));
                // Forced digital LSB wins over the peer; analog uses the band.
                result &= (GetModeForSideband(frequency, Sideband::USB, useAnalog, inAnalog, RadioSideband::LSB) ==
                           (inAnalog ? usual : (useAnalog ? Mode::LSB : Mode::DIGL)));
            }
        }
    }
    return result;
}

class TransitionRig : public IRigFrequencyController
{
public:
    void connect() override { connected = true; }
    void disconnect() override { connected = false; noteControlFailure_(); }
    bool isConnected() override { return connected; }
    void setFrequency(uint64_t, bool = false) override {}
    void setMode(Mode, bool = false) override {}
    void requestCurrentFrequencyMode() override {}
    void fail() { noteControlFailure_(); }
    void readback(Mode mode) { noteModeReadback_(mode); }
    bool connected = true;
};

bool analogBoundaryRoundTrips()
{
    using Transition = AnalogSidebandTransition;
    for (auto dial : {9999000ULL, 10000000ULL, 5249000ULL, 5250000ULL, 5450000ULL, 5451000ULL})
        for (auto digital : {Mode::DIGU, Mode::DIGL})
        {
            auto rig = std::make_shared<TransitionRig>();
            Transition state;
            auto analog = GetModeForFrequency(dial, false, true);
            for (int cycle = 0; cycle < 3; ++cycle)
            {
                uint64_t shifted = 0, restored = 0;
                if (!Transition::compensate(dial, digital, analog, shifted)) return false;
                state.begin(rig, shifted, analog);
                state.observe(rig, shifted, analog, false);
                if (!Transition::compensate(shifted, state.mode(rig, shifted), digital, restored) || restored != dial)
                    return false;
            }
        }
    uint64_t out = 0;
    return !Transition::compensate(0, Mode::USB, Mode::LSB, out) &&
        !Transition::compensate(3000, Mode::LSB, Mode::USB, out) &&
        !Transition::compensate(std::numeric_limits<uint64_t>::max(), Mode::USB, Mode::LSB, out) &&
        !Transition::compensate(10000, Mode::UNKNOWN, Mode::LSB, out);
}

bool analogTransitionInvalidation()
{
    using Transition = AnalogSidebandTransition;
    auto rig = std::make_shared<TransitionRig>();
    auto replacement = std::make_shared<TransitionRig>();
    Transition state;
    state.begin(rig, 5247000, Mode::USB);
    state.observe(rig, 5250000, Mode::DIGL, true); // old in-flight readback
    if (state.mode(rig, 5247000) != Mode::USB) return false;
    state.observe(rig, 5247000, Mode::USB, false);
    rig->fail(); // independent of notification suppression and later recovery
    rig->readback(Mode::USB); // recovery cannot resurrect the old transaction
    if (state.mode(rig, 5247000) != Mode::UNKNOWN) return false;
    state.begin(rig, 5247000, Mode::USB);
    if (state.mode(replacement, 5247000) != Mode::UNKNOWN) return false;
    state.begin(rig, 5247000, Mode::USB);
    state.retainAt(14000000);
    if (state.mode(rig, 5247000) != Mode::UNKNOWN) return false;
    state.begin(rig, 5247000, Mode::USB);
    state.observe(rig, 5247000, Mode::USB, false);
    state.observe(rig, 5247000, Mode::LSB, false);
    if (state.mode(rig, 5247000) != Mode::UNKNOWN) return false;
    state.begin(rig, 5247000, Mode::USB);
    rig->disconnect();
    rig->connect(); // same object, different connection episode
    if (state.mode(rig, 5247000) != Mode::UNKNOWN) return false;
    rig->connect();
    state.begin(rig, 5247000, Mode::USB);
    state.clear(); // same-frequency peer QSY / explicit cancellation
    if (state.mode(rig, 5247000) != Mode::UNKNOWN) return false;
    state.begin(rig, 5247000, Mode::USB);
    rig.reset();
    if (state.mode(replacement, 5247000) != Mode::UNKNOWN) return false;
    rig = replacement;
    auto now = Transition::Clock::now();
    state.begin(rig, 5247000, Mode::USB, now);
    return state.mode(rig, 5247000, now + std::chrono::seconds(6)) == Mode::UNKNOWN;
}

bool lowerSidebandModes()
{
    return IsLowerSidebandMode(HamlibRigController::LSB) && IsLowerSidebandMode(HamlibRigController::DIGL) &&
           !IsLowerSidebandMode(HamlibRigController::USB) && !IsLowerSidebandMode(HamlibRigController::DIGU) &&
           !IsLowerSidebandMode(HamlibRigController::AM) && !IsLowerSidebandMode(HamlibRigController::UNKNOWN);
}

}

int main()
{
    executeTestCase("radioSidebandOverride", radioSidebandOverride);
    executeTestCase("radioModeLabels", radioModeLabels);
    executeTestCase("lowerSidebandBelow10MHzAnalog", lowerSidebandBelow10MHzAnalog);
    executeTestCase("upperSidebandBelow10MHzDigital", upperSidebandBelow10MHzDigital);
    executeTestCase("upperSidebandFrom10MHzAnalog", upperSidebandFrom10MHzAnalog);
    executeTestCase("upperSidebandFrom10MHzDigital", upperSidebandFrom10MHzDigital);
    executeTestCase("upperSidebandOn60MetersAnalog", upperSidebandOn60MetersAnalog);
    executeTestCase("upperSidebandOn60MetersDigital", upperSidebandOn60MetersDigital);
    executeTestCase("lowerSidebandJustOutside60MetersAnalog", lowerSidebandJustOutside60MetersAnalog);
    executeTestCase("upperSidebandJustOutside60MetersDigital", upperSidebandJustOutside60MetersDigital);
    executeTestCase("followsGivenSideband", followsGivenSideband);
    executeTestCase("lowerSidebandModes", lowerSidebandModes);
    executeTestCase("analogBoundaryRoundTrips", analogBoundaryRoundTrips);
    executeTestCase("analogTransitionInvalidation", analogTransitionInvalidation);
    return testResult();
}
