#include <cstring>
#include <atomic>
#include <cmath>
#include <limits>
#include <thread>
#include "fixtures/radev1/TextGolden.h"
#include <string>
#include <vector>

#include "pipeline/rade_text.h"
#include "../../test/UnitTestCommon.h"

namespace
{
struct Receiver
{
    rade_text_t text = rade_text_create();
    std::string received;
    int callbacks = 0;

    Receiver()
    {
        rade_text_enable_stats_output(text, false);
        rade_text_set_rx_callback(text, [](rade_text_t, const char* value, int size, void* state) {
            auto& receiver = *static_cast<Receiver*>(state);
            receiver.received.assign(value, size);
            ++receiver.callbacks;
        }, this);
    }

    ~Receiver() { rade_text_destroy(text); }
};

bool streamingCompoundCallsignAndIndependentReceivers()
{
    auto tx = rade_text_create();
    const char* callsign = "VE3/KG6AOV/MM";
    rade_text_enable_stats_output(tx, false);
    rade_text_generate_tx_string(tx, callsign, std::strlen(callsign));
    Receiver first;
    Receiver second;
    // Enough symbols for repeated two-block cycles, starting at different
    // offsets. The decoder must own its state independently for each receiver.
    for (int index = 0; index < 1600; ++index)
    {
        const float symbol = rade_text_tx_next_symbol(tx);
        rade_text_rx_symbol(first.text, symbol);
        if (index >= 73) rade_text_rx_symbol(second.text, symbol);
    }
    bool result = first.callbacks > 0 && second.callbacks > 0 &&
        first.received == callsign && second.received == callsign;
    rade_text_rx_reset(second.text);
    second.received.clear();
    second.callbacks = 0;
    for (int index = 0; index < 1600; ++index)
        rade_text_rx_symbol(second.text, rade_text_tx_next_symbol(tx));
    result &= second.callbacks > 0 && second.received == callsign;
    rade_text_destroy(tx);
    return result;
}

bool incompleteStreamDoesNotPublishCallsign()
{
    auto tx = rade_text_create();
    rade_text_generate_tx_string(tx, "K6AQ", 4);
    Receiver receiver;
    for (int index = 0; index < 50; ++index)
        rade_text_rx_symbol(receiver.text, rade_text_tx_next_symbol(tx));
    rade_text_rx_reset(receiver.text);
    const bool result = receiver.callbacks == 0;
    rade_text_destroy(tx);
    return result;
}
bool frozenV2WireCompatibility()
{
    for (const auto& vector : golden::v2)
    {
        auto tx = rade_text_create();
        rade_text_enable_stats_output(tx, false);
        rade_text_generate_tx_string(tx, vector.text, static_cast<int>(std::strlen(vector.text)));
        bool result = true;
        for (int i = 0; i < vector.count * 2; ++i)
            result &= rade_text_tx_next_symbol(tx) == vector.symbols[i % vector.count];
        rade_text_destroy(tx);
        if (!result) return false;
        Receiver rx;
        for (int i = 0; i < 2400; ++i)
            rade_text_rx_symbol(rx.text, vector.symbols[i % vector.count]);
        if (!rx.callbacks || rx.received != vector.text) return false;
    }
    return true;
}

bool slipsSyncResetAndChangedCallsignRecover()
{
    const auto& vector = golden::v2[1];
    for (int slip : {-2, -1, 1, 2})
    {
        Receiver rx;
        for (int i = 0; i < 4000; ++i)
        {
            if (i == 501 && slip < 0) i -= slip;
            if (i == 501 && slip > 0)
                for (int j = 0; j < slip; ++j)
                    rade_text_rx_symbol(rx.text, vector.symbols[i % vector.count]);
            rade_text_rx_symbol(rx.text, vector.symbols[i % vector.count]);
        }
        if (!rx.callbacks || rx.received != vector.text) return false;
        rade_text_rx_reset(rx.text);
        rx.callbacks = 0;
        rx.received.clear();
        rade_text_rx_symbol(rx.text, std::numeric_limits<float>::quiet_NaN());
        rade_text_rx_symbol(rx.text, std::numeric_limits<float>::infinity());
        if (rx.callbacks) return false;
        rade_text_rx_reset(rx.text); // Session/gap reset must remove malformed partial state.
        const auto& changed = golden::v2[0];
        for (int i = 0; i < 2400; ++i)
            rade_text_rx_symbol(rx.text, changed.symbols[i % changed.count]);
        if (!rx.callbacks || rx.received != changed.text) return false;
    }
    return true;
}

bool changedCallsignWithoutSyncLoss()
{
    Receiver rx;
    const auto& old = golden::v2[1];
    for (int i = 0; i < 2400; ++i)
        rade_text_rx_symbol(rx.text, old.symbols[i % old.count]);
    if (!rx.callbacks || rx.received != old.text) return false;
    // No reset: combining and reassembly must age out the previous message.
    const auto& changed = golden::v2[0];
    for (int i = 0; i < 4000; ++i)
        rade_text_rx_symbol(rx.text, changed.symbols[i % changed.count]);
    return rx.received == changed.text;
}

bool concurrentCallsignPublicationRemainsUsable()
{
    auto tx = rade_text_create();
    rade_text_enable_stats_output(tx, false);
    std::atomic<bool> done{false};
    std::thread writer([&] {
        for (int i = 0; i < 200; ++i)
        {
            const auto& vector = golden::v2[i % 2];
            rade_text_generate_tx_string(tx, vector.text, static_cast<int>(std::strlen(vector.text)));
        }
        done.store(true, std::memory_order_release);
    });
    bool valid = true;
    while (!done.load(std::memory_order_acquire))
    {
        const float symbol = rade_text_tx_next_symbol(tx);
        valid &= symbol == 1.0f || symbol == -1.0f;
    }
    writer.join();
    Receiver rx;
    for (int i = 0; i < 2400; ++i)
        rade_text_rx_symbol(rx.text, rade_text_tx_next_symbol(tx));
    rade_text_destroy(tx);
    return valid && rx.callbacks && rx.received == golden::v2[1].text;
}

}

int main()
{
    executeTestCase("streamingCompoundCallsignAndIndependentReceivers", streamingCompoundCallsignAndIndependentReceivers);
    executeTestCase("incompleteStreamDoesNotPublishCallsign", incompleteStreamDoesNotPublishCallsign);
    executeTestCase("frozenV2WireCompatibility", frozenV2WireCompatibility);
    executeTestCase("slipsSyncResetAndChangedCallsignRecover", slipsSyncResetAndChangedCallsignRecover);
    executeTestCase("changedCallsignWithoutSyncLoss", changedCallsignWithoutSyncLoss);
    executeTestCase("concurrentCallsignPublicationRemainsUsable", concurrentCallsignPublicationRemainsUsable);
    return testResult();
}
