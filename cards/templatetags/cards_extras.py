import hashlib

from django import template
from django.utils.safestring import mark_safe

register = template.Library()

_ICON_WRAPPER = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{}</svg>'

_SPORT_ICONS = {
    'Baseball': '<circle cx="12" cy="12" r="9"/><path d="M7.5 4.5 Q11 12 7.5 19.5"/><path d="M16.5 4.5 Q13 12 16.5 19.5"/>',
    'Basketball': '<circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><path d="M12 3v18"/><path d="M5.8 5.8 Q12 12 5.8 18.2"/><path d="M18.2 5.8 Q12 12 18.2 18.2"/>',
    'Football': '<path d="M3 12 Q7 4.5 12 4.5 Q17 4.5 21 12 Q17 19.5 12 19.5 Q7 19.5 3 12 Z"/><path d="M9 12h6" stroke-width="1.3"/><path d="M10.5 10.3v3.4M12 9.8v4.4M13.5 10.3v3.4" stroke-width="1.3"/>',
    'Soccer': '<circle cx="12" cy="12" r="9"/><path d="M12 8.2 15 10.5 13.8 14.3 10.2 14.3 9 10.5 Z"/><path d="M12 8.2V4.3M15 10.5l3.2-2.3M13.8 14.3l1.6 3.8M10.2 14.3l-1.6 3.8M9 10.5 5.8 8.2"/>',
    'Tennis': '<circle cx="12" cy="12" r="9"/><path d="M4.3 6.8 Q11 12 4.3 17.2"/><path d="M19.7 6.8 Q13 12 19.7 17.2"/>',
    'Hockey': '<path d="M6 4 V15 Q6 19 10.5 19 H15"/><rect x="15.5" y="17" width="5.5" height="3" rx="1.3"/>',
    'Golf': '<line x1="7" y1="3" x2="7" y2="21"/><path d="M7 3 L16.5 6.2 L7 9.4 Z"/><circle cx="16.5" cy="19.5" r="1.8"/>',
    'Racing': '<line x1="6" y1="3" x2="6" y2="21"/><path d="M6 3h11v8H6z" stroke-width="1.3"/><path d="M6 5h2.5v1.6H6zM11 5h2.5v1.6H11zM16 5h1.5v1.6H16M8.5 6.6H11v1.6H8.5zM13.5 6.6H16v1.6h-2.5zM6 8.2h2.5v1.6H6zM11 8.2h2.5v1.6H11zM16 8.2h1.5v1.6H16M8.5 9.8H11v1.4H8.5zM13.5 9.8H16v1.4h-2.5z" fill="currentColor" stroke="none"/>',
    'MMA': '<ellipse cx="13" cy="13" rx="6.5" ry="5.8"/><circle cx="6.5" cy="9.5" r="2.8"/><path d="M7.5 18.5h11M7.5 20.8h11"/>',
    'Wrestling': '<circle cx="12" cy="15" r="4.6"/><path d="M9.3 10.8 6.5 3.5M14.7 10.8l2.8-7.3"/><path d="M12 12.6v4.8" stroke-width="1.3"/>',
    'Multi-Sport': '<path d="M12 3 14.6 9.3 21.3 9.9 16.2 14.3 17.7 21 12 17.4 6.3 21 7.8 14.3 2.7 9.9 9.4 9.3 Z"/>',
}

_DEFAULT_ICON = '<circle cx="12" cy="12" r="9"/><path d="M12 7v6l4 2"/>'


@register.filter
def sport_icon(name):
    """Small inline icon for a sport, shown as a set-cover fallback when no card
    image exists. Falls back to a plain clock-ish glyph for an unrecognized name
    rather than erroring, since new sports get added here over time."""
    body = _SPORT_ICONS.get(name, _DEFAULT_ICON)
    return mark_safe(_ICON_WRAPPER.format(body))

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


@register.filter
def has_any_odds(variations):
    # Takes either serialized dicts (set_detail's cached categories) or real
    # Variation model instances (card_detail), which expose the same shape
    # as a dict value vs. an `.odds` property, respectively.
    return any((v.get('odds') if isinstance(v, dict) else v.odds) for v in variations)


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
