"""Script to automatically freeze and generate the OpenAPI JSON contract to docs/05-API-CONTRACTS.md."""

import json
import sys
from pathlib import Path

# Add project root to path to allow importing core modules
sys.path.append(str(Path(__file__).parent.parent))

from core.main import app


def generate_spec() -> None:
    """Extracts OpenAPI schema and writes it to docs/05-API-CONTRACTS.md."""
    schema = app.openapi()

    # Format the schema beautifully as indent-spaced JSON
    json_schema = json.dumps(schema, indent=2)

    output_content = f"""# 05 — Core Service API Contracts

> [!NOTE]
> This contract is automatically generated from the live FastAPI core service implementation
> and frozen to ensure future client or native rewrite compatibility.

```json
{json_schema}
```
"""

    output_path = Path(__file__).parent.parent / "docs" / "05-API-CONTRACTS.md"
    output_path.write_text(output_content, encoding="utf-8")
    print(f"Successfully generated OpenAPI schema in {output_path}")


if __name__ == "__main__":
    generate_spec()
