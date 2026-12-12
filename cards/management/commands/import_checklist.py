import csv

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from cards.models import Card, Manufacturer, Player, Set, Sport, Team, Variation
from cards.views import warm_set_detail_cache


class DryRunRollback(Exception):
    pass


def parse_bool(value):
    return str(value).strip().lower() in ('1', 'true', 'yes', 'y')


def split_names(value):
    return [name.strip() for name in value.split(';') if name.strip()]


class Command(BaseCommand):
    help = (
        'Bulk-import a set checklist from a CSV file. Expected columns: '
        'card_number, subset (optional, default "Base"), players (optional, ";"-separated), '
        'team (optional), is_rookie (optional), is_autograph (optional), is_relic (optional), '
        'notes (optional), sport (optional — overrides --sport for this card\'s players/team, '
        'for multi-sport sets like Goodwin Champions), print_run (optional — for a card whose '
        'own numbered print run varies card-by-card within its subset, e.g. a low-numbered '
        'autograph/relic insert; creates a "Base" Variation for that card. Use --parallels '
        'instead for a print run shared by every card in a subset). '
        'Use --parallels for a second CSV that applies a shared parallel list to every card '
        'in a subset, with columns: subset (blank = every subset in the set), name, '
        'print_run (optional), is_autograph (optional), is_relic (optional), '
        'odds_hobby, odds_value, odds_hanger, odds_fanatics, odds_mega (all optional — '
        'raw odds strings like "1:42", from the manufacturer\'s official odds sheet).'
    )

    def add_arguments(self, parser):
        parser.add_argument('csv_path', help='Path to the cards CSV file')
        parser.add_argument('--set-name', required=True, help='Set name, e.g. "Chrome Football"')
        parser.add_argument('--sport', required=True, help='Sport name, e.g. "Football"')
        parser.add_argument('--manufacturer', required=True, help='Manufacturer name, e.g. "Topps"')
        parser.add_argument('--year', required=True, help='Year or season, e.g. "2026" or "2024-25"')
        parser.add_argument('--parallels', help='Optional path to a parallels CSV applied per-subset')
        parser.add_argument('--dry-run', action='store_true', help='Report what would be imported without saving')

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        try:
            with transaction.atomic():
                sport, _ = Sport.objects.get_or_create(name=options['sport'])
                manufacturer, _ = Manufacturer.objects.get_or_create(name=options['manufacturer'])
                set_obj, _ = Set.objects.get_or_create(
                    name=options['set_name'], sport=sport, manufacturer=manufacturer, year=options['year'],
                )

                cards_created, cards_updated, variations_created, variations_updated = self._import_cards(
                    options['csv_path'], set_obj, sport,
                )

                if options['parallels']:
                    parallel_variations_created, parallel_variations_updated = self._import_parallels(
                        options['parallels'], set_obj,
                    )
                    variations_created += parallel_variations_created
                    variations_updated += parallel_variations_updated

                self.stdout.write(self.style.SUCCESS(
                    f'Set: {set_obj}\n'
                    f'Cards created: {cards_created}, updated: {cards_updated}\n'
                    f'Variations created: {variations_created}, updated: {variations_updated}'
                ))

                if dry_run:
                    raise DryRunRollback
        except DryRunRollback:
            self.stdout.write(self.style.WARNING('Dry run — no changes were saved.'))
            return

        # A set's checklist page caches its fully-rendered HTML (see
        # cards/views.py); re-render and re-cache it now for just this set
        # so the next real visitor isn't the one stuck waiting on a cold
        # cache.
        warm_set_detail_cache(set_obj)

    def _import_cards(self, csv_path, set_obj, sport):
        created = 0
        updated = 0
        variations_created = 0
        variations_updated = 0
        with open(csv_path, newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            if 'card_number' not in (reader.fieldnames or []):
                raise CommandError('CSV must have a "card_number" column')

            for row in reader:
                card_number = row['card_number'].strip()
                if not card_number:
                    continue
                subset = (row.get('subset') or '').strip() or 'Base'

                row_sport_name = (row.get('sport') or '').strip()
                card_sport = sport
                if row_sport_name:
                    card_sport, _ = Sport.objects.get_or_create(name=row_sport_name)

                team = None
                team_name = (row.get('team') or '').strip()
                if team_name:
                    team, _ = Team.objects.get_or_create(name=team_name, sport=card_sport)

                card, was_created = Card.objects.update_or_create(
                    set=set_obj, card_number=card_number, subset=subset,
                    defaults={
                        'team': team,
                        'is_rookie': parse_bool(row.get('is_rookie', '')),
                        'is_autograph': parse_bool(row.get('is_autograph', '')),
                        'is_relic': parse_bool(row.get('is_relic', '')),
                        'notes': (row.get('notes') or '').strip(),
                    },
                )
                created += was_created
                updated += not was_created

                player_names = split_names(row.get('players', ''))
                if player_names:
                    players = [
                        Player.objects.get_or_create(name=name, sport=card_sport)[0]
                        for name in player_names
                    ]
                    card.players.set(players)

                print_run = (row.get('print_run') or '').strip()
                if print_run.isdigit():
                    _, variation_created = Variation.objects.update_or_create(
                        card=card, name='Base',
                        defaults={
                            'print_run': int(print_run),
                            'is_autograph': card.is_autograph,
                            'is_relic': card.is_relic,
                        },
                    )
                    variations_created += variation_created
                    variations_updated += not variation_created

        return created, updated, variations_created, variations_updated

    def _import_parallels(self, parallels_path, set_obj):
        created = 0
        updated = 0
        with open(parallels_path, newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            if 'name' not in (reader.fieldnames or []):
                raise CommandError('Parallels CSV must have a "name" column')

            for row in reader:
                name = row['name'].strip()
                if not name:
                    continue
                subset = (row.get('subset') or '').strip()
                print_run = (row.get('print_run') or '').strip()

                cards = set_obj.cards.all()
                if subset:
                    cards = cards.filter(subset=subset)

                for card in cards:
                    _, was_created = Variation.objects.update_or_create(
                        card=card, name=name,
                        defaults={
                            'print_run': int(print_run) if print_run.isdigit() else None,
                            'is_autograph': parse_bool(row.get('is_autograph', '')),
                            'is_relic': parse_bool(row.get('is_relic', '')),
                            'odds_hobby': (row.get('odds_hobby') or '').strip(),
                            'odds_value': (row.get('odds_value') or '').strip(),
                            'odds_hanger': (row.get('odds_hanger') or '').strip(),
                            'odds_fanatics': (row.get('odds_fanatics') or '').strip(),
                            'odds_mega': (row.get('odds_mega') or '').strip(),
                        },
                    )
                    created += was_created
                    updated += not was_created

        return created, updated
