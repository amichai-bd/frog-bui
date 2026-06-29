# ci

Ownership: CI helper inputs and hosted-check configuration.

The current hosted CI bootstrap calls:

```text
python tools/build/frog_builder.py -bootstrap -tag ci
```

Future files in this directory may select hosted-safe builder targets, but they
must remain checked-in source inputs. Generated logs and build outputs belong
under ignored `workdir/` locations or CI artifacts.
