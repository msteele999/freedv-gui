#include "ConfigTestCommon.h"
#include <wx/init.h>
#include "freedv_release_notes.h"
#include "../../gui/dialogs/ReleaseNotesState.h"
#include "../FreeDVConfiguration.h"

namespace {
class MemoryConfig : public wxFileConfig
{
public:
    explicit MemoryConfig(wxInputStream& input) : wxFileConfig(input) {}
    bool fail = false;
    int flushes = 0;
    wxString persisted;
    bool Flush(bool = false) override
    {
        ++flushes;
        if (fail) return false;
        wxStringOutputStream output(&persisted);
        return Save(output);
    }
};
bool embeddedNotesNeedNoExternalFiles()
{
    const auto& resource = FREEDV_RELEASE_NOTES[0];
    const std::string content(reinterpret_cast<const char*>(resource.data), resource.size);
    const std::string title = "# What's New in FreeDV W2MWS." + std::to_string(FREEDV_W2MWS_RELEASE_NUMBER) + "\n";
    return content.compare(0, title.size(), title) == 0 &&
        content.find("One Client. Both RADE Modes.") != std::string::npos &&
        content.find("Back up your existing configuration") != std::string::npos;
}
bool startupPolicy()
{
    return ReleaseNotes::ShouldShow(26, 0, true, true) &&
        !ReleaseNotes::ShouldShow(26, 26, true, true) &&
        ReleaseNotes::ShouldShow(27, 26, true, true) &&
        !ReleaseNotes::ShouldShow(26, 0, false, true) &&
        !ReleaseNotes::ShouldShow(26, 0, true, false) &&
        !ReleaseNotes::ShouldShow(26, 27, true, true);
}
bool acknowledgementSurvivesRestartAndSameCounterRebuild()
{
    wxStringInputStream input("");
    MemoryConfig config(input);
    if (!ReleaseNotes::Acknowledge(config, 0, 26) || config.flushes != 1) return false;
    auto restarted = makeConfig(config.persisted);
    const long acknowledged = restarted->ReadLong("/Application/LastAcknowledgedRelease", 0);
    return acknowledged == 26 && !ReleaseNotes::ShouldShow(26, acknowledged, true, true) &&
        ReleaseNotes::ShouldShow(27, acknowledged, true, true);
}
bool failureDoesNotAcknowledgeAndManualDoesNotReset()
{
    wxStringInputStream input("");
    MemoryConfig config(input);
    config.fail = true;
    if (ReleaseNotes::Acknowledge(config, 0, 26) ||
        config.ReadLong("/Application/LastAcknowledgedRelease", -1) != 0) return false;
    config.fail = false;
    if (!ReleaseNotes::Acknowledge(config, 27, 26)) return false;
    return config.ReadLong("/Application/LastAcknowledgedRelease", 0) == 27;
}
bool ordinaryConfigurationRoundTripPreservesAcknowledgment()
{
    auto config = makeConfig("[Application]\nLastAcknowledgedRelease=26\n[Reporting/CSV]\nLogFilePath=/nonexistent/freedv.csv\n");
    FreeDVConfiguration state;
    state.load(config.get());
    if (state.lastAcknowledgedRelease.get() != 26) return false;
    state.save(config.get());
    auto next = reload(*config);
    FreeDVConfiguration restored;
    restored.load(next.get());
    return restored.lastAcknowledgedRelease.get() == 26;
}
}
int main()
{
    wxInitializer initializer;
    if (!initializer.IsOk()) return 1;
    executeTestCase("embeddedNotesNeedNoExternalFiles", embeddedNotesNeedNoExternalFiles);
    executeTestCase("startupPolicy", startupPolicy);
    executeTestCase("acknowledgementSurvivesRestartAndSameCounterRebuild", acknowledgementSurvivesRestartAndSameCounterRebuild);
    executeTestCase("failureDoesNotAcknowledgeAndManualDoesNotReset", failureDoesNotAcknowledgeAndManualDoesNotReset);
    executeTestCase("ordinaryConfigurationRoundTripPreservesAcknowledgment", ordinaryConfigurationRoundTripPreservesAcknowledgment);
    return testResult();
}
