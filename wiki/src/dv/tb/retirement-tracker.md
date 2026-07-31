# CPU Retirement Tracker

`rv_cpu_retirement_tracker` consumes monitor observations and publishes an
ordered `rv_cpu_retire_event` only when `retire_valid_Q104H` is asserted outside
reset. Each event carries a sequence number and the package-owned `t_retire`.

Fetched, stalled, flushed, debug-held, reset, or otherwise killed instructions
must not enter this stream. The tracker fans the same committed event to the
scoreboard and reference-model hook.
