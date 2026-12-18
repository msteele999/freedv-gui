#ifndef FREEDV_APPLICATION_TITLE_H
#define FREEDV_APPLICATION_TITLE_H

#include <wx/string.h>
#include "git_version.h"

// Use the same generated W2MWS version as About, logging and reporting.
inline wxString GetFreeDVApplicationTitle()
{
    return wxT("FreeDV ") + wxString::FromUTF8(GetFreeDVVersion().c_str());
}

#endif // FREEDV_APPLICATION_TITLE_H
