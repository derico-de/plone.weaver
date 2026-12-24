from plone.app.contenttypes.browser.folder import FolderView
from plone.app.layout.viewlets.common import LogoViewlet
from plone.weaver.template import DerivedTemplate


class CardsView(FolderView):
    index = DerivedTemplate("shop.cards")

    def __call__(self):
        return self.index()


class BigCardsView(CardsView):
    index = DerivedTemplate("shop.big-cards")


class SmallLogoViewlet(LogoViewlet):
    index = DerivedTemplate("shop.small-logo")
