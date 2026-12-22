// W2MWS V1 EOO handoff. One producer (under modemLifetimeMutex_), one TX reader.
#ifndef W2MWS_PREPARED_EOO_H
#define W2MWS_PREPARED_EOO_H

#include <array>
#include <atomic>
#include <cstring>
#include <vector>
#include "freedv_sanitizers.h"

namespace w2mws::radev1
{
class PreparedEoo
{
public:
    // Only while workers are stopped. All allocation stays on the startup path.
    void configure(int count)
    {
        count_ = count;
        for (auto& buffer : buffers_) buffer.assign(count, 0.0f);
        reader_ = 0;
        writer_ = 1;
        middle_.store(2, std::memory_order_relaxed);
    }

    void publish(const float* samples)
    {
        std::memcpy(buffers_[writer_].data(), samples, count_ * sizeof(float));
        writer_ = middle_.exchange(writer_ | dirty, std::memory_order_acq_rel) & indexMask;
    }

    // Returned storage remains owned by the reader until its next consume().
    // Intermediate publications may coalesce; the latest complete value wins.
    const float* consume() FREEDV_NONBLOCKING
    {
        if (!(middle_.load(std::memory_order_acquire) & dirty)) return nullptr;
        reader_ = middle_.exchange(reader_, std::memory_order_acq_rel) & indexMask;
        return buffers_[reader_].data();
    }

private:
    static_assert(std::atomic<unsigned>::is_always_lock_free);
    static constexpr unsigned dirty = 4;
    static constexpr unsigned indexMask = 3;
    std::array<std::vector<float>, 3> buffers_;
    std::atomic<unsigned> middle_{2};
    unsigned reader_ = 0;
    unsigned writer_ = 1;
    int count_ = 0;
};
}
#endif // W2MWS_PREPARED_EOO_H
