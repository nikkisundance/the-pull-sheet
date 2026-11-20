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


_HIT_KEYWORDS = [
    ('autograph', 'hit-auto'),
    ('relic', 'hit-relic'),
    ('memorabilia', 'hit-relic'),
    ('parallel', 'hit-parallel'),
    ('refractor', 'hit-parallel'),
    ('insert', 'hit-insert'),
]


@register.filter
def hit_class(description):
    lowered = (description or '').lower()
    for keyword, css_class in _HIT_KEYWORDS:
        if keyword in lowered:
            return css_class
    return 'hit-other'
