# CPU Testbench Monitor

`rv_cpu_monitor` is passive. On each clock it publishes a typed observation
containing `retire_Q104H` and its commit qualifier. It may also count lower-level
events, currently the load-use hazard, for focused component checks.

Raw observations are not architectural commits. The retirement tracker owns
that qualification boundary.

For SoC software tests, the reusable harness also observes public VGA RGB,
HSYNC, VSYNC, visible/hblank/vblank status, CPU-domain synchronized status,
debug responses, MMIO state, and PS/2 pin/FIFO effects. These observers do not
drive the DUT. Program-specific tops request semantic checks from the harness
rather than sampling private pipeline or raster state. The only hierarchy
coupling is the documented setup/inspection adapter for memory arrays.
