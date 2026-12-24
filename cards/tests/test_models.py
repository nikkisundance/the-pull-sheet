from django.db import IntegrityError, transaction
from django.test import TestCase

from cards.models import Card, Manufacturer, NewsPost, Player, Set, Sport, sequence_number, strip_accents


class SequenceNumberTests(TestCase):
    def test_uses_trailing_digit_run_not_brand_prefix(self):
        self.assertEqual(sequence_number('90CB-20'), 20)

    def test_simple_dash_number(self):
        self.assertEqual(sequence_number('LL-1'), 1)

    def test_dotted_disambiguator_is_ignored(self):
        # "697.2" is the same checklist number as "697", disambiguated —
        # should sort with 697, not as if it were card 2.
        self.assertEqual(sequence_number('697.2'), 697)

    def test_dotted_suffix_that_is_the_whole_number_is_kept(self):
        # Stripping ".21" from "FAR.21" leaves "FAR" with no digits at all,
        # so the ".21" must be the real number, not a disambiguator.
        self.assertEqual(sequence_number('FAR.21'), 21)

    def test_no_digits_falls_back_to_large_sentinel(self):
        self.assertEqual(sequence_number('NNO'), 999999)


class StripAccentsTests(TestCase):
    def test_strips_diacritics(self):
        self.assertEqual(strip_accents('José Ramírez'), 'Jose Ramirez')

    def test_plain_ascii_is_unchanged(self):
        self.assertEqual(strip_accents('Stephen Curry'), 'Stephen Curry')


class PlayerModelTests(TestCase):
    def test_save_populates_name_unaccent(self):
        sport = Sport.objects.create(name='Soccer')
        player = Player.objects.create(name='Kylian Mbappé', sport=sport)
        self.assertEqual(player.name_unaccent, 'Kylian Mbappe')


class SetModelTests(TestCase):
    def setUp(self):
        self.sport = Sport.objects.create(name='Basketball')

    def test_display_title_avoids_duplicating_manufacturer_prefix(self):
        manufacturer = Manufacturer.objects.create(name='Topps')
        set_obj = Set.objects.create(
            name='Topps Chrome', sport=self.sport, manufacturer=manufacturer, year='2026',
        )
        self.assertEqual(set_obj.display_title, '2026 Topps Chrome')

    def test_display_title_prepends_manufacturer_when_not_already_present(self):
        manufacturer = Manufacturer.objects.create(name='Panini')
        set_obj = Set.objects.create(
            name='Noir', sport=self.sport, manufacturer=manufacturer, year='2024-25',
        )
        self.assertEqual(set_obj.display_title, '2024-25 Panini Noir')

    def test_save_populates_slug_from_display_title(self):
        manufacturer = Manufacturer.objects.create(name='Panini')
        set_obj = Set.objects.create(
            name='Noir', sport=self.sport, manufacturer=manufacturer, year='2024-25',
        )
        self.assertEqual(set_obj.slug, '2024-25-panini-noir')


class CardModelTests(TestCase):
    def setUp(self):
        sport = Sport.objects.create(name='Basketball')
        manufacturer = Manufacturer.objects.create(name='Panini')
        self.set_obj = Set.objects.create(
            name='Noir', sport=sport, manufacturer=manufacturer, year='2024-25',
        )

    def test_save_sets_sort_key_and_slug(self):
        card = Card.objects.create(set=self.set_obj, card_number='90CB-20', subset='Base')
        self.assertEqual(card.sort_key, 20)
        self.assertEqual(card.slug, '2024-25-panini-noir-base-90cb-20')

    def test_same_card_number_allowed_across_different_subsets(self):
        Card.objects.create(set=self.set_obj, card_number='1', subset='Base')
        # Should not raise — uniqueness is (set, subset, card_number), not
        # (set, card_number) alone.
        Card.objects.create(set=self.set_obj, card_number='1', subset='Autographs')
        self.assertEqual(Card.objects.filter(card_number='1').count(), 2)

    def test_duplicate_card_number_within_same_subset_rejected(self):
        Card.objects.create(set=self.set_obj, card_number='1', subset='Base')
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Card.objects.create(set=self.set_obj, card_number='1', subset='Base')


class NewsPostModelTests(TestCase):
    def test_save_populates_slug_from_title(self):
        post = NewsPost.objects.create(title='Topps Returns to the NFL', summary='s', body='b')
        self.assertEqual(post.slug, 'topps-returns-to-the-nfl')

    def test_duplicate_title_gets_a_unique_slug(self):
        first = NewsPost.objects.create(title='New Set Added', summary='s', body='b')
        second = NewsPost.objects.create(title='New Set Added', summary='s', body='b')
        self.assertEqual(first.slug, 'new-set-added')
        self.assertEqual(second.slug, 'new-set-added-2')

    def test_explicit_slug_is_not_overwritten(self):
        post = NewsPost.objects.create(title='Title', slug='custom-slug', summary='s', body='b')
        self.assertEqual(post.slug, 'custom-slug')
