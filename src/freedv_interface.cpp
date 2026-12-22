//==========================================================================
// Name:            freedv_interface.cpp
// Purpose:         Implements a wrapper around the Codec2 FreeDV interface.
// Created:         March 31, 2021
// Authors:         Mooneer Salem
// 
// License:
//
//  This program is free software; you can redistribute it and/or modify
//  it under the terms of the GNU Lesser General Public License version 2.1,
//  as published by the Free Software Foundation.  This program is
//  distributed in the hope that it will be useful, but WITHOUT ANY
//  WARRANTY; without even the implied warranty of MERCHANTABILITY or
//  FITNESS FOR A PARTICULAR PURPOSE.  See the GNU Lesser General Public
//  License for more details.
//
//  You should have received a copy of the GNU Lesser General Public License
//  along with this program; if not, see <http://www.gnu.org/licenses/>.
//
//==========================================================================

#if defined(__clang__)
#if defined(__has_feature) && __has_feature(realtime_sanitizer)
#include <sanitizer/rtsan_interface.h>
#endif // defined(__has_feature) && __has_feature(realtime_sanitizer)
#endif // defined(__clang__)

#include <future>
#include <atomic>
#include <new>
#include <memory>
#include <vector>

#include "main.h"
#include "pipeline/RADEReceiveStep.h"
#include "pipeline/RADETransmitStep.h"
#include "pipeline/AudioPipeline.h"
#include "pipeline/BandwidthExpandStep.h"
#include "pipeline/EitherOrStep.h"

#include "util/logging/ulog.h"

using namespace std::placeholders;

#include <wx/string.h>
extern wxString utFreeDVMode;

extern std::atomic<bool> g_bwExpandEnabled;

FreeDVInterface::FreeDVInterface() :
    textRxFunc_(nullptr),
    modemStatsList_(nullptr),
    rade_(nullptr),
    speechDec_(nullptr),
    speechEnc_(nullptr),
    radeTxStep_(nullptr),
    activeMode_(RadeMode::RADEV1),
    sync_(0),
    mistuneState_(0),
    radeSnr_(0),
    rxFreqOffset_(0.0f),
    radeTextPtr_(nullptr),
    radeV1TextPtr_(nullptr),
    reliableTextFifo_(RELIABLE_TEXT_FIFO_SIZE + 1)
{
    modemStatsList_ = new MODEM_STATS[1]();
    modem_stats_open(&modemStatsList_[0]);
}

FreeDVInterface::~FreeDVInterface()
{
    stop();
    modem_stats_close(&modemStatsList_[0]);
    delete[] modemStatsList_;
}

void FreeDVInterface::OnRadeTextRx_(rade_text_t, const char* txt_ptr, int, void* state) 
{
    log_info("FreeDVInterface::OnRadeTextRx_: received %s", txt_ptr);
    
    FreeDVInterface* obj = (FreeDVInterface*)state;
    assert(obj != nullptr);
    
    char tmpBuf[RELIABLE_TEXT_FIFO_SIZE];
    memset(tmpBuf, 0, RELIABLE_TEXT_FIFO_SIZE);
    strncpy(tmpBuf, txt_ptr, RELIABLE_TEXT_FIFO_SIZE - 1);
    obj->reliableTextFifo_.write(tmpBuf, RELIABLE_TEXT_FIFO_SIZE);
}

void FreeDVInterface::OnRadeV1TextRx_(rade_v1_text_t, const char* text, int length, void* state)
{
    OnRadeTextRx_(nullptr, text, length, state);
}

void FreeDVInterface::OnV1Eoo_(void* state, const float* samples, int count) FREEDV_NONBLOCKING
{
    auto* iface = static_cast<FreeDVInterface*>(state);
    if (iface->radeV1TextPtr_ != nullptr && count == static_cast<int>(iface->v1EncodeBuffer_.size()))
    {
        // Fixed-size QPSK decode: startup-built graph, stack scratch, async log
        // and fixed-FIFO callback. This keeps RTSAN runtime checks enabled,
        // like the official backend's rade_text_rx_symbol() boundary.
        FREEDV_BEGIN_VERIFIED_SAFE
        rade_v1_text_rx(iface->radeV1TextPtr_, samples, count / 2);
        FREEDV_END_VERIFIED_SAFE
    }
}

