#include <algorithm>
#include <array>
#include <atomic>
#include <cstring>
#include <limits>
#include <thread>
#include "pipeline/radev1/rade_v1_text.h"
#include "pipeline/radev1/PreparedEoo.h"
#include "fixtures/radev1/TextGolden.h"
#include "../../test/UnitTestCommon.h"

namespace
{
struct Text
{
    rade_v1_text_t handle = rade_v1_text_create();
    std::array<char, 9> received{};
    int callbacks = 0;
    Text()
    {
        rade_v1_text_enable_stats_output(handle, false);
        rade_v1_text_set_rx_callback(handle, [](rade_v1_text_t, const char* s, int n, void* state) {
            auto& self = *static_cast<Text*>(state);
            self.received.fill(0);
            std::memcpy(self.received.data(), s, std::min(n, 8));
            ++self.callbacks;
        }, this);
    }
    ~Text() { rade_v1_text_destroy(handle); }
};

bool frozenLegacyEncodingAndDecoding()
{
    for (const auto& vector : golden::v1)
    {
        Text tx;
        Text rx;
        std::array<float, 128> encoded{};
        rade_v1_text_generate_tx_string(tx.handle, vector.input,
            static_cast<int>(std::strlen(vector.input)), encoded.data(), static_cast<int>(encoded.size()));
        if (!std::equal(vector.symbols.begin(), vector.symbols.end(), encoded.begin())) return false;
        for (int i = 112; i < 128; ++i)
            if (encoded[i] != (i % 2 ? 0.0f : 1.0f)) return false;
        // RX gets the frozen OLD symbols, not this implementation's encoder output.
        std::copy(vector.symbols.begin(), vector.symbols.end(), encoded.begin());
        rade_v1_text_rx(rx.handle, encoded.data(), static_cast<int>(encoded.size()) / 2);
        if (rx.callbacks != 1 || std::strcmp(rx.received.data(), vector.decoded)) return false;
    }
    return true;
}

bool malformedInputsDoNotPublish()
{
    Text rx;
    std::array<float, 128> data{};
    rade_v1_text_rx(rx.handle, nullptr, 64);
    rade_v1_text_rx(rx.handle, data.data(), -1);
    rade_v1_text_rx(rx.handle, data.data(), 55);
    rade_v1_text_rx(rx.handle, data.data(), 64);
    data.fill(1);
    data[0] = std::numeric_limits<float>::quiet_NaN();
    rade_v1_text_rx(rx.handle, data.data(), 64);
    data[0] = std::numeric_limits<float>::infinity();
    rade_v1_text_rx(rx.handle, data.data(), 64);
    rade_v1_text_generate_tx_string(rx.handle, "K6AQ", -1, data.data(), 128);
    if (!std::equal(golden::v1[0].symbols.begin(), golden::v1[0].symbols.end(), data.begin())) return false;
    data.fill(42);
    rade_v1_text_generate_tx_string(rx.handle, nullptr, 1, data.data(), 128);
    if (data[0] != 42) return false;
    rade_v1_text_generate_tx_string(rx.handle, "K6AQ", 4, data.data(), 111);
    if (data[0] != 42 || rx.callbacks) return false;
    // A malformed packet must not poison the next independent EOO.
    std::copy(std::begin(golden::bad_crc), std::end(golden::bad_crc), data.begin());
    for (int i = 112; i < 128; ++i) data[i] = i % 2 ? 0.0f : 1.0f;
    rade_v1_text_rx(rx.handle, data.data(), 64);
    if (rx.callbacks) return false;
    std::copy(golden::v1[1].symbols.begin(), golden::v1[1].symbols.end(), data.begin());
    for (int i = 112; i < 128; ++i) data[i] = i % 2 ? 0.0f : 1.0f;
    rade_v1_text_rx(rx.handle, data.data(), 64);
    return rx.callbacks == 1 && std::strcmp(rx.received.data(), "K6AQ") == 0;
}

bool preparedEooNeverTearsAndRetainsLatest()
{
    w2mws::radev1::PreparedEoo handoff;
    handoff.configure(128);
    if (handoff.consume()) return false;
    std::atomic<bool> finished{false};
    std::thread producer([&] {
        std::array<float, 128> value;
        for (int i = 1; i <= 5000; ++i)
        {
            value.fill(static_cast<float>(i));
            handoff.publish(value.data());
        }
        finished.store(true, std::memory_order_release);
    });
    bool result = true;
    float latest = 0;
    auto consume = [&] {
        if (const float* value = handoff.consume())
        {
            latest = value[0];
            for (int i = 0; i < 128; ++i) result &= value[i] == latest;
        }
    };
    while (!finished.load(std::memory_order_acquire)) consume();
    producer.join();
    consume();
    result &= latest == 5000 && handoff.consume() == nullptr;
    handoff.configure(128); // A new stopped session must not inherit publication state.
    return result && handoff.consume() == nullptr;
}
}

int main()
{
    executeTestCase("frozenLegacyEncodingAndDecoding", frozenLegacyEncodingAndDecoding);
    executeTestCase("malformedInputsDoNotPublish", malformedInputsDoNotPublish);
    executeTestCase("preparedEooNeverTearsAndRetainsLatest", preparedEooNeverTearsAndRetainsLatest);
    return testResult();
}
