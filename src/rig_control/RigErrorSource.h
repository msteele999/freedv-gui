#ifndef RIG_ERROR_SOURCE_H
#define RIG_ERROR_SOURCE_H

#include <memory>
#include "IRigController.h"

// Call when processing a queued error, not when enqueueing it. A weak owner
// distinguishes an expired session even if its address is reused. Do not test
// isConnected(): a current controller must also report startup/open failures.
inline bool IsCurrentRigErrorSource(const std::weak_ptr<IRigController>& source,
                                    const std::shared_ptr<IRigController>& active)
{
    auto origin = source.lock();
    return origin && active && origin.get() == active.get() &&
        !origin.owner_before(active) && !active.owner_before(origin);
}

#endif // RIG_ERROR_SOURCE_H
