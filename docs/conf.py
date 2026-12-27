import tomllib
from pathlib import Path


metadata = tomllib.loads((Path(__file__).parents[1] / "pyproject.toml").read_text())["project"]
project = metadata["name"]
author = metadata["authors"][0]["name"]
release = metadata["version"]

extensions = ["myst_parser", "sphinx_copybutton"]
add_module_names = False
smartquotes = False
html_theme = "plone_sphinx_theme"
html_title = f"{project} {release}"
html_logo = "logo.svg"
html_theme_options = {
    "logo": {"text": project},
    "show_toc_level": 2,
}
