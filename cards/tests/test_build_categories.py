from django.test import TestCase

from cards.models import Card, Manufacturer, Player, Set, Sport
from cards.views import build_set_categories, category_for


class CategoryForTests(TestCase):
    def test_base_prefixed_subset_is_base_category(self):
        self.assertEqual(category_for('Base Cards', []), 'Base')

    def test_rookie_prefixed_subset_is_base_category(self):
        self.assertEqual(category_for('Rookie Image Variation', []), 'Base')

    def test_known_base_tier_name_is_base_category_despite_no_prefix(self):
        self.assertEqual(category_for('Mezzanine', []), 'Base')

    def test_base_prefixed_autograph_subset_is_not_base(self):
        # "Base Variation Autographs" is a Base-prefixed name, but it's
        # really an autograph subset and should route accordingly.
        cards = [_FakeCard(is_autograph=True)]
        self.assertEqual(category_for('Base Variation Autographs', cards), 'Autographs')

    def test_subset_with_any_autographed_card_is_autographs(self):
        cards = [_FakeCard(is_autograph=False), _FakeCard(is_autograph=True)]
        self.assertEqual(category_for('Signature Series', cards), 'Autographs')

    def test_subset_with_no_autographs_is_inserts(self):
        cards = [_FakeCard(is_autograph=False)]
        self.assertEqual(category_for('Parallax', cards), 'Inserts')


class _FakeCard:
    def __init__(self, is_autograph):
        self.is_autograph = is_autograph


class BuildSetCategoriesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        sport = Sport.objects.create(name='Basketball')
        manufacturer = Manufacturer.objects.create(name='Panini')
        cls.set_obj = Set.objects.create(
            name='Noir', sport=sport, manufacturer=manufacturer, year='2024-25',
        )
        team_player = Player.objects.create(name='Jalen Johnson', sport=sport)

        cls.base_card = Card.objects.create(set=cls.set_obj, card_number='1', subset='Base')
        cls.base_card.players.add(team_player)

        cls.auto_card = Card.objects.create(
            set=cls.set_obj, card_number='1', subset='Autographs', is_autograph=True,
        )
        cls.auto_card.players.add(team_player)

        cls.insert_card = Card.objects.create(set=cls.set_obj, card_number='1', subset='Parallax')
        cls.insert_card.players.add(team_player)

    def test_groups_subsets_into_expected_categories(self):
        data = build_set_categories(self.set_obj)
        category_names = [c['name'] for c in data['categories']]
        # CATEGORY_ORDER is ['Base', 'Inserts', 'Autographs'] — order matters.
        self.assertEqual(category_names, ['Base', 'Inserts', 'Autographs'])

    def test_subset_count_and_team_grouping(self):
        data = build_set_categories(self.set_obj)
        self.assertEqual(data['subset_count'], 3)
        self.assertEqual(data['team_count'], 0)  # no team set on any fixture card

    def test_each_card_appears_once_in_its_own_subset(self):
        data = build_set_categories(self.set_obj)
        all_cards = [
            card
            for category in data['categories']
            for _, subset_data in category['subsets']
            for card in subset_data['cards']
        ]
        self.assertEqual(len(all_cards), 3)
