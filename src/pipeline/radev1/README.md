# Frozen RADEV1 EOO text compatibility

Source revision, source/output hashes and changes are recorded in provenance.json.
The complete original notices remain in every derived source and in the installed
W2MWS-RADEV1-NOTICE.txt. Do not substitute the official backend's BPSK LDPC decoder
for this QPSK decoder, or change CRC, interleaving, mapping or padding.

The wire payload is eight legacy characters, CRC-8, LDPC(112,56), interleaved
QPSK followed by the original known padding. RX receives complex-symbol count;
TX and the backend EOO callback use float count (two floats per complex symbol).
Invalid buffers, nonfinite energy and zero-energy symbols are rejected before
normalization. Valid-input arithmetic/acceptance is preserved.

The application owns one text object per selected mode. V1 encoding runs under
modemLifetimeMutex_ on the non-realtime caller. PreparedEoo provides a preallocated,
lock-free single-producer/single-consumer triple buffer: the middle index and dirty
bit exchange ownership atomically; producer and reader never access the same
buffer. Intermediate updates coalesce to the newest complete callsign. Only the
TX worker copies a published buffer into RADE immediately before EOO generation.
No waiting, allocation or GUI mutex is introduced on that path.

RX invokes the synchronous backend observer on its worker. Its borrowed buffer
is consumed before the next modem frame; the callback publishes text to the
existing fixed FIFO. Callback registration occurs before processing. The legacy
LDPC graph allocates at static initialization; decoding uses local work arrays.
Callback/statistics snapshot spin locks are inherited from the legacy source;
registration stays immutable and production BER statistics are disabled. The
codec is not claimed to have passed realtime/sanitizer checks until CI runs.

Workers must be joined and pipelines destroyed before text/context/modem cleanup.
V2 uses official backend text and reset-on-gap behavior, not this module.

Frozen expected vectors are generated independently from the old reference
matrix and documented protocol, never from this codec. See test/fixtures/radev1
and the Phase 27C integration record for validation limits.
