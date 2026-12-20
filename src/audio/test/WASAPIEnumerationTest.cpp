// Windows COM fakes: no endpoint, driver, server or physical audio hardware.
#include <wx/init.h>

#include "../WASAPIAudioEngine.h"
#include "../IAudioDevice.h"
#include "../../test/UnitTestCommon.h"
#include <audioclient.h>
#include <propsys.h>
#include <future>
#include <cstring>
#include <cstdio>
#include <io.h>
#include "logging/ulog.h"
#include "logging/ulog_async.h"

namespace {
// Extra-output callbacks are disabled in the pinned logger. Capture its real
// stderr sink and drain the async consumer before examining or restoring it.
class LogCapture
{
public:
    LogCapture() : file_(std::tmpfile())
    {
        ulog_async_flush();
        std::fflush(stderr);
        if (file_)
        {
            saved_ = _dup(_fileno(stderr));
            if (saved_ >= 0 && _dup2(_fileno(file_), _fileno(stderr)) != 0)
            {
                _close(saved_);
                saved_ = -1;
            }
        }
    }
    ~LogCapture()
    {
        restore_();
        if (file_) std::fclose(file_);
    }
    LogCapture(const LogCapture&) = delete;
    LogCapture& operator=(const LogCapture&) = delete;
    bool isValid() const { return saved_ >= 0; }
    bool read(std::string& text)
    {
        if (!restore_() || std::fseek(file_, 0, SEEK_SET) != 0) return false;
        char buffer[4096];
        size_t count = 0;
        while ((count = std::fread(buffer, 1, sizeof(buffer), file_)) != 0)
            text.append(buffer, count);
        return std::ferror(file_) == 0;
    }
private:
    bool restore_()
    {
        if (saved_ < 0) return false;
        ulog_async_flush();
        const bool flushed = std::fflush(stderr) == 0;
        if (_dup2(saved_, _fileno(stderr)) != 0) return false;
        _close(saved_);
        saved_ = -1;
        return flushed;
    }
    FILE* file_;
    int saved_ = -1;
};
template<class Interface> struct FakeCom : Interface
{
    ULONG references = 1;
    HRESULT STDMETHODCALLTYPE QueryInterface(REFIID, void** out) override
    { *out = static_cast<Interface*>(this); AddRef(); return S_OK; }
    ULONG STDMETHODCALLTYPE AddRef() override { return ++references; }
    ULONG STDMETHODCALLTYPE Release() override
    { const auto remaining = --references; if (!remaining) delete this; return remaining; }
    virtual ~FakeCom() = default;
};
template<class T> ComPtr<T> own(T* value)
{ ComPtr<T> result; result.Attach(value); return result; }
struct Properties : FakeCom<IPropertyStore>
{
    HRESULT STDMETHODCALLTYPE GetCount(DWORD*) override { return E_NOTIMPL; }
    HRESULT STDMETHODCALLTYPE GetAt(DWORD, PROPERTYKEY*) override { return E_NOTIMPL; }
    HRESULT STDMETHODCALLTYPE GetValue(REFPROPERTYKEY, PROPVARIANT* value) override
    {
        PropVariantClear(value);
        value->vt = VT_LPWSTR;
        const wchar_t name[] = L"Good";
        value->pwszVal = static_cast<LPWSTR>(CoTaskMemAlloc(sizeof(name)));
        if (!value->pwszVal) return E_OUTOFMEMORY;
        std::memcpy(value->pwszVal, name, sizeof(name));
        return S_OK;
    }
    HRESULT STDMETHODCALLTYPE SetValue(REFPROPERTYKEY, REFPROPVARIANT) override { return E_NOTIMPL; }
    HRESULT STDMETHODCALLTYPE Commit() override { return E_NOTIMPL; }
};
struct Client : FakeCom<IAudioClient3>
{
    bool failMix = false;
    HRESULT STDMETHODCALLTYPE Initialize(AUDCLNT_SHAREMODE, DWORD, REFERENCE_TIME, REFERENCE_TIME,
                                         const WAVEFORMATEX*, LPCGUID) override { return E_FAIL; }
    HRESULT STDMETHODCALLTYPE GetBufferSize(UINT32*) override { return E_NOTIMPL; }
    HRESULT STDMETHODCALLTYPE GetStreamLatency(REFERENCE_TIME*) override { return E_NOTIMPL; }
    HRESULT STDMETHODCALLTYPE GetCurrentPadding(UINT32*) override { return E_NOTIMPL; }
    HRESULT STDMETHODCALLTYPE IsFormatSupported(AUDCLNT_SHAREMODE, const WAVEFORMATEX*, WAVEFORMATEX**) override { return S_OK; }
    HRESULT STDMETHODCALLTYPE GetMixFormat(WAVEFORMATEX** result) override
    {
        if (failMix) return E_FAIL;
        auto* format = static_cast<WAVEFORMATEX*>(CoTaskMemAlloc(sizeof(WAVEFORMATEX)));
        if (!format) return E_OUTOFMEMORY;
        std::memset(format, 0, sizeof(*format));
        format->wFormatTag = WAVE_FORMAT_PCM; format->nChannels = 1;
        format->nSamplesPerSec = 48000; format->wBitsPerSample = 16;
        format->nBlockAlign = 2; format->nAvgBytesPerSec = 96000;
        *result = format; return S_OK;
    }
    HRESULT STDMETHODCALLTYPE GetDevicePeriod(REFERENCE_TIME*, REFERENCE_TIME*) override { return E_NOTIMPL; }
    HRESULT STDMETHODCALLTYPE Start() override { return E_NOTIMPL; }
    HRESULT STDMETHODCALLTYPE Stop() override { return S_OK; }
    HRESULT STDMETHODCALLTYPE Reset() override { return S_OK; }
    HRESULT STDMETHODCALLTYPE SetEventHandle(HANDLE) override { return E_NOTIMPL; }
    HRESULT STDMETHODCALLTYPE GetService(REFIID, void**) override { return E_NOTIMPL; }
    HRESULT STDMETHODCALLTYPE IsOffloadCapable(AUDIO_STREAM_CATEGORY, BOOL*) override { return E_NOTIMPL; }
    HRESULT STDMETHODCALLTYPE SetClientProperties(const AudioClientProperties*) override { return S_OK; }
    HRESULT STDMETHODCALLTYPE GetBufferSizeLimits(const WAVEFORMATEX*, BOOL, REFERENCE_TIME*, REFERENCE_TIME*) override { return E_NOTIMPL; }
    HRESULT STDMETHODCALLTYPE GetSharedModeEnginePeriod(const WAVEFORMATEX*, UINT32*, UINT32*, UINT32*, UINT32*) override { return E_NOTIMPL; }
    HRESULT STDMETHODCALLTYPE GetCurrentSharedModeEnginePeriod(WAVEFORMATEX**, UINT32*) override { return E_NOTIMPL; }
    HRESULT STDMETHODCALLTYPE InitializeSharedAudioStream(DWORD, UINT32, const WAVEFORMATEX*, LPCGUID) override { return E_NOTIMPL; }
};
struct Endpoint : FakeCom<IMMDevice>
{
    bool failProperties = false, failActivation = false, failMix = false;
    HRESULT STDMETHODCALLTYPE Activate(REFIID, DWORD, PROPVARIANT*, void** value) override
    {
        if (failActivation) return E_ACCESSDENIED;
        auto* client = new Client; client->failMix = failMix;
        *value = static_cast<IAudioClient3*>(client); return S_OK;
    }
    HRESULT STDMETHODCALLTYPE OpenPropertyStore(DWORD, IPropertyStore** value) override
    { if (failProperties) return E_FAIL; *value = new Properties; return S_OK; }
    HRESULT STDMETHODCALLTYPE GetId(LPWSTR*) override { return E_NOTIMPL; }
    HRESULT STDMETHODCALLTYPE GetState(DWORD* value) override { *value = DEVICE_STATE_ACTIVE; return S_OK; }
};
struct Collection : FakeCom<IMMDeviceCollection>
{
    bool failCount = false, failFirst = true;
    std::vector<ComPtr<IMMDevice>> devices;
    HRESULT STDMETHODCALLTYPE GetCount(UINT* count) override
    { if (failCount) return E_FAIL; *count = static_cast<UINT>(devices.size() + (failFirst ? 1 : 0)); return S_OK; }
    HRESULT STDMETHODCALLTYPE Item(UINT index, IMMDevice** value) override
    {
        // Normally the first entry fails, so discovery must continue.
        if (failFirst && index == 0) return E_FAIL;
        const auto offset = index - (failFirst ? 1U : 0U);
        if (offset >= devices.size()) return E_FAIL;
        *value = devices[offset].Get(); (*value)->AddRef(); return S_OK;
    }
};
}
struct WASAPIAudioEngineTestAccess
{
    static void collection(WASAPIAudioEngine& engine, ComPtr<IMMDeviceCollection> devices)
    {
        std::promise<void> done;
        auto ready = done.get_future();
        engine.enqueue_([&]() { engine.inputDeviceList_ = devices; done.set_value(); });
        ready.get();
    }
    static AudioDeviceSpecification specification(WASAPIAudioEngine& engine, ComPtr<IMMDevice> device, int index)
    {
        std::promise<AudioDeviceSpecification> done;
        auto ready = done.get_future();
        engine.enqueue_([&]() {
            done.set_value(engine.getDeviceSpecification_(device, IAudioEngine::AUDIO_ENGINE_IN, index, false));
        });
        return ready.get();
    }
};
namespace {
bool unrelatedFailuresDoNotPreventExplicitDeviceOrDisplayErrors()
{
    std::vector<std::string> errors;
    WASAPIAudioEngine engine;
    engine.setOnEngineError([&](IAudioEngine&, const std::string& error, void*) { errors.push_back(error); }, nullptr);
    auto collection = own<IMMDeviceCollection>(new Collection);
    auto* list = static_cast<Collection*>(collection.Get());
    auto bad = own<IMMDevice>(new Endpoint);
    static_cast<Endpoint*>(bad.Get())->failProperties = true;
    list->devices.push_back(bad);
    auto badActivation = own<IMMDevice>(new Endpoint);
    static_cast<Endpoint*>(badActivation.Get())->failActivation = true;
    list->devices.push_back(badActivation);
    auto badMix = own<IMMDevice>(new Endpoint);
    static_cast<Endpoint*>(badMix.Get())->failMix = true;
    list->devices.push_back(badMix);
    auto good = own<IMMDevice>(new Endpoint);
    list->devices.push_back(good);
    WASAPIAudioEngineTestAccess::collection(engine, collection);
    LogCapture capture;
    if (!capture.isValid()) return false;
    auto devices = engine.getAudioDeviceList(IAudioEngine::AUDIO_ENGINE_IN);
    std::string capturedLogs;
    if (!capture.read(capturedLogs)) return false;
    {
        for (const auto* required : {"WASAPI enumeration: Item", "direction = capture", "index = 0",
                                     "name = unavailable", "hr = ", "name = Good", "Could not activate IAudioClient",
                                     "Could not get stream format"})
            if (capturedLogs.find(required) == std::string::npos) return false;
    }
    if (devices.size() != 1 || devices[0].name != "Good" || devices[0].deviceId != 4 || !errors.empty()) return false;
    // No default endpoint/enumerator exists: explicit selection must be independent.
    int streamErrors = 0;
    auto selected = engine.getAudioDevice("Good", IAudioEngine::AUDIO_ENGINE_IN, 48000, 1);
    if (!selected || !errors.empty()) return false;
    if (engine.getAudioDevice("Missing", IAudioEngine::AUDIO_ENGINE_IN, 48000, 1)) return false;
    selected->setOnAudioError([](IAudioDevice&, const std::string&, void* state) {
        ++*static_cast<int*>(state);
    }, &streamErrors);
    selected->start();
    if (selected->isRunning() || streamErrors != 1) return false;
    // Explicit activation failure remains reported after successful enumeration.
    static_cast<Endpoint*>(good.Get())->failActivation = true;
    return !engine.getAudioDevice("Good", IAudioEngine::AUDIO_ENGINE_IN, 48000, 1) && errors.size() == 1;
}
bool endpointAtIndexZeroRemainsSelectable()
{
    WASAPIAudioEngine engine;
    auto collection = own<IMMDeviceCollection>(new Collection);
    auto* list = static_cast<Collection*>(collection.Get());
    list->failFirst = false;
    auto endpoint = own<IMMDevice>(new Endpoint);
    list->devices.push_back(endpoint);
    // Check the returned identity before enumeration can overwrite it.
    for (int index : {0, 4})
    {
        const auto spec = WASAPIAudioEngineTestAccess::specification(engine, endpoint, index);
        if (!spec.isValid() || spec.deviceId != index || spec.name != "Good") return false;
    }
    WASAPIAudioEngineTestAccess::collection(engine, collection);
    const auto devices = engine.getAudioDeviceList(IAudioEngine::AUDIO_ENGINE_IN);
    return devices.size() == 1 && devices[0].isValid() && devices[0].deviceId == 0 &&
        devices[0].name == "Good" &&
        engine.getAudioDevice("Good", IAudioEngine::AUDIO_ENGINE_IN, 48000, 1) != nullptr;
}
bool collectionFailureRemainsAnEngineError()
{
    int errors = 0;
    WASAPIAudioEngine engine;
    engine.setOnEngineError([&](IAudioEngine&, const std::string&, void*) { ++errors; }, nullptr);
    auto collection = own<IMMDeviceCollection>(new Collection);
    static_cast<Collection*>(collection.Get())->failCount = true;
    WASAPIAudioEngineTestAccess::collection(engine, collection);
    return engine.getAudioDeviceList(IAudioEngine::AUDIO_ENGINE_IN).empty() && errors == 1;
}
}
int main()
{
    wxInitializer initializer;
    if (!initializer.IsOk()) return 1;
    executeTestCase("unrelatedFailuresDoNotPreventExplicitDeviceOrDisplayErrors", unrelatedFailuresDoNotPreventExplicitDeviceOrDisplayErrors);
    executeTestCase("endpointAtIndexZeroRemainsSelectable", endpointAtIndexZeroRemainsSelectable);
    executeTestCase("collectionFailureRemainsAnEngineError", collectionFailureRemainsAnEngineError);
    return testResult();
}
