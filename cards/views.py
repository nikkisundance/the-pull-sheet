import json

from django.core.cache import cache
from django.db.models import Count, Prefetch, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.test import RequestFactory
from django.utils.text import slugify
from django.views.generic import DetailView, ListView, RedirectView

from .models import Card, Manufacturer, NewsPost, Set, SetImage, Sport, strip_accents


class SetDetailRedirectView(RedirectView):
    permanent = True

    def get_redirect_url(self, *args, **kwargs):
        return get_object_or_404(Set, pk=kwargs['pk']).get_absolute_url()


class SetListView(ListView):
    model = Set
    template_name = 'cards/set_list.html'
    context_object_name = 'sets'
    paginate_by = 50

    def get_queryset(self):
        qs = (
            super().get_queryset()
            .select_related('sport', 'manufacturer')
            .prefetch_related(
                Prefetch(
                    'images',
                    queryset=SetImage.objects.order_by('order', 'id'),
                    to_attr='cover_images',
                )
            )
            .order_by('-year', 'name')
        )
        sport = self.request.GET.get('sport')
        manufacturer = self.request.GET.get('manufacturer')
        query = self.request.GET.get('set_q', '').replace('\x00', '').strip()
        if sport and sport.isdigit():
            qs = qs.filter(sport_id=sport)
        if manufacturer and manufacturer.isdigit():
            qs = qs.filter(manufacturer_id=manufacturer)
        # Each word has to match the set's name or its year, so "2026 chrome"
        # narrows to both while "2026" or "chrome" alone still works.
        for word in query.split():
            qs = qs.filter(Q(name__icontains=word) | Q(year__icontains=word))
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['sports'] = (
            Sport.objects.annotate(set_count=Count('sets'))
            .filter(set_count__gt=0)
            .order_by('name')
        )
        context['manufacturers'] = Manufacturer.objects.all()
        context['selected_sport'] = self.request.GET.get('sport', '')
        context['selected_manufacturer'] = self.request.GET.get('manufacturer', '')
        context['selected_q'] = self.request.GET.get('set_q', '')
        filters = self.request.GET.copy()
        filters.pop('page', None)
        context['querystring'] = filters.urlencode()
        # Every sport/manufacturer/set_q/page combination is otherwise its
        # own crawlable URL — near-duplicates of each other and of the bare
        # "/" — which was burying the real content (set checklist pages) in
        # Search Console's "crawled - currently not indexed" bucket. Keep
        # them functional for visitors, just not indexed.
        context['is_filtered'] = bool(self.request.GET)
        return context


CATEGORY_ORDER = ['Base', 'Inserts', 'Autographs']

# Subsets that are really just a continuation of the base checklist (e.g. a
# separately-numbered rookie block, or a short-print/parallel variation of
# base or rookie cards sharing the base design) rather than a themed insert,
# and so belong in the Base category alongside 'Base'. Matched by prefix
# since sets name these variants inconsistently (e.g. "Base Cards Common",
# "Rookie Image Variation"). Subsets that are themselves autograph subsets
# (e.g. "Base Variation Autographs") still route to Autographs below.
BASE_PREFIXES = ('Base', 'Rookie')

# Some brands split their base checklist into several named chapters
# instead of one "Base" subset, rather than naming each piece with a
# "Base"/"Rookie" prefix:
#   - Panini Select's "venue level" tiers (an arena-seating metaphor) —
#     Terrace/Mezzanine/Field Level (soccer), Concourse/Premier
#     Level/Ringside (WWE).
#   - Topps Bowman Chrome Sapphire's "Chrome NFL Base"/"Chrome Rookie Base"
#     (the word "Base" is a suffix here, not a prefix BASE_PREFIXES would
#     catch).
#   - Topps Chrome Formula 1's theme chapters (F1 Drivers, F1 Cars, Grand
#     Prix Winners, ...), which chain into one continuously-numbered base
#     checklist across every year of the product.
#   - Topps Decades WWE's era/theme chapters (In Your House, Pioneers, ...),
#     same continuously-numbered pattern.
# Matched by exact name, not prefix, since a name like "Ringside" (WWE
# Select's base tier) must not also catch a real insert/autograph subset
# that happens to share the word, such as "Ringside Relics" or "Ringside
# Action Signatures". Verified against every existing set before adding —
# none of these names are reused elsewhere for an unrelated subset.
BASE_TIER_NAMES = {
    # Panini Select
    'Concourse', 'Mezzanine', 'Field Level', 'Terrace', 'Premier Level', 'Ringside',
    # Topps Bowman Chrome Sapphire Football
    'Chrome NFL Base', 'Chrome Rookie Base',
    # Topps Chrome Formula 1 (all years)
    'F1 Drivers', 'F2 Drivers', 'F3 Drivers', 'F1 Academy Drivers', 'F1 Cars',
    'Grand Prix Winners', 'Grand Prix Driver of the Day', 'F1 Award Winners',
    'F1 Legends', 'F1 Duo', 'F1 Team Logo', 'F1 Team Principals', 'F1 Freshest',
    'F2 Cars', 'F3 Cars', 'Sprint Winners', 'Pole Position', 'F1 Racers',
    'F2 Racers Future Stars', 'F1 Crew', 'F1 Freshest True Rookies',
    # Topps Decades WWE 90's Edition
    'Enter the Warzone', 'In Your House', 'Pioneers', 'Mercurial Talents',
    'The Competition', 'Undisputed Champions', 'Greatest Gimmicks',
    'Moments in History', 'Superstars', 'Tag Team Dual', 'Champion v Champion',
    'Triple Threat', 'Stables', 'Behind The Curtain',
}