void FreeDVInterface::resetReliableText()
{
    std::unique_lock<std::mutex> lock(reliableTextMutex_);
    receivedReliableText_ = "";
    reliableTextFifo_.reset();
}

const char* FreeDVInterface::getReliableText()
{    
    std::unique_lock<std::mutex> lock(reliableTextMutex_);
    
    if (reliableTextFifo_.numUsed() > 0)
    {
        char tmpBuf[RELIABLE_TEXT_FIFO_SIZE] = { 0 };
        if (reliableTextFifo_.read(tmpBuf, RELIABLE_TEXT_FIFO_SIZE) == 0)
        {
            receivedReliableText_ = tmpBuf;
        }
    }
    
    char* ret = new char[receivedReliableText_.size() + 1];
    assert(ret != nullptr);
    
    if (receivedReliableText_.size() > 0)
    {
        strncpy(ret, receivedReliableText_.c_str(), receivedReliableText_.size());
    }
    ret[receivedReliableText_.size()] = 0;
    return ret;
}

bool FreeDVInterface::start(int, bool usingReliableText, bool verbose, RadeMode mode)
{
    std::lock_guard<std::mutex> lock(modemLifetimeMutex_);
    if (isRunning() || !RadeModes::CanStart(mode)) return false;
    if (modemStatsList_[0].fft_cfg == nullptr)
    {
        log_error("RADE startup: could not allocate spectrum FFT state");
        return false;
    }

    sync_.store(0, std::memory_order_release);
    radeSnr_.store(0, std::memory_order_release);
    rxFreqOffset_.store(0.0f, std::memory_order_release);
    mistuneState_.store(0, std::memory_order_release);
    // Previous processing workers are joined before restart. Retain the
    // interface-owned statistics block and FFT while clearing session data.
    auto fftCfg = modemStatsList_[0].fft_cfg;
    memset(&modemStatsList_[0], 0, sizeof(MODEM_STATS));
    modemStatsList_[0].fft_cfg = fftCfg;

    try
    {
        char modelFile[1] = {0};
        const int flags = RADE_USE_C_ENCODER | RADE_USE_C_DECODER |
            (mode == RadeMode::RADEV2 ? RADE_MODE_V2 : 0) | (verbose ? 0 : RADE_VERBOSE_0);
        auto rade = rade_open(modelFile, flags);
        if (rade == nullptr)
        {
            log_error("%s startup: rade_open failed", RadeModes::ProtocolName(mode));
            return false;
        }
        std::unique_ptr<struct rade, decltype(&rade_close)> pending(rade, &rade_close);
        const int features = rade_n_features_in_out(rade);
        const int txSamples = rade_n_tx_out(rade);
        const int rxSamples = rade_nin_max(rade);
        if (features <= 0 || features % RADE_SPEECH_NB_FEATURES != 0 ||
            txSamples <= 0 || rxSamples <= 0 || rade_n_tx_eoo_out(rade) <= 0 ||
            (mode == RadeMode::RADEV2 && rade_n_eoo_bits(rade) != 0) ||
            (mode == RadeMode::RADEV1 &&
             (rade_n_eoo_bits(rade) < 112 || rade_n_eoo_bits(rade) % 2 != 0)))
        {
            log_error("%s startup: incompatible modem frame dimensions", RadeModes::ProtocolName(mode));
            return false; // pending owns the only resource so far; no fallback.
        }

        // Warm only a separate instance; never change the live modem's sync
        // state with dummy inference. A failed optional warmup is tolerated.
        auto warmup = std::unique_ptr<struct rade, decltype(&rade_close)>(
            rade_open(modelFile, flags | RADE_VERBOSE_0), &rade_close);
        if (warmup)
        {
            std::vector<float> warmFeatures(rade_n_features_in_out(warmup.get()), 0.0f);
            std::vector<RADE_COMP> txOut(rade_n_tx_out(warmup.get()));
            rade_tx(warmup.get(), txOut.data(), warmFeatures.data());
            std::vector<RADE_COMP> rxIn(rade_nin_max(warmup.get()));
            int hasEoo = 0;
            rade_rx(warmup.get(), warmFeatures.data(), &hasEoo, nullptr, rxIn.data());
        }
        warmup.reset();

        if (usingReliableText)
        {
            if (mode == RadeMode::RADEV2)
            {
                radeTextPtr_ = rade_text_create();
                if (radeTextPtr_ == nullptr)
                {
                    stopLocked_();
                    return false;
                }
                rade_text_set_rx_callback(radeTextPtr_, &FreeDVInterface::OnRadeTextRx_, this);
                rade_text_enable_stats_output(radeTextPtr_, utFreeDVMode != "");
            }
            else
            {
                radeV1TextPtr_ = rade_v1_text_create();
                v1EncodeBuffer_.resize(rade_n_eoo_bits(rade));
                preparedV1Eoo_.configure(rade_n_eoo_bits(rade));
                if (radeV1TextPtr_ == nullptr)
                {
                    stopLocked_();
                    return false;
                }
                rade_v1_text_set_rx_callback(radeV1TextPtr_, &FreeDVInterface::OnRadeV1TextRx_, this);
                rade_v1_text_enable_stats_output(radeV1TextPtr_, utFreeDVMode != "");
            }
        }

        // Decoder open primes synthesis with silence. These opaque handles
        // belong to this session; only their owning processing worker uses
        // each once pipelines start, and both workers join before cleanup.
        speechDec_ = rade_speech_dec_open();
        speechEnc_ = rade_speech_enc_open();
        if (speechDec_ == nullptr || speechEnc_ == nullptr)
        {
            log_error("%s startup: speech codec allocation failed", RadeModes::ProtocolName(mode));
            stopLocked_();
            return false;
        }
        txSpeechSamples_.store((features / RADE_SPEECH_NB_FEATURES) * RADE_SPEECH_FRAME_SAMPLES,
                               std::memory_order_release);
        // The backend helper queries the selected modem (V1 or V2) and adds
        // the same 200 ms tail emitted by both transmit implementations.
        txModemFrameSamples_.store(std::max(txSamples, RADETransmitStep::EooLengthInSamples(rade)),
                                   std::memory_order_release);
        rxModemFrameSamples_.store(rxSamples, std::memory_order_release);
        // Publish identity only after all initialization has succeeded, and
        // before isRunning(): the persisted choice is never a live identity.
        activeMode_.store(mode, std::memory_order_release);
        rade_.store(pending.release(), std::memory_order_release);
        return true;
    }
    catch (const std::bad_alloc&)
    {
        log_error("RADE startup: memory allocation failed");
        stopLocked_();
        return false;
    }
}

