from django import template

register = template.Library()

_DOT_KEYWORDS = [
    ('superfractor', 'dot-super'),
    ('foilfractor', 'dot-super'),
    ('frozenfractor', 'dot-super'),
    ('gold', 'dot-gold'),
    ('yellow', 'dot-yellow'),
    ('aqua', 'dot-aqua'),
    ('teal', 'dot-teal'),
    ('blue', 'dot-blue'),
    ('green', 'dot-green'),
    ('emerald', 'dot-green'),
    ('orange', 'dot-orange'),
    ('bronze', 'dot-bronze'),
    ('wood', 'dot-wood'),
    ('red', 'dot-red'),
    ('magenta', 'dot-magenta'),
    ('pink', 'dot-pink'),
    ('lavender', 'dot-lavender'),
    ('purple', 'dot-purple'),
    ('silver', 'dot-silver'),
    ('white', 'dot-white'),
    ('black', 'dot-black'),
]


@register.filter
def dot_class(name):
    lowered = (name or '').lower()
    for keyword, css_class in _DOT_KEYWORDS:
        if keyword in lowered:
            return css_class
    return 'dot-base'
