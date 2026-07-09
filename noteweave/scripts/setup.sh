#!/bin/bash
# setup.sh — NoteWeave environment setup script for Linux/macOS
set -e

# Get script and project directories
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
PROJECT_ROOT="$( dirname "$SCRIPT_DIR" )"

echo "Setting up NoteWeave development environment..."
echo "Project root: $PROJECT_ROOT"

# Check Python version
if ! command -v python3 &> /dev/null; then
    if ! command -v python &> /dev/null; then
        echo "Error: Python is not installed or not in PATH." >&2
        exit 1
    else
        PYTHON_CMD="python"
    fi
else
    PYTHON_CMD="python3"
fi

# Create virtual environment
VENV_PATH="$PROJECT_ROOT/.venv"
if [ ! -d "$VENV_PATH" ]; then
    echo "Creating virtual environment at $VENV_PATH..."
    $PYTHON_CMD -m venv "$VENV_PATH"
else
    echo "Virtual environment already exists at $VENV_PATH."
fi

# Determine pip/python paths inside venv
VENV_PYTHON="$VENV_PATH/bin/python"
VENV_PIP="$VENV_PATH/bin/pip"

# Upgrade pip
echo "Upgrading pip..."
$VENV_PYTHON -m pip install --upgrade pip

# Install dependencies in editable mode
CORE_DIR="$PROJECT_ROOT/core"
echo "Installing dependencies from core/pyproject.toml in editable mode..."
$VENV_PIP install -e "$CORE_DIR[dev]"

# Install pre-commit hooks
PRE_COMMIT_CMD="$VENV_PATH/bin/pre-commit"
GIT_ROOT=$(git rev-parse --show-toplevel)
echo "Git repository root: $GIT_ROOT"

echo "Installing pre-commit hooks..."
cd "$GIT_ROOT"
$PRE_COMMIT_CMD install

echo -e "\nSetup complete!"
echo "To activate the virtual environment, run:"
echo "    source .venv/bin/activate"
echo "To run the FastAPI core service:"
echo "    uvicorn main:app --reload"
