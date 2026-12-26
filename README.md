# Packdelta

**What made this release bigger?** Compare two APKs, Android App Bundles, or ZIP files and trace the size change to individual files. Runs offline with Python 3.10+ and its standard library.

![Demo comparing two fictional Harbor releases](docs/preview.png)

## Try it in 30 seconds

From the repository folder, run

```sh
python packdelta.py --demo --html demo.html
```

Open `demo.html` in a browser or open the [included sample](docs/index.html) locally. Search for `audio/` to see how replacing a 6 MiB WAV with a 1 MiB OGG saved 5 MiB. Select Growth to find the level pack that grew by 9 MiB. All demo data is synthetic.

## Compare your releases

```sh
python packdelta.py previous.apk current.apk --html changes.html
python packdelta.py previous.aab current.aab --json
```

Keep `packdelta.py` and `report.html` together. Use a fresh output filename each time. Reports are self-contained and include build names and internal paths. Review them before sharing.

## Enforce a size budget

After your CI job downloads a baseline and builds the candidate, run

```yaml
- name: Limit APK growth to 2 MiB
  run: python packdelta.py baseline.apk candidate.apk --max-growth 2097152
```

Exit code 0 means success, 1 means growth exceeded the budget, and 2 indicates a usage or input/output error. Growth exactly at the limit passes. Combine with `--json` for machine-readable results in bytes.

## How the numbers work

Packdelta reads the ZIP directory without extracting files. It matches exact paths and ranks changes by absolute compressed byte difference. A missing file has a null size in JSON. A rename appears as a removal and an addition. Equal-size content changes are omitted. Duplicate paths are rejected.

**Archive change = sum of file changes + overhead change.** Overhead groups everything outside compressed payloads, including ZIP metadata, padding and signing blocks.

Compare similar builds with matching architectures and build settings. AAB size does not predict a specific device’s Play download. Nested packs appear as single files. Use trusted builds because Packdelta relies on archive metadata and does not verify integrity or signatures.

## Contributing

Run `python -m unittest discover -s tests -v`. Include a small synthetic fixture for new behaviors. Please keep proprietary builds and signing material out of issues and pull requests.

## License

MIT
