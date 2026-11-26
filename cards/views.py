import unicodedata

from django.db.models import Count, Func, Prefetch, Q
from django.views.generic import DetailView, ListView

from .models import Card, Manufacturer, Set, SetImage, Sport


class Unaccent(Func):
    """Postgres unaccent() — lets search match regardless of whether either
    side has diacritics, e.g. "Jose Ramirez" finding "José Ramírez"."""
    function = 'unaccent'


def strip_accents(value):
    return ''.join(c for c in unicodedata.normalize('NFD', value) if unicodedata.category(c) != 'Mn')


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
        year = self.request.GET.get('year', '').replace('\x00', '') or None
        if sport and sport.isdigit():
            qs = qs.filter(sport_id=sport)
        if manufacturer and manufacturer.isdigit():
            qs = qs.filter(manufacturer_id=manufacturer)
        if year:
            qs = qs.filter(year__icontains=year)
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
        context['selected_year'] = self.request.GET.get('year', '')
        filters = self.request.GET.copy()
        filters.pop('page', None)
        context['querystring'] = filters.urlencode()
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


def category_for(subset, cards):
    if subset.startswith(BASE_PREFIXES) and 'Autograph' not in subset:
        return 'Base'
    # A subset can genuinely mix signed and unsigned cards under one name
    # (e.g. a relic insert where only some players also signed) — file the
    # whole subset as Autographs if any of its cards are, rather than going
    # by whichever card happens to be encountered first.
    return 'Autographs' if any(c.is_autograph for c in cards) else 'Inserts'


class SetDetailView(DetailView):
    model = Set
    template_name = 'cards/set_detail.html'
    context_object_name = 'set'

    def get_queryset(self):
        return super().get_queryset().select_related('sport', 'manufacturer')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['set_images'] = self.object.images.all()
        cards = (
            self.object.cards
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
            if name in ('Base', 'Base Cards'):
                return 0
            if name.startswith(BASE_PREFIXES):
                return 1
            return 2

        sorted_subset_names = sorted(subsets, key=lambda name: (subset_rank(name), name))
        context['categories'] = [
            {
                'name': category,
                'subsets': [
                    (name, subsets[name])
                    for name in sorted_subset_names
                    if subset_category[name] == category
                ],
            }
            for category in CATEGORY_ORDER
            if any(subset_category[name] == category for name in sorted_subset_names)
        ]
        context['subset_count'] = len(sorted_subset_names)
        return context


class CardSearchView(ListView):
    model = Card
    template_name = 'cards/search_results.html'
    context_object_name = 'cards'
    paginate_by = 50

    def get_queryset(self):
        self.query = self.request.GET.get('q', '').replace('\x00', '').strip()
        if not self.query:
            return Card.objects.none()
        query_unaccented = strip_accents(self.query)
        return (
            Card.objects
            .select_related('set', 'set__sport', 'set__manufacturer', 'team')
            .prefetch_related('players')
            .annotate(
                player_unaccented=Unaccent('players__name'),
                team_unaccented=Unaccent('team__name'),
                set_unaccented=Unaccent('set__name'),
                subset_unaccented=Unaccent('subset'),
            )
            .filter(
                Q(player_unaccented__icontains=query_unaccented)
                | Q(card_number__icontains=self.query)
                | Q(subset_unaccented__icontains=query_unaccented)
                | Q(team_unaccented__icontains=query_unaccented)
                | Q(set_unaccented__icontains=query_unaccented)
            )
            .distinct()
            .order_by('set', 'subset', 'sort_key', 'card_number')
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['query'] = self.query
        return context


class CardDetailView(DetailView):
    model = Card
    template_name = 'cards/card_detail.html'
    context_object_name = 'card'

    def get_queryset(self):
        return (
            super().get_queryset()
            .select_related('set', 'team')
            .prefetch_related('players', 'variations')
        )
