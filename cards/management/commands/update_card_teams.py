import csv

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from cards.models import Card, Manufacturer, Set, Sport, Team


class DryRunRollback(Exception):
    pass


class Command(BaseCommand):
    help = (
        'Fill in Card.team for an existing set from a player->team CSV file. Expected '
        'columns: player, team. Only cards with no team set are touched. A card is updated '
        'only when every one of its players maps to the same team; cards with players '
        'mapping to different teams, or with no mapped players, are skipped.'
    )

    def add_arguments(self, parser):
        parser.add_argument('csv_path', help='Path to the player->team CSV file')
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

                updated, no_match, ambiguous = self._update(options['csv_path'], set_obj, sport)

                self.stdout.write(self.style.SUCCESS(
                    f'Set: {set_obj}\n'
                    f'Cards updated: {updated}\n'
                    f'Skipped (no mapped player): {no_match}\n'
                    f'Skipped (ambiguous, multiple teams): {ambiguous}'
                ))

                if dry_run:
                    raise DryRunRollback
        except DryRunRollback:
            self.stdout.write(self.style.WARNING('Dry run — no changes were saved.'))

    def _update(self, csv_path, set_obj, sport):
        with open(csv_path, newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            required = {'player', 'team'}
            if not required.issubset(set(reader.fieldnames or [])):
                raise CommandError(f'CSV must have columns: {", ".join(sorted(required))}')
            player_team = {row['player'].strip(): row['team'].strip() for row in reader if row['player'].strip()}

        updated = 0
        no_match = 0
        ambiguous = 0
        cards = set_obj.cards.filter(team__isnull=True).prefetch_related('players')
        for card in cards:
            mapped_teams = {
                player_team[p.name] for p in card.players.all() if p.name in player_team
            }
            if len(mapped_teams) == 1:
                team, _ = Team.objects.get_or_create(name=mapped_teams.pop(), sport=sport)
                card.team = team
                card.save(update_fields=['team'])
                updated += 1
            elif len(mapped_teams) == 0:
                no_match += 1
            else:
                ambiguous += 1

        return updated, no_match, ambiguous
