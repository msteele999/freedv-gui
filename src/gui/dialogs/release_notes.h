#ifndef FREEDV_RELEASE_NOTES_DIALOG_H
#define FREEDV_RELEASE_NOTES_DIALOG_H

#include <wx/dialog.h>
#include <functional>

// Native read-only Markdown text: no renderer, network or external document.
class ReleaseNotesDialog : public wxDialog
{
public:
    ReleaseNotesDialog(wxWindow* parent, const std::function<bool()>& acknowledge);
};
#endif
