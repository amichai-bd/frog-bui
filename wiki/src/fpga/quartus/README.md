# Quartus Flow Specifications

This directory defines the builder-owned DE10-Lite Quartus boundary. Checked-in
QPF/QSF/SDC and RTL remain source; selected software-image MIFs, materialized
projects, vendor databases, reports, logs, and SOFs remain generated output
below `workdir/fpga/`.

New users should begin with the [FPGA Command Guide](../README.md), which
chooses commands by intent and explains every user-facing flag. This directory
is the detailed implementation and evidence contract.

Use the focused contracts for:

- [analysis and synthesis](synthesis.md);
- [full compile](full-compile.md);
- [MIF reload](mif-reload.md);
- [safe DE10-Lite programming](../de10_lite/programming.md); and
- [materialization, naming, reports, and retention](artifacts.md).

Real flows require a licensed `runner:self-hosted`. Builder dry-runs are
write-free portable contract checks and never count as executed Quartus
evidence. Programming requires the authenticated artifact and USB-Blaster
proof defined by the safe-program contract.
