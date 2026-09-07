# ps2_keyboard

`tb/tb_ps2_keyboard_smoke.sv` drives good and malformed serialized frames and
checks FIFO order, accepted-read pop, held requests, MMIO status/control,
disable, clear, overflow behavior, and the sticky synchronized-clock activity
diagnostic.

Run through the builder:

```text
python tools/build/frog_builder.py -ps2_smoke
```

Use `-dry_run` for hosted-safe source/command validation. The checked-in
descriptor is `ps2-keyboard-smoke.dv.json`, registered in level0.
