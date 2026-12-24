from django.test import TestCase, override_settings
from django.urls import reverse

from cards.models import Card, Manufacturer, NewsPost, Player, Set, Sport

LOCMEM_CACHE = {
    'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'},
}


class CardSearchViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.basketball = Sport.objects.create(name='Basketball')
        cls.football = Sport.objects.create(name='Football')
        manufacturer = Manufacturer.objects.create(name='Panini')

        basketball_set = Set.objects.create(
            name='Noir', sport=cls.basketball, manufacturer=manufacturer, year='2024-25',
        )
        football_set = Set.objects.create(
            name='Prizm', sport=cls.football, manufacturer=manufacturer, year='2024',
        )

        jalen = Player.objects.create(name='Jalen Johnson', sport=cls.basketball)
        magic = Player.objects.create(name='Magic Johnson', sport=cls.basketball)
        bob = Player.objects.create(name='Bob Johnson', sport=cls.football)
        jose = Player.objects.create(name='José Ramírez', sport=cls.basketball)

        cls.rookie_card = Card.objects.create(
            set=basketball_set, card_number='1', subset='Base', is_rookie=True,
        )
        cls.rookie_card.players.add(jalen)

        cls.auto_card = Card.objects.create(
            set=basketball_set, card_number='2', subset='Autographs', is_autograph=True,
        )
        cls.auto_card.players.add(magic)

        cls.football_card = Card.objects.create(
            set=football_set, card_number='10', subset='Base',
        )
        cls.football_card.players.add(bob)

        cls.accented_card = Card.objects.create(
            set=basketball_set, card_number='3', subset='Base',
        )
        cls.accented_card.players.add(jose)

    def test_no_query_does_not_error(self):
        # Regression test: get_context_data used to read self.sport_counts
        # etc. before get_queryset ever set them, which only happens on the
        # early-return path for an empty query — a real 500 caught by hand.
        response = self.client.get(reverse('cards:search'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context['cards']), [])
        self.assertEqual(list(response.context['sport_counts']), [])

    def test_query_matches_across_sets_and_sports(self):
        response = self.client.get(reverse('cards:search'), {'q': 'Johnson'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['paginator'].count, 3)

    def test_sport_facet_counts_reflect_query(self):
        response = self.client.get(reverse('cards:search'), {'q': 'Johnson'})
        counts = {row['set__sport_id']: row['count'] for row in response.context['sport_counts']}
        self.assertEqual(counts[self.basketball.id], 2)
        self.assertEqual(counts[self.football.id], 1)

    def test_sport_filter_narrows_results(self):
        response = self.client.get(
            reverse('cards:search'), {'q': 'Johnson', 'sport': self.football.id},
        )
        cards = list(response.context['cards'])
        self.assertEqual(cards, [self.football_card])

    def test_rookie_facet_filters_to_rookie_cards_only(self):
        response = self.client.get(reverse('cards:search'), {'q': 'Johnson', 'rc': '1'})
        self.assertEqual(list(response.context['cards']), [self.rookie_card])

    def test_autograph_facet_filters_to_autograph_cards_only(self):
        response = self.client.get(reverse('cards:search'), {'q': 'Johnson', 'auto': '1'})
        self.assertEqual(list(response.context['cards']), [self.auto_card])

    def test_sport_and_type_facets_combine(self):
        response = self.client.get(
            reverse('cards:search'),
            {'q': 'Johnson', 'sport': self.basketball.id, 'auto': '1'},
        )
        self.assertEqual(list(response.context['cards']), [self.auto_card])

    def test_accented_player_name_matches_unaccented_query(self):
        response = self.client.get(reverse('cards:search'), {'q': 'Ramirez'})
        self.assertEqual(list(response.context['cards']), [self.accented_card])

    def test_querystring_excludes_page_type_querystring_excludes_sport(self):
        response = self.client.get(
            reverse('cards:search'), {'q': 'Johnson', 'sport': self.basketball.id, 'rc': '1'},
        )
        self.assertNotIn('page', response.context['querystring'])
        self.assertIn('rc=1', response.context['querystring'])
        self.assertIn('sport=', response.context['querystring'])
        self.assertNotIn('sport=', response.context['type_querystring'])
        self.assertIn('rc=1', response.context['type_querystring'])


class SetListViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.basketball = Sport.objects.create(name='Basketball')
        football = Sport.objects.create(name='Football')
        cls.panini = Manufacturer.objects.create(name='Panini')
        topps = Manufacturer.objects.create(name='Topps')

        cls.noir = Set.objects.create(
            name='Noir', sport=cls.basketball, manufacturer=cls.panini, year='2024-25',
        )
        cls.chrome = Set.objects.create(
            name='Chrome', sport=football, manufacturer=topps, year='2026',
        )

    def test_filters_by_sport(self):
        response = self.client.get(reverse('cards:set_list'), {'sport': self.basketball.id})
        self.assertEqual(list(response.context['sets']), [self.noir])

    def test_filters_by_manufacturer(self):
        response = self.client.get(reverse('cards:set_list'), {'manufacturer': self.panini.id})
        self.assertEqual(list(response.context['sets']), [self.noir])

    def test_filters_by_set_name_and_year_words(self):
        response = self.client.get(reverse('cards:set_list'), {'set_q': 'Chrome 2026'})
        self.assertEqual(list(response.context['sets']), [self.chrome])

    def test_set_q_word_must_match_every_set(self):
        # "Chrome 2024" — the year doesn't match the Chrome set, so it
        # shouldn't show up even though "Chrome" alone would match it.
        response = self.client.get(reverse('cards:set_list'), {'set_q': 'Chrome 2024'})
        self.assertEqual(list(response.context['sets']), [])


@override_settings(CACHES=LOCMEM_CACHE)
class SetDetailViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        sport = Sport.objects.create(name='Basketball')
        manufacturer = Manufacturer.objects.create(name='Panini')
        cls.set_obj = Set.objects.create(
            name='Noir', sport=sport, manufacturer=manufacturer, year='2024-25',
        )
        card = Card.objects.create(set=cls.set_obj, card_number='1', subset='Base')
        player = Player.objects.create(name='Jalen Johnson', sport=sport)
        card.players.add(player)

    def test_returns_200_with_categories_context(self):
        response = self.client.get(self.set_obj.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['subset_count'], 1)
        self.assertEqual(len(response.context['categories']), 1)

    def test_legacy_numeric_url_redirects_permanently(self):
        response = self.client.get(
            reverse('cards:set_detail_legacy', args=[self.set_obj.pk]),
        )
        self.assertRedirects(
            response, self.set_obj.get_absolute_url(),
            status_code=301, fetch_redirect_response=False,
        )

    def test_second_request_is_served_from_cache(self):
        first = self.client.get(self.set_obj.get_absolute_url())
        # A card added after the first request shouldn't appear in the
        # cached HTML until the cache is explicitly warmed again.
        extra_player = Player.objects.create(name='Extra Player', sport=self.set_obj.sport)
        extra_card = Card.objects.create(set=self.set_obj, card_number='2', subset='Base')
        extra_card.players.add(extra_player)

        second = self.client.get(self.set_obj.get_absolute_url())
        self.assertEqual(first.content, second.content)
        self.assertNotIn(b'Extra Player', second.content)


class NewsViewTests(TestCase):
    def test_list_shows_only_published_posts(self):
        NewsPost.objects.create(title='Live Post', summary='s', body='b', is_published=True)
        NewsPost.objects.create(title='Draft Post', summary='s', body='b', is_published=False)
        response = self.client.get(reverse('cards:news_list'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Live Post')
        self.assertNotContains(response, 'Draft Post')

    def test_detail_renders_for_published_post(self):
        post = NewsPost.objects.create(title='Live Post', summary='Summary text', body='Body text', is_published=True)
        response = self.client.get(post.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Body text')

    def test_detail_404s_for_unpublished_post(self):
        post = NewsPost.objects.create(title='Draft Post', summary='s', body='b', is_published=False)
        response = self.client.get(post.get_absolute_url())
        self.assertEqual(response.status_code, 404)
