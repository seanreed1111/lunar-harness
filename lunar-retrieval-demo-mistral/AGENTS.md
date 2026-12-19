# Agent Instructions

## Project Requirements

**THIS IS A PYTHON PROJECT THAT USES UV ONLY.**

### Python Version
- **Minimum required: Python 3.12**
- Recommended: Python 3.12 or 3.13
- Do NOT use Python 3.11 or lower

### Package Manager
- **ONLY use uv** for all package management tasks
- Do NOT use pip, poetry, or any other package manager
- Do NOT use virtualenv, venv, or conda directly

### Testing Framework
- **ALL testing is done using pytest**
- Do NOT use unittest, nose, or any other testing framework
- Always use `uv run pytest` to run tests

## Essential Commands

### Setup
```bash
# Check Python version (must be 3.12+)
python --version

# Check uv is installed
uv --version
```

### Dependency Management
```bash
# Add a production dependency (uv will resolve latest compatible version)
uv add <package-name>

# Add a development dependency (uv will resolve latest compatible version)
uv add --dev <package-name>

# Install all dependencies with latest compatible versions
uv sync

# Install only production dependencies
uv sync --no-dev

# Update all dependencies to latest compatible versions
uv sync --upgrade

# Update specific dependency to latest version
uv add --upgrade <package-name>
```

### Running Commands
```bash
# ALWAYS use uv run for Python commands
uv run python script.py
uv run pytest
uv run ruff check .

# Do NOT use: python script.py (might use wrong environment)
# Do NOT use: pytest (might use wrong environment)
```

### Environment
```bash
# uv automatically manages the virtual environment
# The environment is stored in .venv by default

# To see where uv stores the environment
uv venv --path
```

## Forbidden Actions

❌ **DO NOT** use `pip install` - use `uv add` instead
❌ **DO NOT** use `pip` directly for any reason
❌ **DO NOT** create virtual environments with `python -m venv`
❌ **DO NOT** use `poetry` or any other package manager
❌ **DO NOT** use Python versions below 3.12
❌ **DO NOT** run Python commands without `uv run` prefix
❌ **DO NOT** use unittest, nose, or any other testing framework - use pytest only
❌ **DO NOT** pin package versions unnecessarily - let uv resolve latest compatible versions
❌ **DO NOT** use old/stale package versions - always update to latest compatible

## Allowed Actions

✅ Use `uv add` to add dependencies (gets latest compatible version)
✅ Use `uv sync` to install dependencies
✅ Use `uv sync --upgrade` to update all dependencies to latest compatible versions
✅ Use `uv run` to execute Python commands
✅ Use ty for type checking (faster than mypy)
✅ Use `uv build` to build packages
✅ Use `uv publish` to publish packages
✅ Use `uv pip` only when absolutely necessary (rare)
✅ Use `uv index versions <package>` to check available versions

## Common Tasks

**ALWAYS use the latest compatible versions - uv will automatically resolve these for you.**

### Adding a new dependency
```bash
# Adds latest compatible version of requests
uv add requests

# Add with specific version range (only if necessary)
uv add "requests>=2.31.0"
```

### Adding a dev dependency
```bash
# Adds latest compatible version of pytest
uv add --dev pytest

# Add multiple dev dependencies at once
uv add --dev pytest pytest-cov ruff ty
```

### Running tests
```bash
uv run pytest
```

### Linting
```bash
# Only check first party packages (src/) and their tests
uv run ruff check src/ tests/
uv run ruff format src/ tests/
```

### Type Checking
```bash
# Use ty for type checking (faster alternative to mypy)
# Only check first party packages (src/) and their tests
uv run ty check src/ tests/

# Check specific files or directories
uv run ty check src/module.py

# Check with strict mode for additional checks
uv run ty check --strict src/

# Check and show errors with context
uv run ty check --show-error-codes src/

# Check with configuration file
uv run ty check --config ty.toml src/
```

### Running the main script
```bash
uv run python -m src.main
```

### Building the project
```bash
uv build
```

### Checking for latest versions
```bash
# Check what versions are available for a package
uv index versions <package-name>

# Check what's currently installed
uv pip list

# Check if a specific package has updates
uv pip show <package-name>
```

## Configuration Files

- `pyproject.toml` - Main project configuration
- `uv.lock` - Lock file (commit this! - contains exact versions of all dependencies)
- `.venv/` - Virtual environment (do NOT commit this)
- `ty.toml` - Optional ty configuration file (commit this if used)

**IMPORTANT**: After running `uv sync` or `uv add`, the `uv.lock` file will be updated with the exact latest compatible versions. Always commit this file to ensure reproducible builds.

## ty Configuration

Create a `ty.toml` file for custom ty settings:

```toml
[tool.ty]
# Enable strict mode for additional type checks
strict = true

# Show error codes in output
show_error_codes = true

# Files or directories to check (default: all Python files)
files = ["src/", "tests/"]

# Exclude patterns
exclude = ["**/migrations/*", "**/generated/*"]

# Python version to target
python_version = "3.12"
```

Run ty with your configuration:
```bash
uv run ty check
```

## Version Compatibility

When adding dependencies, ensure they support Python 3.12+.

**IMPORTANT: Always install the latest compatible versions**

Check compatibility and get latest versions with:
```bash
# This will automatically resolve and install the latest compatible version
uv add <package>

# To see what version would be installed without actually installing:
uv add <package> --dry-run

# To update all dependencies to their latest compatible versions:
uv sync --upgrade

# To check for outdated dependencies:
uv sync --upgrade --dry-run
```

uv automatically resolves the latest compatible versions from PyPI, so you don't need to specify version numbers. This ensures you always get the most recent, compatible packages.

## Debugging

If a command doesn't work:
1. Make sure you're using `uv run` prefix
2. Check Python version: `python --version` (must be 3.12+)
3. Check uv is installed: `uv --version`
4. Run `uv sync --upgrade` to ensure you have the latest compatible dependencies installed
5. Check installed versions: `uv pip list` or `uv pip show <package>`

## Remember

- **Python 3.12+ ONLY**
- **uv ONLY** for package management
- **uv run** for all Python commands
- **pytest ONLY** for all testing
- **ALWAYS use latest compatible versions** - do NOT pin to old/stale package versions
- **uv sync --upgrade** to update all dependencies to latest compatible versions

## Working style
- Make the smallest change that meets the criteria.
- If a criterion is ambiguous, stop and ask instead of guessing.
- When done, list every file you changed and why.
- **MUST explicitly ask for and receive authorization before changing any test file**.
