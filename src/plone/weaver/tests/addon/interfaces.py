from zope.interface import Interface


class IShopLayer(Interface):
    """Sites with the shop."""


class IThemeLayer(Interface):
    """Sites with the theme."""


class IBrokenLayer(Interface):
    """Sites with a patch that fails while it renders."""
