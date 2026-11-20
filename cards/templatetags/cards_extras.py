import hashlib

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
    ('sepia', 'dot-wood'),
    ('wood', 'dot-wood'),
    ('red', 'dot-red'),
    ('ruby', 'dot-red'),
    ('magenta', 'dot-magenta'),
    ('pink', 'dot-pink'),
    ('lavender', 'dot-lavender'),
    ('purple', 'dot-purple'),
    ('platinum', 'dot-silver'),
    ('silver', 'dot-silver'),
    ('white', 'dot-white'),
    ('onyx', 'dot-black'),
    ('black', 'dot-black'),
]


def _match_dot_keyword(name):
    lowered = (name or '').lower()
    for keyword, css_class in _DOT_KEYWORDS:
        if keyword in lowered:
            return css_class
    return None


@register.filter
def dot_class(name):
    return _match_dot_keyword(name) or 'dot-base'


@register.filter
def dot_style(name):
    """Inline fallback color for names with no recognized color keyword, so unmatched
    parallels (pattern-based names like "Mojo" or "Wave") each still get a distinct,
    stable dot color instead of all collapsing into the same flat gray."""
    if _match_dot_keyword(name):
        return ''
    digest = hashlib.md5((name or '').lower().encode()).hexdigest()
    hue = int(digest, 16) % 360
    return f'background: hsl({hue}, 55%, 45%);'
