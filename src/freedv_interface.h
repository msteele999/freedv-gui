//==========================================================================
// Name:            freedv_interface.h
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

#ifndef FREEDV_INTERFACE_H
#define FREEDV_INTERFACE_H

#include <pthread.h>

#include <deque>
#include <algorithm>
#include <thread>
#include <mutex>
#include <condition_variable>
#include <chrono>
#include <queue>
#include <future>
#include <atomic>

#include "mistune_state.h"

#include "pipeline/modem_stats.h"

// RADE required include files
#include "rade_api.h"
#include "rade_speech.h"
#include "pipeline/rade_text.h"

#include "util/IRealtimeHelper.h"
#include "freedv_sanitizers.h"
#include "util/realtime_fp.h"
#include "util/GenericFIFO.h"
#include "config/RadeMode.h"
#include "pipeline/radev1/rade_v1_text.h"
#include "pipeline/radev1/PreparedEoo.h"

class IPipelineStep;
class RADETransmitStep;
class RADEReceiveStep;

class FreeDVInterface
{
public:
    FreeDVInterface();
    virtual ~FreeDVInterface();
    
    // False means invalid mode, already running, or codec initialization failed.
    // No mode fallback is performed. Call only with the processing threads stopped.
    bool start(int fifoSizeMs, bool usingReliableText, bool verbose = false,
               RadeMode mode = RadeMode::RADEV1);
    void stop();
    bool isRunning() const { return rade_.load() != nullptr; }
    
    const char* getCurrentModeStr() const;
    const char* getCurrentTxModeStr() const;
    
    int getTotalBits();
    int getTotalBitErrors();
    
    float getVariance() const;
    
    int getErrorPattern(short** outputPattern);
    
    int getSync() const;
    MistuneState getMistuneState() const;

    void setSync(int val) FREEDV_NONBLOCKING;
    
    void setTextCallbackFn(void (*rxFunc)(void *, char), char (*txFunc)(void *));
    
    int getTxModemSampleRate() const FREEDV_NONBLOCKING;
    int getTxSpeechSampleRate() const;
    int getTxNumSpeechSamples() const;
    int getTxNNomModemSamples() const FREEDV_NONBLOCKING;
    
    int getRxModemSampleRate() const;
    int getRxNumModemSamples() const;
    int getRxNumSpeechSamples() const FREEDV_NONBLOCKING;
    int getRxSpeechSampleRate() const FREEDV_NONBLOCKING;
    
    void setCarrierAmplitude(int c, float amp);

    float getCurrentRxModemOffset();
    
    struct MODEM_STATS* getCurrentRxModemStats() { return &modemStatsList_[0]; }
    
    void resetReliableText();
    const char* getReliableText();
    void setReliableText(const char* callsign);
    
    IPipelineStep* createTransmitPipeline(
        int inputSampleRate, 
        int outputSampleRate); 
    IPipelineStep* createReceivePipeline(
        int inputSampleRate, int outputSampleRate,
        realtime_fp<std::atomic<int>*()> const& getRxStateFn,
        realtime_fp<float()> const& getFreqOffsetFn,
        realtime_fp<float*()> const& getSigPwrAvgFn
    );

    void restartTxVocoder() FREEDV_NONBLOCKING;
 
    float getSNREstimate();
    
private:
    struct ReceivePipelineState
    {
        realtime_fp<std::atomic<int>*()> getRxStateFn;
        realtime_fp<float()> getFreqOffsetFn;
        realtime_fp<float*()> getSigPwrAvgFn;
    };

    static void OnRadeTextRx_(rade_text_t rt, const char* txt_ptr, int length, void* state);
    
    static void OnRadeV1TextRx_(rade_v1_text_t, const char*, int, void*);
    static void OnV1Eoo_(void*, const float*, int) FREEDV_NONBLOCKING;

    static float GetMinimumSNR_(int mode);
    
    void (*textRxFunc_)(void *, char);
    
    struct MODEM_STATS* modemStatsList_;
    
    std::string receivedReliableText_;
    std::mutex reliableTextMutex_;

    // Serializes handle creation, cleanup and callsign handoff. Processing
    // threads must be joined before stop(); real-time size queries use only
    // cached atomic values and never dereference a potentially closing handle.
    std::mutex modemLifetimeMutex_;
    void stopLocked_(); // caller already owns modemLifetimeMutex_
    std::atomic<int> txSpeechSamples_{0};
    std::atomic<int> txModemFrameSamples_{0};
    std::atomic<int> rxModemFrameSamples_{0};
  
    // Atomic because isRunning() is read from the UI (e.g. the reporter
    // dialog's queued actions) while start()/stop() run on the
    // Start/Stop worker threads.
    std::atomic<struct rade*> rade_;
    rade_speech_dec* speechDec_;
    rade_speech_enc* speechEnc_;
    RADETransmitStep *radeTxStep_;
    std::atomic<RadeMode> activeMode_;
    std::atomic<int> sync_;
    std::atomic<int> mistuneState_;
    std::atomic<int> radeSnr_;
    std::atomic<float> rxFreqOffset_; // published by the RX thread for the GUI
    rade_text_t radeTextPtr_;
    rade_v1_text_t radeV1TextPtr_;
    w2mws::radev1::PreparedEoo preparedV1Eoo_;
    std::vector<float> v1EncodeBuffer_;
    
    static constexpr int RELIABLE_TEXT_FIFO_SIZE = 64;
    GenericFIFO<char> reliableTextFifo_;

    void publishRxState_(int sync, int snr) FREEDV_NONBLOCKING;
};

#endif // FREEDV_INTERFACE_H
