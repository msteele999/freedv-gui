//=========================================================================
// Name:            FreeDVInterfaceTest.cpp
// Purpose:         Unit tests for FreeDVInterface: what it reports about
//                  RADE, the transmit and receive pipelines it builds,
//                  and the callsign that travels with the voice.
//=========================================================================

#include <atomic>
#include <chrono>
#include <cmath>
#include <cstring>
#include <memory>
#include <string>
#include <thread>
#include <vector>
#include <sndfile.h>

#include "../../defines.h"
#include "../../freedv_interface.h"
#include "pipeline/IPipelineStep.h"
#include "pipeline/RADEReceiveStep.h"
#include <array>
#include "UtilStubs.h"
#include "../../test/UnitTestCommon.h"

// Defined by main.cpp in the application.
std::string utTxFeatureFile;
std::string utRxFeatureFile;
wxString utFreeDVMode;
std::atomic<bool> g_bwExpandEnabled(false);

#if defined(FREEDV_TEST_WRAP_RADE_STARTUP)
namespace StartupFault {
enum class Point { None, Modem, V1Text, V2Text, Encoder, Decoder };
std::atomic<Point> point{Point::None};
std::atomic<int> live{0};
bool consume(Point expected)
{
    return point.compare_exchange_strong(expected, Point::None);
}
}

extern "C" struct rade* __real_rade_open(char*, int);
extern "C" void __real_rade_close(struct rade*);
extern "C" struct rade* __wrap_rade_open(char* model, int flags)
{
    if (StartupFault::consume(StartupFault::Point::Modem)) return nullptr;
    auto handle = __real_rade_open(model, flags);
    if (handle) ++StartupFault::live;
    return handle;
}
extern "C" void __wrap_rade_close(struct rade* handle)
{
    if (handle) --StartupFault::live;
    __real_rade_close(handle);
}

#define WRAP_STARTUP_HANDLE(openFn, closeFn, Handle, failure) \
    extern "C" Handle __real_##openFn(void); \
    extern "C" void __real_##closeFn(Handle); \
    extern "C" Handle __wrap_##openFn(void) \
    { \
        if (StartupFault::consume(StartupFault::Point::failure)) return nullptr; \
        auto handle = __real_##openFn(); \
        if (handle) ++StartupFault::live; \
        return handle; \
    } \
    extern "C" void __wrap_##closeFn(Handle handle) \
    { \
        if (handle) --StartupFault::live; \
        __real_##closeFn(handle); \
    }

WRAP_STARTUP_HANDLE(rade_v1_text_create, rade_v1_text_destroy, rade_v1_text_t, V1Text)
WRAP_STARTUP_HANDLE(rade_text_create, rade_text_destroy, rade_text_t, V2Text)
WRAP_STARTUP_HANDLE(rade_speech_enc_open, rade_speech_enc_close, rade_speech_enc*, Encoder)
WRAP_STARTUP_HANDLE(rade_speech_dec_open, rade_speech_dec_close, rade_speech_dec*, Decoder)
#undef WRAP_STARTUP_HANDLE
#endif

namespace {

constexpr int MODEM_SAMPLE_RATE = 8000;
constexpr int RADE_SPEECH_RATE = 16000;

template<typename T>
bool check(const char* description, T actual, T expected)
{
    if (actual == expected) return true;
    std::cout << "[" << description << " was " << actual << ", expected " << expected << "] ";
    return false;
}

bool checkText(const char* description, std::string const& actual, std::string const& expected)
{
    if (actual == expected) return true;
    std::cout << "[" << description << " was \"" << actual << "\", expected \"" << expected << "\"] ";
    return false;
}

bool checkTrue(const char* description, bool condition)
{
    if (condition) return true;
    std::cout << "[" << description << "] ";
    return false;
}

// What the receive pipeline reads its settings from and reports sync to.
std::atomic<int> g_rxState(0);
float g_sigPwrAvg = 0.0f;

// How far the user has asked for the received signal to be moved, in Hz.
std::atomic<float> g_rxFreqOffset(0.0f);

// A started FreeDVInterface that's stopped again once the test case is done.
class Interface
{
public:
    explicit Interface(bool usingReliableText = false, RadeMode mode = RadeMode::RADEV1)
    {
        g_rxState = 0;
        g_sigPwrAvg = 0.0f;
        g_rxFreqOffset = 0.0f;
        g_bwExpandEnabled = false;

        dv.start(100, usingReliableText, false, mode);
    }

    ~Interface()
    {
        dv.stop();
    }

    std::unique_ptr<IPipelineStep> transmitPipeline(int speechSampleRate = RADE_SPEECH_RATE)
    {
        return std::unique_ptr<IPipelineStep>(dv.createTransmitPipeline(speechSampleRate, MODEM_SAMPLE_RATE));
    }

    std::unique_ptr<IPipelineStep> receivePipeline(int speechSampleRate = RADE_SPEECH_RATE)
    {
        return std::unique_ptr<IPipelineStep>(dv.createReceivePipeline(
            MODEM_SAMPLE_RATE, speechSampleRate,
            +[]() FREEDV_NONBLOCKING { return &g_rxState; },
            +[]() FREEDV_NONBLOCKING { return g_rxFreqOffset.load(std::memory_order_acquire); },
            +[]() FREEDV_NONBLOCKING { return &g_sigPwrAvg; }));
    }