def category_for(subset, cards):
    if subset in BASE_TIER_NAMES:
        return 'Base'
    if subset.startswith(BASE_PREFIXES) and 'Autograph' not in subset:
        return 'Base'
    # A subset can genuinely mix signed and unsigned cards under one name
    # (e.g. a relic insert where only some players also signed) — file the
    # whole subset as Autographs if any of its cards are, rather than going
    # by whichever card happens to be encountered first.
    return 'Autographs' if any(c.is_autograph for c in cards) else 'Inserts'


# 24h matches the old full-page cache_page timeout. Entries are also
# refreshed directly (not just invalidated) by import_checklist right after
# a real import, and by the warm_set_cache management command at deploy
# time (see build.sh) — so a visitor should rarely be the one paying for a
# cold cache.
SET_CATEGORIES_CACHE_TIMEOUT = 60 * 60 * 24


def set_categories_cache_key(set_id):
    return f'set_categories:{set_id}'


def _serialize_card(card):
    # Plain dict, not the Card instance — Django templates resolve
    # `card.foo` against a dict key before an attribute, so the template
    # doesn't change, but pickling/unpickling this for the cache is far
    # cheaper than a real model instance (no _state, no related managers).
    return {
        'card_number': card.card_number,
        'is_rookie': card.is_rookie,
        'is_autograph': card.is_autograph,
        'is_relic': card.is_relic,
        'team': str(card.team) if card.team_id else None,
        'subset': card.subset,
        'players': [p.name for p in card.players.all()],
    }


def _serialize_variation(variation):
    return {
        'name': variation.name,
        'print_run': variation.print_run,
        'odds': variation.odds,
    }


def build_set_categories(set_obj):
    """The expensive part of a set's checklist page: group every card into
    its subset, every subset into Base/Inserts/Autographs, and sort — which
    means walking every card/variation/player row in the set. Slow for the
    biggest checklists (1000+ cards), so callers should cache the result
    (see set_categories_cache_key / warm_set_categories_cache) rather than
    call this directly on every request.
    """
    cards = (
        set_obj.cards
        .select_related('team')
        .prefetch_related('players', 'variations')
        .order_by('subset', 'sort_key', 'card_number')
    )
    subsets = {}
    for card in cards:
        entry = subsets.setdefault(card.subset, {'cards': [], 'key': None})
        entry['cards'].append(card)
        if entry['key'] is None:
            entry['key'] = list(card.variations.all())
    subset_category = {
        name: category_for(name, data['cards']) for name, data in subsets.items()
    }

    def subset_rank(name):
        if name in ('Base', 'Base Cards') or name in BASE_TIER_NAMES:
            return 0
        if name.startswith(BASE_PREFIXES):
            return 1
        return 2

    def subset_sort_key(name):
        # Venue-tier base subsets (see BASE_TIER_NAMES) read in printed card
        # order, not alphabetical — e.g. Terrace/Mezzanine/Field Level must
        # come out in that order, not "Field Level" first.
        tiebreak = subsets[name]['cards'][0].sort_key if name in BASE_TIER_NAMES else 0
        return (subset_rank(name), tiebreak, name)

    sorted_subset_names = sorted(subsets, key=subset_sort_key)
    categories = [
        {
            'name': category,
            'subsets': [
                (
                    name,
                    {
                        'cards': [_serialize_card(c) for c in subsets[name]['cards']],
                        'key': [_serialize_variation(v) for v in subsets[name]['key']],
                    },
                )
                for name in sorted_subset_names
                if subset_category[name] == category
            ],
        }
        for category in CATEGORY_ORDER
        if any(subset_category[name] == category for name in sorted_subset_names)
    ]

    # Walk cards in the same base-first, then-everything-else-alphabetical
    # order as the subset checklist above, so each team's cards read the
    # same way: base cards first, then inserts/autographs.
    teams = {}
    for name in sorted_subset_names:
        for card in subsets[name]['cards']:
            if card.team_id:
                teams.setdefault(str(card.team), []).append(_serialize_card(card))
    team_list = [(name, teams[name]) for name in sorted(teams)]
    return {
        'categories': categories,
        'subset_count': len(sorted_subset_names),
        'teams': team_list,
        'team_count': len(team_list),
    }


