from django.core.management.base import BaseCommand

from cards.models import Card, Manufacturer, Player, Set, Sport, Team, Variation


class Command(BaseCommand):
    help = 'Seeds a small sample checklist for previewing templates.'

    def handle(self, *args, **options):
        football = Sport.objects.get_or_create(name='Football')[0]
        soccer = Sport.objects.get_or_create(name='Soccer')[0]
        topps = Manufacturer.objects.get_or_create(name='Topps')[0]

        chiefs = Team.objects.get_or_create(name='Kansas City Chiefs', sport=football, defaults={'league': 'NFL'})[0]
        real_madrid = Team.objects.get_or_create(name='Real Madrid', sport=soccer, defaults={'league': 'La Liga'})[0]

        mahomes = Player.objects.get_or_create(name='Patrick Mahomes', sport=football)[0]
        worthy = Player.objects.get_or_create(name='Xavier Worthy', sport=football)[0]
        bellingham = Player.objects.get_or_create(name='Jude Bellingham', sport=soccer)[0]

        chrome, _ = Set.objects.get_or_create(
            name='Chrome Football', sport=football, manufacturer=topps, year='2026',
        )
        finest, _ = Set.objects.get_or_create(
            name='Finest UEFA Club Competitions', sport=soccer, manufacturer=topps, year='2024-25',
        )

        card1, _ = Card.objects.get_or_create(
            set=chrome, card_number='1', subset='Base', team=chiefs,
            defaults={'is_rookie': False},
        )
        card1.players.set([mahomes])
        Variation.objects.get_or_create(card=card1, name='Refractor')
        Variation.objects.get_or_create(card=card1, name='Gold Refractor', print_run=50)
        Variation.objects.get_or_create(card=card1, name='Superfractor', print_run=1)

        card2, _ = Card.objects.get_or_create(
            set=chrome, card_number='RC-12', subset='Rookie Autographs', team=chiefs,
            defaults={'is_rookie': True},
        )
        card2.players.set([worthy])
        Variation.objects.get_or_create(card=card2, name='Base Autograph', defaults={'is_autograph': True})
        Variation.objects.get_or_create(card=card2, name='Gold Refractor Autograph', print_run=50, defaults={'is_autograph': True})

        card3, _ = Card.objects.get_or_create(
            set=finest, card_number='15', subset='Base', team=real_madrid,
        )
        card3.players.set([bellingham])
        Variation.objects.get_or_create(card=card3, name='Blue Refractor', print_run=150)

        self.stdout.write(self.style.SUCCESS('Seeded preview data.'))
