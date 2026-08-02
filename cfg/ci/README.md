# ci

Ownership: CI helper inputs and hosted-check configuration.

The current hosted CI bootstrap calls:

```text
python tools/build/frog_builder.py -bootstrap -tag ci
```

Future files in this directory may select hosted-safe builder targets, but they
must remain checked-in source inputs. Generated logs and build outputs belong
under ignored `workdir/` locations or CI artifacts.

`dv_regressions.json` is the checked-in DV selection seed. Issue #16 registers
the structured `rv32i-smoke` selector at `level0`; later issues populate the
broader levels and implement regression report collection.