# Escapes "</script>"-breaking characters out of JSON embedded in an HTML
# <script> tag — the same translation Django's own json_script() uses, just
# applied by hand since json_script hardcodes type="application/json" and
# Google's structured-data parser specifically wants "application/ld+json".
_JSON_LD_ESCAPES = {ord('>'): '\\u003e', ord('<'): '\\u003c', ord('&'): '\\u0026'}


def build_set_json_ld(set_obj, set_images, categories):
    """Schema.org structured data for a set's checklist page: a breadcrumb
    trail plus a CollectionPage/ItemList of its subsets, so Google can tell
    this is a checklist rather than guessing from plain text. Deliberately
    no Product markup — there's no price/rating data, and Google treats
    incomplete Product markup as a Search Console error rather than just
    ignoring it. The ItemList covers subsets, not individual cards, so the
    payload stays small even for a 1000+ card set.
    """
    base_url = 'https://mypullsheet.com'
    breadcrumb = {
        '@type': 'BreadcrumbList',
        'itemListElement': [
            {'@type': 'ListItem', 'position': 1, 'name': 'My Pull Sheet', 'item': f'{base_url}/'},
            {
                '@type': 'ListItem', 'position': 2, 'name': set_obj.sport.name,
                'item': f'{base_url}/?sport={set_obj.sport_id}',
            },
            {'@type': 'ListItem', 'position': 3, 'name': set_obj.display_title},
        ],
    }

    set_url = base_url + set_obj.get_absolute_url()
    subset_items = []
    for name, data in (subset for category in categories for subset in category['subsets']):
        count = len(data['cards'])
        subset_items.append({
            '@type': 'ListItem',
            'position': len(subset_items) + 1,
            'name': f'{name} ({count} card{"" if count == 1 else "s"})',
            'url': f'{set_url}#{slugify(name)}',
        })

    collection_page = {
        '@type': 'CollectionPage',
        'name': f'{set_obj.display_title} Checklist',
        'url': set_url,
        'mainEntity': {
            '@type': 'ItemList',
            'numberOfItems': len(subset_items),
            'itemListElement': subset_items,
        },
    }
    if set_obj.description:
        collection_page['description'] = set_obj.description
    if set_images:
        collection_page['image'] = set_images[0].image_url

    data = {'@context': 'https://schema.org', '@graph': [breadcrumb, collection_page]}
    return json.dumps(data, ensure_ascii=False).translate(_JSON_LD_ESCAPES)


def warm_set_categories_cache(set_obj):
    """Recompute a set's categories now and cache them, rather than leaving
    it for whoever visits the page next to pay the cost."""
    data = build_set_categories(set_obj)
    cache.set(set_categories_cache_key(set_obj.pk), data, SET_CATEGORIES_CACHE_TIMEOUT)
    return data


# Same timeout as the categories cache — the two expire together, so an
# HTML cache miss falls back to a (fast) categories cache hit rather than a
# full recompute.
SET_DETAIL_HTML_CACHE_TIMEOUT = SET_CATEGORIES_CACHE_TIMEOUT

# Nothing in the set detail page depends on the visiting user (no auth, no
# CSRF — the one form on it is a plain GET), so the whole rendered page can
# be cached and reused for every visitor.
_request_factory = RequestFactory()


def set_detail_html_cache_key(set_id):
    return f'set_detail_html:{set_id}'


