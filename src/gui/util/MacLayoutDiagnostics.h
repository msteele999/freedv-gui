#ifndef FREEDV_MAC_LAYOUT_DIAGNOSTICS_H
#define FREEDV_MAC_LAYOUT_DIAGNOSTICS_H

#ifdef __WXOSX__
#include <chrono>
#include <cstdio>
#include <wx/window.h>

// Diagnostic-only metadata shared with the tracked Cocoa window.mm patch.
// Keep the name prefix and 64-click limit identical in both places.
namespace MacLayoutDiagnostics
{
constexpr unsigned long ClickLimit = 64;

inline long long TimestampUs()
{
    return std::chrono::duration_cast<std::chrono::microseconds>(
        std::chrono::system_clock::now().time_since_epoch()).count();
}

inline wxString ControlName(unsigned long click)
{
    return wxString::Format("freedv.macLayout.control.%lu", click);
}

inline unsigned long ClickId(const wxWindow* control)
{
    wxString suffix;
    unsigned long click = ClickLimit + 1;
    if (control->GetName().StartsWith("freedv.macLayout.control.", &suffix))
        suffix.ToULong(&click);
    return click;
}

inline unsigned long BeginClick(wxWindow* control, bool independent)
{
    const unsigned long previous = ClickId(control);
    const unsigned long click = previous < ClickLimit + 1 ? previous + 1 : previous;
    control->SetName(ControlName(click));
    if (click <= ClickLimit)
        std::fprintf(stderr, "MAC_LAYOUT_DIAG ts_us=%lld click=%lu event=analog-begin independent=%d\n",
                     TimestampUs(), click, independent);
    else if (previous == ClickLimit)
        std::fprintf(stderr, "MAC_LAYOUT_DIAG ts_us=%lld click=%lu event=limit clicks=64 restart_to_resume=1\n",
                     TimestampUs(), click);
    return click;
}

inline void EndClick(unsigned long click, bool wasAnalog, bool analog,
                     const wxString& oldLabel, const wxString& newLabel)
{
    if (click <= ClickLimit)
        std::fprintf(stderr,
                     "MAC_LAYOUT_DIAG ts_us=%lld click=%lu event=analog-end state=%s->%s old_label=\"%s\" new_label=\"%s\"\n",
                     TimestampUs(), click, wasAnalog ? "analog" : "digital", analog ? "analog" : "digital",
                     oldLabel.utf8_str().data(), newLabel.utf8_str().data());
}

inline bool LogMinimum(unsigned long click)
{
    // Two idle calculations per click, including a separate startup bucket (0).
    // Idle time cannot consume the allowance for later button interactions.
    static unsigned long lastClick = ClickLimit + 1;
    static unsigned count = 0;
    if (click > ClickLimit)
        return false;
    if (lastClick != click)
    {
        lastClick = click;
        count = 0;
    }
    if (count >= 2)
        return false;
    ++count;
    return true;
}
}
#endif // __WXOSX__

#endif // FREEDV_MAC_LAYOUT_DIAGNOSTICS_H
