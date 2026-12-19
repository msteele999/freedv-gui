#include "release_notes.h"
#include "../../main.h"
#include "../../defines.h"
#include "../theme/FreeDVTheme.h"
#include "freedv_release_notes.h"
#include <wx/button.h>
#include <wx/sizer.h>
#include <wx/textctrl.h>
#include <wx/msgdlg.h>
#include <wx/settings.h>

ReleaseNotesDialog::ReleaseNotesDialog(wxWindow* parent, const std::function<bool()>& acknowledge)
    : wxDialog(parent, wxID_ANY, wxString::Format(_("What's New in FreeDV W2MWS.%ld"),
                   static_cast<long>(FREEDV_W2MWS_RELEASE_NUMBER)), wxDefaultPosition, wxDefaultSize,
               wxDEFAULT_DIALOG_STYLE | wxRESIZE_BORDER)
{
    WXWIDGETS_SET_LAYOUT_DIRECTION;
    SetName("releaseNotes");
    const auto& resource = FREEDV_RELEASE_NOTES[0];
    auto* text = new wxTextCtrl(this, wxID_ANY,
        wxString::FromUTF8(reinterpret_cast<const char*>(resource.data), resource.size),
        wxDefaultPosition, wxDefaultSize, wxTE_MULTILINE | wxTE_READONLY);
    text->SetName("releaseNotes.content");
    text->SetFont(FreeDVTheme::GetFont(FreeDVTheme::TypographyRole::Body));
    auto* ok = new wxButton(this, wxID_OK, _("OK"));
    ok->SetName("releaseNotes.ok");
    ok->SetDefault();
    auto* layout = new wxBoxSizer(wxVERTICAL);
    layout->Add(text, 1, static_cast<int>(wxEXPAND) | static_cast<int>(wxALL), 12);
    layout->Add(ok, 0, static_cast<int>(wxALIGN_RIGHT) | static_cast<int>(wxALL), 12);
    SetSizer(layout);
    // Convert logical dialog units on all supported wxWidgets versions.
    SetMinSize(ConvertDialogToPixels(wxSize(240, 170)));
    SetSize(ConvertDialogToPixels(wxSize(360, 260)));
    CentreOnParent();
    auto applyTheme = [this, text, ok]() {
        const auto palette = FreeDVTheme::GetAppearancePalette(
            static_cast<FreeDVTheme::AppearanceMode>(wxGetApp().appConfiguration.appearanceMode.get()));
        SetBackgroundColour(palette.windowBackground);
        SetForegroundColour(palette.primaryText);
        text->SetBackgroundColour(palette.panelSurface);
        text->SetForegroundColour(palette.primaryText);
        ok->SetBackgroundColour(palette.panelSurface);
        ok->SetForegroundColour(palette.primaryText);
        Refresh();
    };
    applyTheme();
    Bind(wxEVT_SYS_COLOUR_CHANGED, [applyTheme](wxSysColourChangedEvent& event) {
        applyTheme();
        event.Skip();
    });
    Bind(wxEVT_BUTTON, [this, acknowledge](wxCommandEvent&) {
        if (acknowledge()) EndModal(wxID_OK);
        else wxMessageBox(_("Could not save the release acknowledgment. Please retry. "
                            "Closing this window will leave the release unacknowledged."),
                          _("Release Notes"), wxOK | wxICON_ERROR, this);
    }, wxID_OK);
    // X/Escape must not follow wxDialog's default OK-as-cancel behavior.
    SetEscapeId(wxID_CANCEL);
    Bind(wxEVT_CLOSE_WINDOW, [this](wxCloseEvent&) { EndModal(wxID_CANCEL); });
    Bind(wxEVT_CHAR_HOOK, [this](wxKeyEvent& event) {
        if (event.GetKeyCode() == WXK_ESCAPE) EndModal(wxID_CANCEL);
        else event.Skip();
    });
    text->SetInsertionPoint(0);
    text->SetFocus();
}
