# Packdelta

[![Tests](https://github.com/M-Ibrahim182/packdelta/actions/workflows/tests.yml/badge.svg)](https://github.com/M-Ibrahim182/packdelta/actions/workflows/tests.yml) · [Download](https://github.com/M-Ibrahim182/packdelta/releases/latest) · [GitHub Action](#github-action)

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

## Find duplicate assets

Run `python packdelta.py old.apk new.apk --duplicates` to list duplicate contents in the new build. Add `--json` for paths and uncompressed bytes per copy. This optional scan reads up to 512 MiB of matching-size entries, skips empty files and compares SHA-256 digests. Identical assets may be necessary at multiple paths. Verify references before removing anything.

## Enforce a size budget

After your CI job downloads a baseline and builds the candidate, run

```yaml
- name: Limit APK growth to 2 MiB
  run: python packdelta.py baseline.apk candidate.apk --max-growth 2097152
```

Exit code 0 means success, 1 means growth exceeded the budget, and 2 indicates a usage or input/output error. Growth exactly at the limit passes. Combine with `--json` for machine-readable results in bytes.

## GitHub Action

Add this step after your workflow produces two builds on an Ubuntu runner with Python 3.10+.

```yaml
- name: Check Android size
  id: size
  uses: M-Ibrahim182/packdelta@v1.0.0
  with:
    before: builds/baseline.apk
    after: builds/candidate.apk
    max-growth: 2097152
```

Use the `pull_request` event and grant the job these permissions.

```yaml
permissions:
  contents: read
  pull-requests: write
```

Packdelta updates a single bot comment with the top ten changes, archive overhead and budget status. It writes a job summary before enforcing the optional limit. Read the signed byte difference from `steps.size.outputs.delta`. The action uses the built-in GitHub token. Failed comment requests fail the step.

Fork PRs, Dependabot PRs and other events get the summary only. Set `comment: "false"` for summary-only runs on private build paths or read-only jobs. Use one comparison per PR and cancel superseded runs. See the [working workflow](.github/workflows/size.yml) for an example that compares source ZIPs against the PR base.


## How the numbers work

Packdelta reads the ZIP directory without extracting files. It matches exact paths and ranks changes by absolute compressed byte difference. A missing file has a null size in JSON. A rename appears as a removal and an addition. Equal-size content changes are omitted. Duplicate paths are rejected.

**Archive change = sum of file changes + overhead change.** Overhead groups everything outside compressed payloads, including ZIP metadata, padding and signing blocks.

Compare similar builds with matching architectures and build settings. AAB size does not predict a specific device’s Play download. Nested packs appear as single files. Use trusted builds because Packdelta relies on archive metadata and does not verify integrity or signatures.

## Contributing

Run `python -m unittest discover -s tests -v`. Include a small synthetic fixture for new behaviors. Please keep proprietary builds and signing material out of issues and pull requests.

## License

MIT
