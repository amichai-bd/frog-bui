# Canonical Memory-Map Contract

`cfg/memory_map.yaml` is the enforceable source of truth for every FROG value
shared across address decode, MMIO registers, software linking, image creation,
DV, and FPGA memory binding. It conforms to
`cfg/schema/memory_map.schema.json` with schema ID `frog.memory_map.v1`.

## Ownership

The Python builder owns parsing, semantic validation, deterministic generation,
and drift checking through `tools/build/memory_map.py`. No consumer may parse a
second ad hoc subset or maintain an independent numeric mirror.

The contract owns:

- address/data widths and endianness;
- region names, ordering, bases, sizes, containment, access, image roles, and
  linker identities;
- UART application-input and board MMIO offsets, access classes, masks, reset
  values, FIFO/status metadata, and PS/2 fields;
- VGA text/font geometry, timing, status fields, and pixel clock; and
- the declared generated-consumer paths.

Module behavior, pipeline timing, linker section placement rules, reset-PC
policy, FPGA pin assignments, and Quartus flow behavior stay in their owning
HAS/MAS/software/FPGA specs. They may consume canonical values but must not be
moved into the map merely to centralize unrelated behavior.

## Generated Consumers

The following checked-in source files are deterministic consumers:

| Consumer | Generated boundary |
| --- | --- |
| `src/rtl/rv_cpu/rv_pkg.sv` | Delimited memory-map parameter block; CPU/CSR types and behavior remain hand-owned. |
| `src/sw/include/frog/memory_map.h` | Entire public constants header. |
| `src/sw/frog.ld` | Delimited `MEMORY` block; `SECTIONS`, entry, and stack policy remain hand-owned. |

Regenerate only with:

```text
python tools/build/frog_builder.py -memory_map_generate -json
```

Generation uses explicit `order` fields and normalized hashing, so source
mapping order cannot perturb output. The checked-in outputs include provenance
and the canonical model SHA-256. Manual edits are drift and fail hosted checks.

## Validation And Failure Policy

```text
python tools/build/frog_builder.py -memory_map_check -json
python -m unittest tools.build.test_memory_map -v
```

The check is read-only and nonzero on parse/schema failure, duplicate names or
orders, unsafe symbols, region overlap, bad power-of-two size/alignment,
address overflow, parent cycles/containment failures, MMIO offset
alignment/containment/collision, mask width or reset-mask failures, overlapping
fields, field/mask disagreement, invalid UART FIFO/status/control contracts,
VGA capacity/timing disagreement, missing
schema metadata, or generated drift. Diagnostics name the YAML key, consumer
path/line where relevant, observed/expected content, and regeneration command.

`-config_qa`, `-rtl_compile`, every software-image dry run/build, the UART image
loader, and Quartus plan/materialization validation consume the same parsed
model. A stale or invalid contract cannot be treated as a warning or PASS.

Fixtures under `tools/build/fixtures/memory_map/` cover overlap, alignment,
duplicate names, register containment, mask width, and field overlap. The unit
suite also covers malformed numbers, duplicate YAML keys, deterministic
ordering, one-value cross-layer propagation, write-free checks, stale-output
failure, and generated-manifest hash binding.

## Software-Image And Reload Handoff

Every successful `frog.generated_software_image.v1` manifest records:

- `memory_map: cfg/memory_map.yaml`;
- `memory_map_schema: frog.memory_map.v1`;
- `memory_map_sha256`; and
- `memory_regions` entries with exact canonical `base`, `size`, `access`, and
  `image` metadata for IMEM, DMEM, VGA text, and VGA font.

The FPGA materialization/reload flow validates its required memory list, VGA
pixel clock, and generated-image metadata against this model. Issue #33 uses
the same `tools.build.memory_map` validation and generated manifest metadata;
it adds no reload-specific address table or parser. Issue #131 did not
implement fitted-database MIF reload or programming.

## Compatibility And Change Process

Additive fields retain schema/version 1 when old consumers remain valid.
Renaming/removing fields or changing their meaning requires a schema ID and
version bump plus coordinated consumer migration. Any intentional architectural
address, size, or MMIO behavior change must update the owning architecture
specs and tests in the same issue; regeneration alone is not design approval.
