# Tochka Bank API Client

![PyPI version](https://img.shields.io/pypi/v/tochka-api.svg)

Tochka Bank API Client

* GitHub: https://github.com/pyrorhythm/tochka-api/
* PyPI package: https://pypi.org/project/tochka-api/
* Created by: **[Alexey Pechenin](https://pyrorhythm.dev/)** | GitHub https://github.com/pyrorhythm | PyPI https://pypi.org/user/pyrorhythm/
* Free software: MIT License

## Features

* Async client built on [niquests](https://niquests.readthedocs.io/), covering the full Tochka API (71 endpoints).
* Services grouped as namespaces - `client.open_banking`, `client.acquiring`, `client.sbp`, etc.
* Fully typed: Pydantic request/response models, typed query params via `Unpack[TypedDict]`.
* Sandbox/production switch, typed errors (`TochkaAPIError`), async context manager.
* Models regenerated from `swagger.json`; client mixins regenerated via `scripts/gen_client.py`.

## Development

To set up for local development:

```bash
# Clone your fork
git clone git@github.com:your_username/tochka-api.git
cd tochka-api

# Install in editable mode with live updates
uv tool install --editable .
```

This installs the CLI globally but with live updates - any changes you make to the source code are immediately available when you run `tochka_api`.

Run tests:

```bash
uv run pytest
```

Run quality checks (format, lint, type check, test):

```bash
just qa
```

## Author

Tochka Bank API Client was created in 2026 by Alexey Pechenin.