    FreeDVInterface dv;
};

std::vector<short> tone(int sampleRate, double seconds, double freqHz = 1000.0)
{
    std::vector<short> samples((size_t)(sampleRate * seconds));
    for (size_t i = 0; i < samples.size(); i++)
    {
        samples[i] = (short)(3000.0 * std::sin(2.0 * M_PI * freqHz * i / sampleRate));
    }
    return samples;
}

// Feeds samples to a pipeline 20 ms at a time, as TxRxThread does, and
// returns everything that came out of it.
template<typename AfterChunkFn>
std::vector<short> feed(IPipelineStep& step, std::vector<short> const& samples, AfterChunkFn afterChunk)
{
    const size_t chunkSize = step.getInputSampleRate() / 50;
    std::vector<short> output;
    std::vector<short> chunk(chunkSize);

    for (size_t offset = 0; offset + chunkSize <= samples.size(); offset += chunkSize)
    {
        memcpy(chunk.data(), &samples[offset], chunkSize * sizeof(short));

        int numOutput = 0;
        short* produced = step.execute(chunk.data(), chunkSize, &numOutput);
        if (produced != nullptr && numOutput > 0)
        {
            output.insert(output.end(), produced, produced + numOutput);
        }
        afterChunk();
    }

    return output;
}

std::vector<short> feed(IPipelineStep& step, std::vector<short> const& samples)
{
    return feed(step, samples, []() {});
}

// A tone with noise on top, so that what's encoded varies from frame to
// frame as speech does.
std::vector<short> noisyTone(int sampleRate, double seconds)
{
    auto samples = tone(sampleRate, seconds);
    unsigned int seed = 1;
    for (auto& sample : samples)
    {
        seed = seed * 1103515245u + 12345u;
        sample += (short)((int)((seed >> 16) % 4000) - 2000);
    }
    return samples;
}

// Returns the power in each of 256 evenly spaced frequency bands (up to
// half the sample rate), averaged over the signal in blocks of 512 samples.
std::vector<double> powerSpectrum(std::vector<short> const& samples)
{
    const size_t blockSize = 512;
    std::vector<double> power(blockSize / 2, 0.0);

    for (size_t start = 0; start + blockSize <= samples.size(); start += blockSize)
    {
        for (size_t bin = 1; bin < blockSize / 2; bin++)
        {
            double re = 0.0;
            double im = 0.0;
            for (size_t i = 0; i < blockSize; i++)
            {
                double angle = 2.0 * M_PI * bin * i / blockSize;
                re += samples[start + i] * std::cos(angle);
                im -= samples[start + i] * std::sin(angle);
            }
            power[bin] += re * re + im * im;
        }
    }

    return power;
}

// Returns how much of a signal's energy is above the given frequency (0 to 1).
double shareOfEnergyAbove(std::vector<short> const& samples, int sampleRate, double cutoffHz)
{
    auto power = powerSpectrum(samples);
    double above = 0.0;
    double total = 0.0;

    for (size_t bin = 0; bin < power.size(); bin++)
    {
        if (bin * sampleRate / (2.0 * power.size()) > cutoffHz) above += power[bin];
        total += power[bin];
    }

    return total > 0.0 ? above / total : 0.0;
}

std::string takeReliableText(FreeDVInterface& dv)
{
    const char* text = dv.getReliableText();
    std::string result = text;
    delete[] text;
    return result;
}

// What goes on the air for a few seconds of speech followed by the end of
// over, which is where the callsign (if any) is sent.
std::vector<short> transmitOver(Interface& iface, IPipelineStep& tx, double seconds, bool* endOfOverProduced = nullptr)
{
    auto onAir = feed(tx, noisyTone(RADE_SPEECH_RATE, seconds));

    // The end of over is handed back when the pipeline is next asked for
    // output without being given any input.
    iface.dv.restartTxVocoder();
    short nothing[1] = { 0 };
    int numEndOfOver = 0;
    short* endOfOver = tx.execute(nothing, 0, &numEndOfOver);
    if (endOfOver != nullptr && numEndOfOver > 0)
    {
        onAir.insert(onAir.end(), endOfOver, endOfOver + numEndOfOver);
    }
    if (endOfOverProduced != nullptr) *endOfOverProduced = numEndOfOver > 0;

    onAir.insert(onAir.end(), MODEM_SAMPLE_RATE, 0);
    return onAir;
}

// Decoding the callsign may finish slightly after the audio has.
std::string waitForReliableText(FreeDVInterface& dv)
{
    std::string callsign;
    auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(5);
    while ((callsign = takeReliableText(dv)) == "" && std::chrono::steady_clock::now() < deadline)
    {
        std::this_thread::sleep_for(std::chrono::milliseconds(10));
    }
    return callsign;
}

bool notRunningUntilStarted()
{
    FreeDVInterface dv;

    bool result = true;
    result &= check("running before start", (int)dv.isRunning(), 0);

    dv.start(100, false);
    result &= check("running after start", (int)dv.isRunning(), 1);

    dv.stop();
    result &= check("running after stop", (int)dv.isRunning(), 0);

    // It can be started again afterwards.
    dv.start(100, true);
    result &= check("running after second start", (int)dv.isRunning(), 1);
    dv.stop();
    result &= check("running after second stop", (int)dv.isRunning(), 0);
    return result;
}

bool reportsNamesAndSizes()
{
    Interface iface;

    bool result = true;
    result &= check("running", (int)iface.dv.isRunning(), 1);
    result &= checkText("receive mode name", iface.dv.getCurrentModeStr(), "RADEV1");
    result &= checkText("transmit mode name", iface.dv.getCurrentTxModeStr(), "RADEV1");

    result &= check("transmit modem sample rate", iface.dv.getTxModemSampleRate(), MODEM_SAMPLE_RATE);
    result &= check("transmit speech sample rate", iface.dv.getTxSpeechSampleRate(), RADE_SPEECH_RATE);
    result &= check("receive modem sample rate", iface.dv.getRxModemSampleRate(), MODEM_SAMPLE_RATE);
    result &= check("receive speech sample rate", iface.dv.getRxSpeechSampleRate(), RADE_SPEECH_RATE);
    result &= checkTrue("no transmit speech samples per frame", iface.dv.getTxNumSpeechSamples() > 0);
    result &= check("receive speech samples per frame", iface.dv.getRxNumSpeechSamples(), iface.dv.getTxNumSpeechSamples());
    result &= checkTrue("no receive modem samples per frame", iface.dv.getRxNumModemSamples() > 0);

    // Room is needed for whichever is longer of a frame of voice and the end
    // of over; see transmitFrameSizeOutlivesTheTransmitPipeline below.
    result &= checkTrue("no transmit modem samples per frame", iface.dv.getTxNNomModemSamples() > 0);

    // RADE has no bit error statistics; fixed values keep the display sensible.
    result &= check("total bits", iface.dv.getTotalBits(), 1);
    result &= check("total bit errors", iface.dv.getTotalBitErrors(), 0);
    result &= check("variance", iface.dv.getVariance(), 0.0f);
    result &= check("sync before receiving anything", iface.dv.getSync(), 0);
    result &= check("SNR without sync", iface.dv.getSNREstimate(), 0.0f);
    return result;
}

bool v2UsesItsOwnFrameSizesAndRestartsAsV1()
{
    FreeDVInterface dv;
    if (!dv.start(100, false)) return false;
    const int v1Speech = dv.getTxNumSpeechSamples();
    const int v1Modem = dv.getTxNNomModemSamples();
    dv.stop();
    if (!dv.start(100, true, false, RadeMode::RADEV2)) return false;
    if (!checkTrue("V2 starts without stale mistune", dv.getMistuneState() == MistuneState::UNKNOWN)) return false;
    bool result = checkText("V2 receive identity", dv.getCurrentModeStr(), "RADEV2") &&
        checkText("V2 transmit identity", dv.getCurrentTxModeStr(), "RADEV2") &&
        checkTrue("V2 speech frame differs", dv.getTxNumSpeechSamples() != v1Speech) &&
        checkTrue("V2 modem frame differs", dv.getTxNNomModemSamples() != v1Modem) &&
        check("V2 speech RX/TX sizes", dv.getRxNumSpeechSamples(), dv.getTxNumSpeechSamples());
    dv.stop();
    dv.stop(); // Failed-start cleanup and normal cleanup may both call stop().
    result &= checkTrue("V1 restart", dv.start(100, true));
    result &= checkTrue("V1 has no V2 mistune", dv.getMistuneState() == MistuneState::UNKNOWN);
    result &= checkText("V1 identity restored", dv.getCurrentModeStr(), "RADEV1");
    result &= check("V1 speech frame restored", dv.getTxNumSpeechSamples(), v1Speech);
    dv.stop();
    result &= checkTrue("invalid mode rejected", !dv.start(100, false, false, static_cast<RadeMode>(-1)));
    result &= checkTrue("invalid mode did not start", !dv.isRunning());
    return result;
}

bool v2ReceivesAudioAndTextBeforeEndOfOver()
{
    Interface iface(true, RadeMode::RADEV2);
    iface.dv.setReliableText("K6AQ");
    auto tx = iface.transmitPipeline();
    auto rx = iface.receivePipeline();
    // One 112-bit codeword takes about 4.5 s; allow time for sync and
    // repeated copies. Unlike V1, the callsign must arrive before EOO.
    auto onAir = feed(*tx, noisyTone(RADE_SPEECH_RATE, 20.0));
    bool everSynced = false;
    auto heard = feed(*rx, onAir, [&]() { everSynced |= iface.dv.getSync() != 0; });
    bool result = checkTrue("V2 acquired sync", everSynced) &&
        checkTrue("V2 produced decoded speech", !heard.empty()) &&
        checkText("V2 streaming callsign before EOO", waitForReliableText(iface.dv), "K6AQ");

    iface.dv.restartTxVocoder();
    short nothing[1] = {0};
    int count = 0;
    short* endOfOver = tx->execute(nothing, 0, &count);
    result &= checkTrue("V2 emitted EOO", count > 0);
    std::vector<short> tail(endOfOver, endOfOver + count);
    tail.insert(tail.end(), MODEM_SAMPLE_RATE, 0);
    feed(*rx, tail);
    result &= check("V2 unsynced after EOO", iface.dv.getSync(), 0);
    return result;
}

bool v2WithoutTextStillReceivesAudio()
{
    Interface iface(false, RadeMode::RADEV2);
    iface.dv.setReliableText("K6AQ"); // No text object exists in this session.
    auto tx = iface.transmitPipeline();
    auto rx = iface.receivePipeline();
    auto onAir = transmitOver(iface, *tx, 4.0);
    auto heard = feed(*rx, onAir);
    return checkTrue("V2 speech with reporting disabled", !heard.empty()) &&
        checkText("V2 text stays disabled", takeReliableText(iface.dv), "");
}

bool receivesItsOwnTransmissionAndCallsign()
{
    Interface iface(true);
    iface.dv.setReliableText("K6AQ");

    auto tx = iface.transmitPipeline();
    auto rx = iface.receivePipeline();

    bool result = true;
    result &= checkText("callsign before receiving anything", takeReliableText(iface.dv), "");

    bool endOfOverProduced = false;
    auto onAir = transmitOver(iface, *tx, 10.0, &endOfOverProduced);
    result &= checkTrue("no end of over was produced", endOfOverProduced);

    bool everSynced = false;
    bool syncReportedToOwner = false;
    float bestSnr = -100.0f;
    float offsetWhileSynced = 1000.0f;
    auto heard = feed(*rx, onAir, [&]() {
        if (iface.dv.getSync() != 0)
        {
            everSynced = true;
            syncReportedToOwner |= g_rxState.load() != 0;
            bestSnr = std::max(bestSnr, iface.dv.getSNREstimate());
            offsetWhileSynced = iface.dv.getCurrentRxModemOffset();
        }
    });

    result &= checkTrue("never synced to its own signal", everSynced);
    result &= checkTrue("sync was never reported to pipeline's owner", syncReportedToOwner);
    result &= checkTrue("SNR of a clean signal was not above 10 dB", bestSnr > 10.0f);
    result &= checkTrue("frequency offset of a signal with none was 5 Hz or more", std::fabs(offsetWhileSynced) < 5.0f);
    result &= checkTrue("no speech was produced", !heard.empty());
    result &= check("sync once the over has ended", iface.dv.getSync(), 0);
    result &= check("sync reported to pipeline's owner once the over has ended", g_rxState.load(), 0);
    result &= check("SNR once the over has ended", iface.dv.getSNREstimate(), 0.0f);

    result &= checkText("callsign received", waitForReliableText(iface.dv), "K6AQ");

    // It's remembered until asked to be forgotten.
    result &= checkText("callsign when asked again", takeReliableText(iface.dv), "K6AQ");
    iface.dv.resetReliableText();
    result &= checkText("callsign after reset", takeReliableText(iface.dv), "");
    return result;
}

bool noCallsignIsReceivedUnlessReliableTextIsInUse()
{
    // The other station sends its callsign, but this one isn't looking for it.
    std::vector<short> onAir;
    {
        Interface sender(true);
        sender.dv.setReliableText("K6AQ");
        auto tx = sender.transmitPipeline();
        onAir = transmitOver(sender, *tx, 4.0);
    }

    Interface iface(false);
    iface.dv.setReliableText("W1AW"); // has nothing to apply to
    auto rx = iface.receivePipeline();

    bool everSynced = false;
    feed(*rx, onAir, [&]() { everSynced |= iface.dv.getSync() != 0; });
    std::this_thread::sleep_for(std::chrono::milliseconds(200));

    bool result = true;
    result &= checkTrue("never synced to the other station's signal", everSynced);
    result &= checkText("callsign received", takeReliableText(iface.dv), "");
    return result;
}

bool staysUnsyncedWhenNothingIsReceived()
{
    Interface iface;
    auto rx = iface.receivePipeline();

    bool everSynced = false;
    feed(*rx, std::vector<short>(MODEM_SAMPLE_RATE * 2, 0), [&]() { everSynced |= iface.dv.getSync() != 0; });

    bool result = true;
    result &= checkTrue("synced to silence", !everSynced);
    result &= check("sync reported to pipeline's owner", g_rxState.load(), 0);
    result &= check("SNR", iface.dv.getSNREstimate(), 0.0f);
    return result;
}

bool receiveFrequencyOffsetMovesSignalBeforeDemodulating()
{
    const float OFFSET_HZ = 20.0f;

    std::vector<short> onAir;
    {
        Interface sender;
        auto tx = sender.transmitPipeline();
        onAir = feed(*tx, noisyTone(RADE_SPEECH_RATE, 4.0));
    }

    // The demodulator reports how far off frequency it finds the signal,
    // which shows whether it was moved before reaching it.
    auto offsetSeenByDemodulator = [&](float requestedOffset) {
        Interface iface;
        g_rxFreqOffset = requestedOffset;
        auto rx = iface.receivePipeline();

        float offsetWhileSynced = 1000.0f;
        feed(*rx, onAir, [&]() {
            if (iface.dv.getSync() != 0) offsetWhileSynced = iface.dv.getCurrentRxModemOffset();
        });
        return offsetWhileSynced;
    };

    float without = offsetSeenByDemodulator(0.0f);
    float with = offsetSeenByDemodulator(OFFSET_HZ);

    bool result = true;
    result &= checkTrue("did not sync without an offset", without != 1000.0f);
    result &= checkTrue("did not sync with an offset", with != 1000.0f);
    if (std::fabs(std::fabs(with - without) - OFFSET_HZ) > 5.0f)
    {
        std::cout << "[demodulator saw the signal move by " << (with - without) << " Hz, expected " << OFFSET_HZ << " either way] ";
        result = false;
    }
    return result;
}

bool bandwidthExpansionAddsHighFrequencies()
{
    constexpr int SPEAKER_SAMPLE_RATE = 48000;

    // RADE produces speech sampled at 16 kHz, which has nothing above 8 kHz
    // unless bandwidth expansion puts something there.
    auto shareAbove8kHz = [](bool expand) {
        Interface iface;
        g_bwExpandEnabled = expand;

        auto tx = iface.transmitPipeline();
        auto rx = iface.receivePipeline(SPEAKER_SAMPLE_RATE);

        auto heard = feed(*rx, feed(*tx, noisyTone(RADE_SPEECH_RATE, 4.0)));
        return heard.empty() ? -1.0 : shareOfEnergyAbove(heard, SPEAKER_SAMPLE_RATE, 9000.0);
    };

    double without = shareAbove8kHz(false);
    double with = shareAbove8kHz(true);

    bool result = true;
    result &= checkTrue("nothing was heard without expansion", without >= 0.0);
    result &= checkTrue("nothing was heard with expansion", with >= 0.0);
    if (without > 0.001)
    {
        std::cout << "[share of energy above 9 kHz without expansion was " << without << "] ";
        result = false;
    }
    if (with < without * 10.0 || with < 0.001)
    {
        std::cout << "[share of energy above 9 kHz was " << with << " with expansion and " << without << " without] ";
        result = false;
    }
    return result;
}

// FreeDV's shutdown paths let go of the interface while it's still running
// (the main window's on close, for one): the destructor has to do the
// stopping, and stopping an already stopped interface again has to be
// harmless too.
bool destroyingARunningInterfaceStopsIt()
{
    FreeDVInterface* dv = new FreeDVInterface();
    dv->start(100, false);
    if (!dv->isRunning())
    {
        std::cout << "[start() left the interface not running] ";
        delete dv;
        return false;
    }

    // Deleted while it's running: the destructor stops it.
    delete dv;

    // And an interface stopped the usual way stops once more on the way out
    // without anything going wrong.
    FreeDVInterface stopped;
    stopped.start(100, false);
    stopped.stop();
    return true;
}

// Starting with verbose on (what FreeDV does with its debug console option)
// brings the interface up with RADE's own commentary left in.
bool startingVerboseBringsTheInterfaceUp()
{
    FreeDVInterface dv;
    dv.start(100, false, true);
    bool running = dv.isRunning();
    dv.stop();
    if (!running)
    {
        std::cout << "[verbose start() did not bring the interface up] ";
        return false;
    }
    return true;
}

// Reliable text can be asked for at any time, including before there's an
// interface to carry it: there's nothing to change and nothing to fall over.
bool reliableTextAskedForBeforeStartingIsIgnored()
{
    FreeDVInterface dv;
    if (dv.isRunning())
    {
        std::cout << "[an interface that was never started reported as running] ";
        return false;
    }
    dv.setReliableText("TESTCALL");
    if (dv.isRunning())
    {
        std::cout << "[setReliableText() started the interface] ";
        return false;
    }
    return true;
}

// The figure for how big a transmit frame has to be doesn't depend on a
// transmit pipeline happening to exist: the TX thread owns that pipeline and
// frees it when the session ends, while other threads still ask for the size.
bool transmitFrameSizeOutlivesTheTransmitPipelineForMode(RadeMode mode)
{
    Interface iface(false, mode);

    int withoutPipeline = iface.dv.getTxNNomModemSamples();

    auto tx = iface.transmitPipeline();
    int withPipeline = iface.dv.getTxNNomModemSamples();

    // The TX thread is done with the pipeline, which takes the RADE transmit
    // step inside it with it.
    tx.reset();

    bool result = checkTrue("no transmit frame size before transmitting", withoutPipeline > 0);
    result &= checkTrue("no transmit frame size while transmitting", withPipeline > 0);
    result &= check("transmit frame size after the pipeline is gone",
        iface.dv.getTxNNomModemSamples(), withPipeline);
    return result;
}

bool transmitFrameSizeOutlivesTheTransmitPipeline()
{
    return transmitFrameSizeOutlivesTheTransmitPipelineForMode(RadeMode::RADEV1) &&
           transmitFrameSizeOutlivesTheTransmitPipelineForMode(RadeMode::RADEV2);
}

// The UI writes the RX statistics block from handlers that can land after
// another thread has stopped the modem (the Analog toggle clears the SNR
// readout), so it has to outlive the session that filled it.
bool rxStatsOutliveTheModemForMode(RadeMode mode)
{
    FreeDVInterface dv;

    bool result = true;
    result &= checkTrue("no RX statistics before starting", dv.getCurrentRxModemStats() != nullptr);

    dv.start(100, false, false, mode);
    dv.getCurrentRxModemStats()->snr_est = 12.0f;
    dv.stop();

    // The spectrum the receive pipeline computes needs the FFT the block was
    // opened with; stopping mustn't leave the next session with a closed one.
    result &= checkTrue("RX spectrum's FFT closed by stopping",
        dv.getCurrentRxModemStats()->fft_cfg != nullptr);

    // Written after the stop, as the UI can.
    dv.getCurrentRxModemStats()->snr_est = 5.0f;
    dv.getCurrentRxModemStats()->sync_metric = 0.75f;

    dv.start(100, false, false, mode);
    result &= check("RX SNR carried into the new session",
        dv.getCurrentRxModemStats()->snr_est, 0.0f);
    result &= check("RX sync metric carried into the new session",
        dv.getCurrentRxModemStats()->sync_metric, 0.0f);
    dv.stop();
    return result;
}

bool rxStatsOutliveTheModem()
{
    return rxStatsOutliveTheModemForMode(RadeMode::RADEV1) &&
           rxStatsOutliveTheModemForMode(RadeMode::RADEV2);
}

// A new callsign can be handed over on one thread (Settings, reporting
// restarted mid-session) while another is turning the modem off.
bool callsignChangeWhileAnotherThreadStopsForMode(RadeMode mode)
{
    Interface iface(true, mode);

    std::atomic<bool> finished{false};
    std::atomic<int> changes{0};

    std::thread handingOverCallsign([&]() {
        while (!finished.load(std::memory_order_acquire))
        {
            iface.dv.setReliableText("K6AQ");
            changes.fetch_add(1, std::memory_order_relaxed);
        }
    });

    std::this_thread::sleep_for(std::chrono::milliseconds(20));
    iface.dv.stop();

    finished.store(true, std::memory_order_release);
    handingOverCallsign.join();

    if (changes.load() == 0)
    {
        std::cout << "[no callsign change overlapped the stop] ";
        return false;
    }
    return true;
}

bool callsignChangeWhileAnotherThreadStops()
{
    return callsignChangeWhileAnotherThreadStopsForMode(RadeMode::RADEV1) &&
           callsignChangeWhileAnotherThreadStopsForMode(RadeMode::RADEV2);
}

// Queries may overlap UI/worker shutdown. They must never use a cached raw
// modem or pipeline pointer after stop, nor block the audio callback.
bool frameSizeQueriesRemainSafeWhileStoppingForMode(RadeMode mode)
{
    Interface iface(false, mode);
    const int tx = iface.dv.getTxNNomModemSamples();
    const int rx = iface.dv.getRxNumModemSamples();
    const int speech = iface.dv.getTxNumSpeechSamples();
    std::atomic<bool> done{false};
    std::atomic<bool> entered{false};
    std::atomic<bool> valid{true};
    std::thread reader([&]() {
        entered.store(true);
        while (!done.load())
        {
            const int a = iface.dv.getTxNNomModemSamples();
            const int b = iface.dv.getRxNumModemSamples();
            const int c = iface.dv.getRxNumSpeechSamples();
            if ((a != 0 && a != tx) || (b != 0 && b != rx) || (c != 0 && c != speech))
                valid.store(false);
        }
    });
    while (!entered.load()) std::this_thread::yield();
    iface.dv.stop();
    done.store(true);
    reader.join();
    return valid.load() && iface.dv.getTxNNomModemSamples() == 0 &&
           iface.dv.getRxNumModemSamples() == 0 && iface.dv.getTxNumSpeechSamples() == 0 &&
           iface.dv.getRxNumSpeechSamples() == 0;
}

bool frameSizeQueriesRemainSafeWhileStopping()
{
    return frameSizeQueriesRemainSafeWhileStoppingForMode(RadeMode::RADEV1) &&
           frameSizeQueriesRemainSafeWhileStoppingForMode(RadeMode::RADEV2);
}

bool stoppedFrameSizesAreZeroForMode(RadeMode mode)
{
    FreeDVInterface dv;
    if (dv.getTxNNomModemSamples() || dv.getRxNumModemSamples() ||
        dv.getTxNumSpeechSamples() || dv.getRxNumSpeechSamples()) return false;
    if (!dv.start(100, false, false, mode)) return false;
    // A second start is rejected without replacing the live session.
    if (dv.start(100, false, false, mode) || !dv.isRunning()) return false;
    dv.stop();
    dv.stop();
    return !dv.isRunning() && dv.getTxNNomModemSamples() == 0 &&
           dv.getRxNumModemSamples() == 0 && dv.getTxNumSpeechSamples() == 0 &&
           dv.getRxNumSpeechSamples() == 0;
}

bool stoppedFrameSizesAreZero()
{
    return stoppedFrameSizesAreZeroForMode(RadeMode::RADEV1) &&
           stoppedFrameSizesAreZeroForMode(RadeMode::RADEV2);
}

// Public frame contracts at the approved pin. No private RADE/Opus headers.
bool bothModeFrameAndEooContracts()
{
    for (auto mode : RadeModes::selectable)
    {
        char model[1] = {0};
        auto reference = std::unique_ptr<struct rade, decltype(&rade_close)>(
            rade_open(model, RADE_USE_C_ENCODER | RADE_USE_C_DECODER | RADE_VERBOSE_0 |
                      (mode == RadeMode::RADEV2 ? RADE_MODE_V2 : 0)), &rade_close);
        if (!reference) return false;
        const bool v2 = mode == RadeMode::RADEV2;
        const int features = rade_n_features_in_out(reference.get());
        const int eoo = rade_n_tx_eoo_out(reference.get());
        if (!check("public features per modem frame", features, v2 ? 144 : 432) ||
            !check("public modem samples per frame", rade_n_tx_out(reference.get()), v2 ? 320 : 960) ||
            !check("public EOO samples", eoo, v2 ? 960 : 1152)) return false;
        Interface iface(false, mode);
        if (!iface.dv.isRunning()) return false;
        if (!check("speech frame dimensions", iface.dv.getTxNumSpeechSamples(),
                   (features / RADE_SPEECH_NB_FEATURES) * RADE_SPEECH_FRAME_SAMPLES) ||
            !check("RX frame bound", iface.dv.getRxNumModemSamples(), rade_nin_max(reference.get())) ||
            !check("EOO including 200 ms tail", iface.dv.getTxNNomModemSamples(), eoo + 1600)) return false;
        auto tx = iface.transmitPipeline();
        iface.dv.restartTxVocoder();
        int samples = 0;
        tx->execute(nullptr, 0, &samples);
        if (!check("emitted EOO matches sizing contract", samples, eoo + 1600)) return false;
        tx.reset();
        if (!check("sizing survives pipeline destruction", iface.dv.getTxNNomModemSamples(), eoo + 1600)) return false;
    }
    return true;
}

struct EooObservation
{
    rade_v1_text_t text = rade_v1_text_create();
    int expected = 0;
    int calls = 0;
    bool validCount = true;
    std::array<char, 9> callsign{};
    EooObservation()
    {
        rade_v1_text_enable_stats_output(text, false);
        rade_v1_text_set_rx_callback(text, [](rade_v1_text_t, const char* value, int count, void* state) {
            auto* self = static_cast<EooObservation*>(state);
            if (count >= 0 && count <= 8)
            {
                self->callsign.fill(0);
                std::memcpy(self->callsign.data(), value, count);
            }
        }, this);
    }
    ~EooObservation() { rade_v1_text_destroy(text); }
    static void receive(void* context, const float* data, int count) FREEDV_NONBLOCKING
    {
        auto* self = static_cast<EooObservation*>(context);
        ++self->calls;
        self->validCount &= count == self->expected;
        if (count != self->expected) return;
        FREEDV_BEGIN_VERIFIED_SAFE
        rade_v1_text_rx(self->text, data, count / 2);
        FREEDV_END_VERIFIED_SAFE
    }
};

bool backendObserverIsV1OnlyAndBorrowedDataDecodes()
{
    for (auto mode : RadeModes::selectable)
    {
        Interface source(true, mode);
        source.dv.setReliableText("K6AQ");
        auto tx = source.transmitPipeline();
        auto waveform = transmitOver(source, *tx, 10.0);
        char model[1] = {0};
        auto modem = std::unique_ptr<struct rade, decltype(&rade_close)>(rade_open(model,
            RADE_USE_C_ENCODER | RADE_USE_C_DECODER | RADE_VERBOSE_0 |
            (mode == RadeMode::RADEV2 ? RADE_MODE_V2 : 0)), &rade_close);
        auto decoder = std::unique_ptr<rade_speech_dec, decltype(&rade_speech_dec_close)>(
            rade_speech_dec_open(), &rade_speech_dec_close);
        if (!modem || !decoder) return false;
        EooObservation observation;
        observation.expected = rade_n_eoo_bits(modem.get());
        RADEReceiveStep rx(modem.get(), decoder.get(), nullptr,
            +[](RADEReceiveStep*) FREEDV_NONBLOCKING {},
            +[]() FREEDV_NONBLOCKING { return 0.0f; }, &EooObservation::receive, &observation);
        const auto speech = feed(rx, waveform);
        if (speech.empty() || !observation.validCount) return false;
        if (mode == RadeMode::RADEV1)
        {
            if (observation.calls != 1 || std::strcmp(observation.callsign.data(), "K6AQ")) return false;
        }
        else if (observation.calls != 0) return false;
    }
    return true;
}

// These WAVs were recorded before this implementation; no test-generated
// reference can accidentally validate the same encoder/decoder regression.
bool preservedWaveformFixturesDecodeInTheirOwnModes()
{
    for (auto mode : RadeModes::selectable)
    {
        const char* file = mode == RadeMode::RADEV1 ? "/all_radev1.wav" : "/all_radev2.wav";
        const std::string path = std::string(FREEDV_WAVE_FIXTURE_DIR) + file;
        SF_INFO info{};
        auto wav = std::unique_ptr<SNDFILE, decltype(&sf_close)>(sf_open(path.c_str(), SFM_READ, &info), &sf_close);
        // Windows CI relocates the binaries and fixtures together.
        if (!wav) wav.reset(sf_open(file + 1, SFM_READ, &info));
        if (!wav || info.samplerate != MODEM_SAMPLE_RATE || info.channels != 1 || info.frames <= 0)
            return checkTrue("required waveform fixture missing or incompatible", false);
        std::vector<short> samples(static_cast<size_t>(info.frames));
        if (sf_readf_short(wav.get(), samples.data(), info.frames) != info.frames) return false;
        Interface iface(true, mode);
        if (!iface.dv.isRunning()) return false;
        auto rx = iface.receivePipeline();
        bool synced = false;
        const auto speech = feed(*rx, samples, [&] { synced |= iface.dv.getSync() != 0; });
        if (!synced || speech.empty()) return false;
    }
    return true;
}

bool stoppedModeChangesAndInvalidStartupCanRetry()
{
    FreeDVInterface dv;
    for (int cycle = 0; cycle < 2; ++cycle)
    {
        for (auto mode : RadeModes::selectable)
        {
            const std::string previous = dv.getCurrentModeStr();
            if (dv.start(100, true, false, static_cast<RadeMode>(-1)) || dv.isRunning()) return false;
            if (!checkText("failed start preserves active identity", dv.getCurrentModeStr(), previous)) return false;
            if (dv.getTxNNomModemSamples() || dv.getTxNumSpeechSamples() ||
                dv.getRxNumModemSamples() || dv.getRxNumSpeechSamples()) return false;
            if (!dv.start(100, true, false, mode)) return false;
            if (!checkText("selected active identity", dv.getCurrentModeStr(), RadeModes::ProtocolName(mode))) return false;
            dv.stop();
            dv.stop();
        }
    }
    return true;
}

#if defined(FREEDV_TEST_WRAP_RADE_STARTUP)
bool checkedStartupFailuresCleanUpAndRetry()
{
    struct Disarm { ~Disarm() { StartupFault::point.store(StartupFault::Point::None); } } disarm;
    using Point = StartupFault::Point;
    FreeDVInterface dv;
    auto stats = dv.getCurrentRxModemStats();
    auto fft = stats->fft_cfg;
    for (auto mode : RadeModes::selectable)
    {
        for (auto point : { Point::Modem, mode == RadeMode::RADEV2 ? Point::V2Text : Point::V1Text,
                            Point::Decoder, Point::Encoder })
        {
            const std::string previous = dv.getCurrentModeStr();
            StartupFault::point.store(point);
            if (dv.start(100, true, false, mode)) return false;
            if (StartupFault::point.load() != Point::None || StartupFault::live.load() != 0) return false;
            if (dv.isRunning() || dv.getTxNNomModemSamples() || dv.getTxNumSpeechSamples() ||
                dv.getRxNumModemSamples() || dv.getRxNumSpeechSamples()) return false;
            if (!checkText("failed initialization preserves identity", dv.getCurrentModeStr(), previous)) return false;
            if (dv.getCurrentRxModemStats() != stats || stats->fft_cfg != fft) return false;
            dv.stop();
            if (!dv.start(100, true, false, mode)) return false;
            if (!checkText("retry starts selected mode", dv.getCurrentModeStr(), RadeModes::ProtocolName(mode))) return false;
            dv.stop();
            if (StartupFault::live.load() != 0) return false;
        }
    }
    return true;
}
#endif

} // namespace

