import csv

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from cards.models import Card, Manufacturer, Set, Sport


class DryRunRollback(Exception):
    pass


class Command(BaseCommand):
    help = (
        'Bulk-import card image URLs for an existing set from a CSV file. Expected columns: '
        'card_number, subset (optional, default "Base"), image_url. Only matching cards that '
        'already exist are updated; unmatched rows are reported and skipped.'
    )

    def add_arguments(self, parser):
        parser.add_argument('csv_path', help='Path to the card images CSV file')
        parser.add_argument('--set-name', required=True, help='Set name, e.g. "Chrome Football"')
        parser.add_argument('--sport', required=True, help='Sport name, e.g. "Football"')
        parser.add_argument('--manufacturer', required=True, help='Manufacturer name, e.g. "Topps"')
        parser.add_argument('--year', required=True, help='Year or season, e.g. "2026" or "2024-25"')
        parser.add_argument('--dry-run', action='store_true', help='Report what would be imported without saving')

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        try:
            with transaction.atomic():
                sport = Sport.objects.get(name=options['sport'])
                manufacturer = Manufacturer.objects.get(name=options['manufacturer'])
                set_obj = Set.objects.get(
                    name=options['set_name'], sport=sport, manufacturer=manufacturer, year=options['year'],
                )

                updated, not_found = self._import(options['csv_path'], set_obj)

                self.stdout.write(self.style.SUCCESS(
                    f'Set: {set_obj}\n'
                    f'Images set: {updated}\n'
                    f'Not found: {len(not_found)}'
                ))
                for card_number, subset in not_found:
                    self.stdout.write(self.style.WARNING(f'  No match for #{card_number} ({subset})'))

                if dry_run:
                    raise DryRunRollback
        except DryRunRollback:
            self.stdout.write(self.style.WARNING('Dry run — no changes were saved.'))

    def _import(self, csv_path, set_obj):
        updated = 0
        not_found = []
        with open(csv_path, newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            required = {'card_number', 'image_url'}
            if not required.issubset(set(reader.fieldnames or [])):
                raise CommandError(f'CSV must have columns: {", ".join(sorted(required))}')

            for row in reader:
                card_number = row['card_number'].strip()
                image_url = row['image_url'].strip()
                if not card_number or not image_url:
                    continue
                subset = (row.get('subset') or '').strip() or 'Base'

                rows_updated = Card.objects.filter(
                    set=set_obj, card_number=card_number, subset=subset,
                ).update(image_url=image_url)

                if rows_updated:
                    updated += rows_updated
                else:
                    not_found.append((card_number, subset))

        return updated, not_found
