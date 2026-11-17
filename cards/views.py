from django.db.models import Count
from django.views.generic import DetailView, ListView

from .models import Card, Manufacturer, Set, Sport


class SetListView(ListView):
    model = Set
    template_name = 'cards/set_list.html'
    context_object_name = 'sets'
    paginate_by = 50

    def get_queryset(self):
        qs = (
            super().get_queryset()
            .select_related('sport', 'manufacturer')
            .annotate(card_count=Count('cards'))
            .order_by('-year', 'name')
        )
        sport = self.request.GET.get('sport')
        manufacturer = self.request.GET.get('manufacturer')
        year = self.request.GET.get('year')
        if sport:
            qs = qs.filter(sport_id=sport)
        if manufacturer:
            qs = qs.filter(manufacturer_id=manufacturer)
        if year:
            qs = qs.filter(year=year)
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['sports'] = Sport.objects.all()
        context['manufacturers'] = Manufacturer.objects.all()
        context['selected_sport'] = self.request.GET.get('sport', '')
        context['selected_manufacturer'] = self.request.GET.get('manufacturer', '')
        context['selected_year'] = self.request.GET.get('year', '')
        filters = self.request.GET.copy()
        filters.pop('page', None)
        context['querystring'] = filters.urlencode()
        return context


class SetDetailView(DetailView):
    model = Set
    template_name = 'cards/set_detail.html'
    context_object_name = 'set'

    def get_queryset(self):
        return super().get_queryset().select_related('sport', 'manufacturer')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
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
        context['subsets'] = dict(
            sorted(subsets.items(), key=lambda item: (item[0] != 'Base', item[0]))
        )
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
