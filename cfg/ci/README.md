# ci

Ownership: CI helper inputs and hosted-check configuration.

The current hosted CI bootstrap calls:

```text
python tools/build/frog_builder.py -bootstrap -tag ci
```

Future files in this directory may select hosted-safe builder targets, but they
must remain checked-in source inputs. Generated logs and build outputs belong
under ignored `workdir/` locations or CI artifacts.

`dv_regressions.json` is the checked-in `frog.dv_regressions.v1` CPU regression
manifest. It owns level purpose, ordered test labels, builder actions, runner
class, timeouts, and required log markers. Level1 includes level0 so broader
runs cannot accidentally omit the fast architectural gate. Generated logs are
written below ignored `workdir/regression/` paths.
