#ifndef FREEDV_RELEASE_NOTES_STATE_H
#define FREEDV_RELEASE_NOTES_STATE_H

#include <algorithm>
#include <wx/config.h>

namespace ReleaseNotes
{
inline bool ShouldShow(long current, long acknowledged, bool interactive, bool setupComplete)
{
    return interactive && setupComplete && current > 0 && acknowledged < current;
}

// Only explicit OK calls this. Failed persistence keeps the dialog open and
// restores the in-memory config value so a later save cannot acknowledge it.
inline bool Acknowledge(wxConfigBase& config, long previous, long current)
{
    const char* key = "/Application/LastAcknowledgedRelease";
    if (!config.Write(key, std::max(previous, current)) || !config.Flush())
    {
        config.Write(key, previous);
        return false;
    }
    return true;
}
}
#endif