void FreeDVInterface::stop()
{
    std::lock_guard<std::mutex> lock(modemLifetimeMutex_);

    stopLocked_();
}

void FreeDVInterface::stopLocked_()
{
    // Reachable twice on a shutdown race between a Stop click's
    // "TurningOff" thread and OnExit() (both serialize on stoppingMutex;
    // this function is also idempotent as a backstop so the second call
    // is a no-op instead of closing handles that are already gone).
    
    if (radeV1TextPtr_ != nullptr)
    {
        rade_v1_text_destroy(radeV1TextPtr_);
        radeV1TextPtr_ = nullptr;
    }
    
    if (radeTextPtr_ != nullptr)
    {
        rade_text_destroy(radeTextPtr_);
        radeTextPtr_ = nullptr;
    }

    // Processing threads have been joined by the caller. Size getters never
    // touch this handle, including one they could have loaded before closure.
    auto rade = rade_.exchange(nullptr);
    txSpeechSamples_.store(0, std::memory_order_release);
    txModemFrameSamples_.store(0, std::memory_order_release);
    rxModemFrameSamples_.store(0, std::memory_order_release);
    if (rade != nullptr)
    {
        rade_close(rade);
    }

    rade_speech_enc_close(speechEnc_); // accepts nullptr
    speechEnc_ = nullptr;
    rade_speech_dec_close(speechDec_);
    speechDec_ = nullptr;
    radeTxStep_ = nullptr;
    mistuneState_.store(0, std::memory_order_release);
}

