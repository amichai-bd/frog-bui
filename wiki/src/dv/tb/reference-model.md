# CPU Reference-Model Hook

`rv_cpu_reference_model_hook` consumes the same completed, non-speculative
events as the scoreboard and records the number observed. Its
`predicts_architecture()` result is false in issue #16.

Issue #17 owns implementing RV32I state, stepping rules, and predicted events.
Keeping the hook explicit now prevents a later model from depending on private
pipeline timing or bypass behavior.
