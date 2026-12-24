# Plone Weaver

Patch Plone page templates from add-ons, with XPath instead of copies

## Features

- Compatible with Plone 6.2+

## Installation

Add `plone.weaver` to your project's dependencies:

```python
# In your pyproject.toml
dependencies = [
    "plone.weaver",
    # ...
]
```

Then activate the addon in your Plone site's control panel or via GenericSetup.

## Development

### Setup

```bash
# Clone the repository
git clone https://github.com/collective/plone.weaver.git
cd plone.weaver

# Create virtual environment
python -m venv venv
source venv/bin/activate

# Install in development mode
pip install -e ".[test]"
```

### Running Tests

```bash
pytest
```

### Running Tests with Coverage

```bash
pytest --cov=plone.weaver --cov-report=html
```

## License

GPL-2.0-or-later

## Author

Maik Derstappen <md@derico.de>
