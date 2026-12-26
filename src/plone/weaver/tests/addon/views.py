from plone.app.layout.viewlets.common import LogoViewlet
from plone.weaver.template import DerivedTemplate


class SmallLogoViewlet(LogoViewlet):
    index = DerivedTemplate("shop.small-logo")
