from zope.interface import Interface


class IShopLayer(Interface):
    """Sites with the shop."""


class IThemeLayer(Interface):
    """Sites with the theme."""


class IJbotLayer(Interface):
    """Sites where z3c.jbot replaces the logo."""


class IBrokenLayer(Interface):
    """Sites with a patch that fails while it renders."""
