# CPU Retirement Tracker

`rv_cpu_retirement_tracker` consumes monitor observations and publishes an
ordered `rv_cpu_retire_event` only when `retire_valid_Q104H` is asserted outside
reset. Each event carries a sequence number and the package-owned `t_retire`.

Fetched, stalled, flushed, debug-held, reset, or otherwise killed instructions
must not enter this stream. The tracker sends each event exactly once to the
scoreboard, which steps the reference model and compares the predicted and
actual records in that same ordered transaction.