def warm_set_detail_cache(set_obj):
    """Render a set's checklist page now, which (via SetDetailView.get,
    below) caches both the final HTML and — on the way there — the
    computed categories, rather than leaving a visitor to pay for either.
    Used by import_checklist after a real import and by the warm_set_cache
    management command at deploy time (see build.sh).

    Clears both cache entries first: SetDetailView.get serves straight from
    the HTML cache on a hit, so without this a set that was already warm
    (e.g. re-importing into an existing set, or adding overview images)
    would just re-serve its old cached page forever instead of refreshing.
    """
    cache.delete(set_detail_html_cache_key(set_obj.pk))
    cache.delete(set_categories_cache_key(set_obj.pk))
    request = _request_factory.get(f'/sets/{set_obj.pk}/')
    SetDetailView.as_view()(request, pk=set_obj.pk)


class SetDetailView(DetailView):
    model = Set
    template_name = 'cards/set_detail.html'
    context_object_name = 'set'

    def get(self, request, *args, **kwargs):
        cache_key = set_detail_html_cache_key(kwargs['pk'])
        cached_html = cache.get(cache_key)
        if cached_html is not None:
            return HttpResponse(cached_html)
        response = super().get(request, *args, **kwargs)
        response.render()
        cache.set(cache_key, response.content, SET_DETAIL_HTML_CACHE_TIMEOUT)
        return response

    def get_queryset(self):
        return super().get_queryset().select_related('sport', 'manufacturer')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['set_images'] = list(self.object.images.all())
        cached = cache.get(set_categories_cache_key(self.object.pk))
        if cached is None:
            cached = warm_set_categories_cache(self.object)
        context.update(cached)
        context['json_ld'] = build_set_json_ld(self.object, context['set_images'], cached['categories'])
        return context


class CardSearchView(ListView):
    model = Card
    template_name = 'cards/search_results.html'
    context_object_name = 'cards'
    paginate_by = 50
    sport_counts = []
    selected_sport = ''
    selected_rc = False
    selected_auto = False
    selected_relic = False

    def get_queryset(self):
        self.query = self.request.GET.get('q', '').replace('\x00', '').strip()
        if not self.query:
            return Card.objects.none()
        query_unaccented = strip_accents(self.query)
        name_matched = (
            Card.objects
            .select_related('set', 'set__sport', 'set__manufacturer', 'team')
            .prefetch_related('players')
            .filter(players__name_unaccent__icontains=query_unaccented)
        )

        self.selected_rc = self.request.GET.get('rc') == '1'
        self.selected_auto = self.request.GET.get('auto') == '1'
        self.selected_relic = self.request.GET.get('relic') == '1'
        type_filtered = name_matched
        if self.selected_rc:
            type_filtered = type_filtered.filter(is_rookie=True)
        if self.selected_auto:
            type_filtered = type_filtered.filter(is_autograph=True)
        if self.selected_relic:
            type_filtered = type_filtered.filter(is_relic=True)

        # Facet counts reflect the active rookie/auto/relic filters but not
        # the sport filter itself, so each pill shows what selecting it
        # would actually return instead of the unfiltered total.
        self.sport_counts = (
            type_filtered
            .values('set__sport_id', 'set__sport__name')
            .annotate(count=Count('id', distinct=True))
            .order_by('set__sport__name')
        )

        qs = type_filtered.distinct()

        self.selected_sport = self.request.GET.get('sport', '')
        if self.selected_sport.isdigit():
            qs = qs.filter(set__sport_id=self.selected_sport)

        return qs.order_by('set', 'subset', 'sort_key', 'card_number')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['query'] = self.query
        context['sport_counts'] = self.sport_counts
        context['selected_sport'] = self.selected_sport
        context['selected_rc'] = self.selected_rc
        context['selected_auto'] = self.selected_auto
        context['selected_relic'] = self.selected_relic
        filters = self.request.GET.copy()
        filters.pop('page', None)
        context['querystring'] = filters.urlencode()
        # Used to build the sport-pill links: the current filters minus
        # 'sport' itself, so each pill only adds/changes the sport param.
        type_filters = filters.copy()
        type_filters.pop('sport', None)
        context['type_querystring'] = type_filters.urlencode()
        return context


class NewsListView(ListView):
    model = NewsPost
    template_name = 'cards/news_list.html'
    context_object_name = 'posts'
    paginate_by = 20

    def get_queryset(self):
        return (
            NewsPost.objects.filter(is_published=True)
            .select_related('related_set', 'related_set__sport', 'related_set__manufacturer')
        )


class NewsDetailView(DetailView):
    model = NewsPost
    template_name = 'cards/news_detail.html'
    context_object_name = 'post'

    def get_queryset(self):
        return (
            NewsPost.objects.filter(is_published=True)
            .select_related('related_set', 'related_set__sport', 'related_set__manufacturer')
        )
