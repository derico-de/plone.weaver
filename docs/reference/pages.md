# Derived pages and templates

Use `plone:weaverPage` to publish a derived template at a URL.
Use `DerivedTemplate` directly when a Python view or viewlet needs to control how it renders.
Both take the `id` of a `mode="primary"` template, not an extension ID or a file path.

## `plone:weaverPage`

This ZCML directive registers a browser page in the `http://namespaces.plone.org/plone` namespace.
It uses the same registration machinery as `browser:page`, but supplies an `index` backed by the named template.
See [Create a card view](../how-to-guides/cards-view.md) for a complete example.

### Required attributes

| Attribute | Meaning |
| --- | --- |
| `name` | Traversal name without `@@`. With `name="cards_view"`, open `@@cards_view` on a matching context. |
| `template` | Primary template ID, for example `my.theme.cards`. Weaver checks the inheritance chain at startup. |
| `permission` | ZCML permission ID required to use the page, for example `zope2.View`. |

### Optional attributes

| Attribute | Meaning when supplied | Default |
| --- | --- | --- |
| `for` | Interface or class of the context on which to register the page. | Any context (`zope.interface.Interface`) |
| `layer` | Request layer on which to register the page. | `IDefaultBrowserLayer` |
| `class` | Python view class providing methods and properties the template calls. | Template-only view |
| `allowed_attributes` | Whitespace-separated extra view attributes accessible with the page permission. | None |
| `allowed_interface` | Whitespace-separated interfaces whose members are accessible with the page permission. | None |
| `menu` | Browser menu to register the page in. Requires `title`. | No menu entry |
| `title` | Translatable menu label. Requires `menu`. | No menu label |
| `attribute` | Only `__call__` is accepted. A different method cannot be combined with `template`. | `__call__` |

If the supplied `class` implements `__call__`, that method takes precedence over the default renderer.
Return `self.index()` from it to render the derived template.

Keep `allowed_attributes` and `allowed_interface` as narrow as possible.
They expose additional members of the view to callers with the page permission.
They don't define attributes on HTML elements.

A `browser:page` and a `plone:weaverPage` with the same `name`, `for` and `layer` conflict.
Choose a new traversal name if you want to keep both views.

## `DerivedTemplate` in Python

```{py:class} DerivedTemplate(template_id, content_type="text/html")
:module: plone.weaver.template

Use this descriptor in place of `ViewPageTemplateFile` on a view or viewlet class.
It resolves the backing file when needed, so the class can be imported before the patch is registered.

:param template_id: Required ID of a primary template.
:param content_type: MIME type used to compile the template. Defaults to `text/html`.
```

For example, a view that uses the listing's Python methods can render the card template like this.

```python
from plone.app.contenttypes.browser.folder import FolderView
from plone.weaver.template import DerivedTemplate


class CardsView(FolderView):
    index = DerivedTemplate("my.theme.cards")

    def __call__(self):
        return self.index()
```

Register `CardsView` with an ordinary `browser:page` using `class` and no `template` attribute.
This is an alternative to `plone:weaverPage`, not a second registration for the same URL.
