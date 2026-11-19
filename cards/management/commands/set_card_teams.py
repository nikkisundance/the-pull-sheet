import csv

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from cards.models import Card, Manufacturer, Set, Sport, Team


class DryRunRollback(Exception):
    pass


class Command(BaseCommand):
    help = (
        'Set Card.team for an existing set from an authoritative per-card CSV (e.g. an '
        'official manufacturer checklist), matched exactly by card_number + subset. '
        'Expected columns: card_number, subset, team. Overwrites any existing team, since '
        'this is meant for a source more authoritative than prior best-guess data.'
    )

    def add_arguments(self, parser):
        parser.add_argument('csv_path', help='Path to the card->team CSV file')
        parser.add_argument('--set-name', required=True, help='Set name, e.g. "Chrome Football"')
        parser.add_argument('--sport', required=True, help='Sport name, e.g. "Football"')
        parser.add_argument('--manufacturer', required=True, help='Manufacturer name, e.g. "Topps"')
        parser.add_argument('--year', required=True, help='Year or season, e.g. "2026" or "2024-25"')
        parser.add_argument('--dry-run', action='store_true', help='Report what would be updated without saving')

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        try:
            with transaction.atomic():
                sport = Sport.objects.get(name=options['sport'])
                manufacturer = Manufacturer.objects.get(name=options['manufacturer'])
                set_obj = Set.objects.get(
                    name=options['set_name'], sport=sport, manufacturer=manufacturer, year=options['year'],
                )

                updated, not_found = self._update(options['csv_path'], set_obj, sport)

                self.stdout.write(self.style.SUCCESS(
                    f'Set: {set_obj}\n'
                    f'Cards updated: {updated}\n'
                    f'Not found: {len(not_found)}'
                ))
                for card_number, subset in not_found:
                    self.stdout.write(self.style.WARNING(f'  No match for {card_number} ({subset})'))

                if dry_run:
                    raise DryRunRollback
        except DryRunRollback:
            self.stdout.write(self.style.WARNING('Dry run — no changes were saved.'))

    def _update(self, csv_path, set_obj, sport):
        with open(csv_path, newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            required = {'card_number', 'subset', 'team'}
            if not required.issubset(set(reader.fieldnames or [])):
                raise CommandError(f'CSV must have columns: {", ".join(sorted(required))}')
            rows = list(reader)

        updated = 0
        not_found = []
        for row in rows:
            card_number = row['card_number'].strip()
            subset = row['subset'].strip()
            team_name = row['team'].strip()
            if not card_number or not team_name:
                continue

            team, _ = Team.objects.get_or_create(name=team_name, sport=sport)
            rows_updated = Card.objects.filter(
                set=set_obj, card_number=card_number, subset=subset,
            ).update(team=team)

            if rows_updated:
                updated += rows_updated
            else:
                not_found.append((card_number, subset))

        return updated, not_found
