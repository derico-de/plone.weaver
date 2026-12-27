# Positions and attributes

`position` is required on every `<xpath>`.
It determines which part of the selected element changes.

## Choose a position

Each example targets `<p>A</p>` with `expr="//p"`.
The first four use `<b>B</b>` as the body of `<xpath>`.
The results omit Weaver's source comments for clarity.

| Position | Result |
| --- | --- |
| `before` | `<b>B</b><p>A</p>` |
| `after` | `<p>A</p><b>B</b>` |
| `inside` | `<p>A<b>B</b></p>` |
| `replace` | `<b>B</b>` |
| `replace` with an empty body | No paragraph remains. |
| `attributes` setting `class` to `lead` | `<p class="lead">A</p>` |

## `before` and `after`

Insert a sibling immediately before the opening tag or after the entire element.
For example, given `<nav><a id="home">Home</a></nav>`, these operations put a link on either side of **Home**.

```xml
<xpath css:expr="#home" position="before"><a href="/news">News</a></xpath>
<xpath css:expr="#home" position="after"><a href="/help">Help</a></xpath>
```

The new links share the original link's parent.
They don't inherit a `tal:condition` or `tal:repeat` on the link itself.
If two operations insert **after** the same element, the second insertion sits closest to it.
To keep a group of siblings in a particular order, put them in one operation.

## `inside`

Append content just before the closing tag, after all existing children and text.
This adds a mark **inside** the link, so it is clickable too.

```xml
<xpath css:expr="#home" position="inside"><span aria-hidden="true"> ↗</span></xpath>
```

`inside` requires a closing tag.
A self-closing element such as `<div />` or a void element such as `<img>` has no insertion point inside it.
Use `before` or `after` to add a sibling instead.

## `replace`

Replace the whole element, including its tags, children and any TAL or METAL instructions on it.
Copy any instructions you still need onto the replacement.

```xml
<xpath css:expr="#home" position="replace"><span>Home</span></xpath>
```

To remove the element without replacing it, leave the operation empty.

```xml
<xpath css:expr="#home" position="replace" />
```

For all four markup positions, Weaver preserves the body as written, including whitespace.
Close non-void tags in the inserted markup.
An unclosed non-void target supports only `before` and `attributes` because Weaver can't determine where it ends.

## `attributes`

Change the opening tag while keeping the element and its contents.
Provide at least one `<attribute>` child and change each name only once per operation.

| Input on `<attribute>` | Default | Meaning |
| --- | --- | --- |
| `name` | Required | Exact attribute name in the source, including any prefix, such as `tal:attributes`. |
| Element body | Empty | Set or replace the value. Weaver trims surrounding whitespace. An empty value without `add` removes the attribute. |
| `add` | None | Append a value to the existing one. Don't combine a nonempty `add` with body text. |
| `separator` | One space | Join the old and added values. Used only with `add`. An empty separator also defaults to a space. |

### Set or create

For the logo viewlet, set `inherit` to `plone.app.layout:viewlets/logo.pt`.
This operation sets the image's entire `class` value and extends its TAL instructions.

```xml
<xpath expr="//a[@id='portal-logo']/img" position="attributes">
  <attribute name="class">my-logo</attribute>
  <attribute name="tal:attributes" add="width string:120" separator="; " />
</xpath>
```

### Append

To keep the existing classes, use `add` instead of body text.
This operation can follow the previous one in the same patch.

```xml
<xpath css:expr="#portal-logo > img" position="attributes">
  <attribute name="class" add="rounded" />
</xpath>
```

The class is now `my-logo rounded`.
If `class` had been missing or empty, it would be `rounded` without a leading space.
Weaver doesn't check whether the class is already present.

For a list of TAL statements, use `separator="; "`.
Weaver removes a single trailing delimiter before joining, so `src view/img_src;` becomes `src view/img_src; width string:120`.
It preserves a doubled delimiter such as `;;`, which represents an escaped semicolon in TAL.

### Remove

Leave `<attribute>` empty to remove the whole attribute, not just one token.
Removing an absent attribute has no effect.

```xml
<xpath css:expr="#portal-logo > img" position="attributes">
  <attribute name="class" />
</xpath>
```

There is no `remove` or `value` option.
To drop a single class, set the complete list you want to keep.

```{warning}
A later `tal:attributes` expression can overwrite a literal HTML attribute at render time.
If a template computes `class`, change the TAL expression that supplies it rather than only changing the static `class` value.
```