int FreeDVInterface::getTotalBits()
{
    // Special case for RADE.
    return 1;
}

int FreeDVInterface::getTotalBitErrors()
{
    // Special case for RADE.
    return 0;
}

float FreeDVInterface::getVariance() const
{
    // Special case for RADE.
    return 0.0;
}

const char* FreeDVInterface::getCurrentModeStr() const
{
    return RadeModes::ProtocolName(activeMode_.load(std::memory_order_acquire));
}

const char* FreeDVInterface::getCurrentTxModeStr() const
{
    return RadeModes::ProtocolName(activeMode_.load(std::memory_order_acquire));
}

int FreeDVInterface::getSync() const
{
    return sync_.load(std::memory_order_acquire);
}

MistuneState FreeDVInterface::getMistuneState() const
{
    switch (mistuneState_.load(std::memory_order_acquire))
    {
        case -1: return MistuneState::TOO_LOW;
        case 1: return MistuneState::TOO_HIGH;
        default: return MistuneState::UNKNOWN;
    }
}

int FreeDVInterface::getTxModemSampleRate() const FREEDV_NONBLOCKING
{
    return RADE_MODEM_SAMPLE_RATE;
}

int FreeDVInterface::getTxSpeechSampleRate() const
{
    return RADE_SPEECH_SAMPLE_RATE;
}

int FreeDVInterface::getTxNumSpeechSamples() const
{
    return isRunning() ? txSpeechSamples_.load(std::memory_order_acquire) : 0;
}

int FreeDVInterface::getTxNNomModemSamples() const FREEDV_NONBLOCKING
{
    // Computed once from the modem plus its EOO tail before publication;
    // neither a pipeline-owned step nor a closing modem is accessed here.
    return isRunning() ? txModemFrameSamples_.load(std::memory_order_acquire) : 0;
}

int FreeDVInterface::getRxModemSampleRate() const
{
    return RADE_MODEM_SAMPLE_RATE;
}

int FreeDVInterface::getRxNumModemSamples() const
{
    return isRunning() ? rxModemFrameSamples_.load(std::memory_order_acquire) : 0;
}

int FreeDVInterface::getRxNumSpeechSamples() const FREEDV_NONBLOCKING
{
    return isRunning() ? txSpeechSamples_.load(std::memory_order_acquire) : 0;
}

int FreeDVInterface::getRxSpeechSampleRate() const FREEDV_NONBLOCKING
{
    return RADE_SPEECH_SAMPLE_RATE;
}

void FreeDVInterface::setReliableText(const char* callsign)
{
    std::lock_guard<std::mutex> lock(modemLifetimeMutex_);
    auto rade = rade_.load();
    if (callsign == nullptr) return;
    if (rade != nullptr && radeTextPtr_ != nullptr)
    {
        rade_text_generate_tx_string(radeTextPtr_, callsign, strlen(callsign));
        return;
    }
    if (rade != nullptr && radeV1TextPtr_ != nullptr)
    {
        log_info("generating RADE text string");
        const int nsyms = static_cast<int>(v1EncodeBuffer_.size());
        rade_v1_text_generate_tx_string(radeV1TextPtr_, callsign,
            static_cast<int>(strlen(callsign)), v1EncodeBuffer_.data(), nsyms);
        preparedV1Eoo_.publish(v1EncodeBuffer_.data());
    }
}

float FreeDVInterface::getSNREstimate()
{
    return (getSync() ? radeSnr_.load(std::memory_order_acquire) : 0);
}

float FreeDVInterface::getCurrentRxModemOffset()
{
    // Read from the GUI thread, so use the copy the RX thread publishes
    // rather than reading the modem state it's updating.
    return rxFreqOffset_.load(std::memory_order_acquire);
}

