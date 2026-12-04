# Contributing to P-Meet

P-Meet is an educational Python networking project. Contributions should keep
the client/server media path and the documented application protocol clear.

## Development setup

Create a virtual environment and install `requirements.txt` as described in
the README. Run commands from the repository root. The server itself uses
only the Python standard library.

```bash
python -m unittest discover -v
python -m compileall -q pmeet tests tools
```

Use the virtual environment's Python executable. Tk tests need a graphical
desktop; camera and microphone tests use fake device APIs and do not record
physical devices. Media tests require Pillow and NumPy. Use
`python tools/run_checks.py` if you intentionally want to regenerate the
tracked Markdown/JSON validation reports.

## Pull requests

1. Create a feature branch for your change.
2. Update the protocol or architecture documentation when behavior changes.
3. Run the tests relevant to the change and include the results in your PR.
4. For UI changes, include a screenshot with test data.
5. Submit a pull request and wait for review before merging.

Describe the concrete behavior change, how it was verified, and any remaining
limits. Do not mark physical multi-device scenarios as passed unless they
were actually performed. Reference requirement IDs from `docs/REQUIREMENTS.md`
when they help explain a change.

Do not commit virtual environments, IDE state, credentials, private keys,
or packet captures containing personal meeting data. Use a minimal test case
with synthetic data when reporting a bug.

Contributions are distributed under the project's [MIT license](LICENSE).
