from django import template

register = template.Library()

_DOT_KEYWORDS = [
    ('superfractor', 'dot-super'),
    ('gold', 'dot-gold'),
    ('aqua', 'dot-aqua'),
    ('blue', 'dot-blue'),
    ('green', 'dot-green'),
    ('orange', 'dot-orange'),
    ('red', 'dot-red'),
    ('black', 'dot-black'),
]


@register.filter
def dot_class(name):
    lowered = (name or '').lower()
    for keyword, css_class in _DOT_KEYWORDS:
        if keyword in lowered:
            return css_class
    return 'dot-base'