IPipelineStep* FreeDVInterface::createTransmitPipeline(
    int inputSampleRate, 
    int outputSampleRate) 
{
    // Special handling for RADE. Note that ParallelStep is not being used
    // as it has known issues with Bluetooth and macOS (but only with RADE;
    // analog and legacy modes appear to function properly).
    auto pipeline = new AudioPipeline(inputSampleRate, outputSampleRate);
    radeTxStep_ = new RADETransmitStep(rade_.load(), speechEnc_, radeTextPtr_);
    radeTxStep_->setNarrowbandInput(inputSampleRate <= 8000);
    pipeline->appendPipelineStep(radeTxStep_);
    return pipeline;
}

IPipelineStep* FreeDVInterface::createReceivePipeline(
    int inputSampleRate, int outputSampleRate,
    realtime_fp<std::atomic<int>*()> const& getRxStateFn,
    realtime_fp<float()> const& getFreqOffsetFn,
    realtime_fp<float*()> const& getSigPwrAvgFn)
{
    std::shared_ptr<ReceivePipelineState> state = std::make_shared<ReceivePipelineState>();
    assert(state != nullptr);

    state->getRxStateFn = getRxStateFn;
    state->getFreqOffsetFn = getFreqOffsetFn;
    state->getSigPwrAvgFn = getSigPwrAvgFn;
   
    auto rxStep = new RADEReceiveStep(rade_.load(), speechDec_, radeTextPtr_,
        +[](RADEReceiveStep* step) FREEDV_NONBLOCKING {
            auto* iface = static_cast<FreeDVInterface*>(step->getStateObj());
            const int sync = step->getSync();
            (*step->getRxStateFn()()).store(sync, std::memory_order_release);
            iface->publishRxState_(sync, step->getSnr());
        }, getFreqOffsetFn, radeV1TextPtr_ ? &FreeDVInterface::OnV1Eoo_ : nullptr, this);
    rxStep->setStateObj(this);
    rxStep->setRxStateFn(getRxStateFn);

    auto pipeline = new AudioPipeline(inputSampleRate, outputSampleRate);
    pipeline->appendPipelineStep(rxStep);
     
    auto bwExpandStep = new BandwidthExpandStep();
    auto bwExpandBypass = new AudioPipeline(bwExpandStep->getInputSampleRate(), bwExpandStep->getOutputSampleRate());
        
    auto eitherOrBwExpandStep = new EitherOrStep(
        +[]() FREEDV_NONBLOCKING { return g_bwExpandEnabled.load(std::memory_order_acquire); },
        bwExpandStep,
        bwExpandBypass
    );
    pipeline->appendPipelineStep(eitherOrBwExpandStep);

    return pipeline;
}

void FreeDVInterface::restartTxVocoder() FREEDV_NONBLOCKING
{
    // Only the TX worker accesses its live pipeline here. Stop joins it
    // before the interface releases any modem, text or speech handles.
    if (radeTxStep_ != nullptr)
    {
        if (radeV1TextPtr_ != nullptr)
        {
            if (const float* eoo = preparedV1Eoo_.consume())
            {
                FREEDV_BEGIN_VERIFIED_SAFE
                rade_tx_set_eoo_bits(rade_.load(), const_cast<float*>(eoo));
                FREEDV_END_VERIFIED_SAFE
            }
        }
        radeTxStep_->restartVocoder();
    }
}

void FreeDVInterface::publishRxState_(int sync, int snr) FREEDV_NONBLOCKING
{
    sync_.store(sync, std::memory_order_release);
    radeSnr_.store(snr, std::memory_order_release);
    // rade_freq_offset() dispatches to a simple getter for either mode.
    FREEDV_BEGIN_VERIFIED_SAFE
    auto rade = rade_.load();
    rxFreqOffset_.store(rade_freq_offset(rade), std::memory_order_release);
    // The pinned public RADE API provides this getter; V1 retains its tuning path.
    mistuneState_.store(activeMode_.load(std::memory_order_acquire) == RadeMode::RADEV2
        ? rade_mistune(rade) : 0, std::memory_order_release);
    FREEDV_END_VERIFIED_SAFE
}