int main()
{
    executeTestCase("notRunningUntilStarted", notRunningUntilStarted);
    executeTestCase("reportsNamesAndSizes", reportsNamesAndSizes);
    executeTestCase("v2UsesItsOwnFrameSizesAndRestartsAsV1", v2UsesItsOwnFrameSizesAndRestartsAsV1);
    executeTestCase("v2ReceivesAudioAndTextBeforeEndOfOver", v2ReceivesAudioAndTextBeforeEndOfOver);
    executeTestCase("v2WithoutTextStillReceivesAudio", v2WithoutTextStillReceivesAudio);
    executeTestCase("receivesItsOwnTransmissionAndCallsign", receivesItsOwnTransmissionAndCallsign);
    executeTestCase("noCallsignIsReceivedUnlessReliableTextIsInUse", noCallsignIsReceivedUnlessReliableTextIsInUse);
    executeTestCase("staysUnsyncedWhenNothingIsReceived", staysUnsyncedWhenNothingIsReceived);
    executeTestCase("receiveFrequencyOffsetMovesSignalBeforeDemodulating", receiveFrequencyOffsetMovesSignalBeforeDemodulating);
    executeTestCase("bandwidthExpansionAddsHighFrequencies", bandwidthExpansionAddsHighFrequencies);
    executeTestCase("destroyingARunningInterfaceStopsIt", destroyingARunningInterfaceStopsIt);
    executeTestCase("startingVerboseBringsTheInterfaceUp", startingVerboseBringsTheInterfaceUp);
    executeTestCase("reliableTextAskedForBeforeStartingIsIgnored", reliableTextAskedForBeforeStartingIsIgnored);
    executeTestCase("transmitFrameSizeOutlivesTheTransmitPipeline", transmitFrameSizeOutlivesTheTransmitPipeline);
    executeTestCase("rxStatsOutliveTheModem", rxStatsOutliveTheModem);
    executeTestCase("callsignChangeWhileAnotherThreadStops", callsignChangeWhileAnotherThreadStops);

    executeTestCase("frameSizeQueriesRemainSafeWhileStopping", frameSizeQueriesRemainSafeWhileStopping);
    executeTestCase("stoppedFrameSizesAreZero", stoppedFrameSizesAreZero);
    executeTestCase("bothModeFrameAndEooContracts", bothModeFrameAndEooContracts);
    executeTestCase("backendObserverIsV1OnlyAndBorrowedDataDecodes", backendObserverIsV1OnlyAndBorrowedDataDecodes);
    executeTestCase("preservedWaveformFixturesDecodeInTheirOwnModes", preservedWaveformFixturesDecodeInTheirOwnModes);
    executeTestCase("stoppedModeChangesAndInvalidStartupCanRetry", stoppedModeChangesAndInvalidStartupCanRetry);
#if defined(FREEDV_TEST_WRAP_RADE_STARTUP)
    executeTestCase("checkedStartupFailuresCleanUpAndRetry", checkedStartupFailuresCleanUpAndRetry);
#endif
    return testResult();
}
