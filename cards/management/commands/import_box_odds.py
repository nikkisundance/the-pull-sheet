import csv

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from cards.models import BoxHit, BoxType, Manufacturer, Set, Sport


class DryRunRollback(Exception):
    pass


class Command(BaseCommand):
    help = (
        'Bulk-import box odds/hits for an existing set from a CSV file. Expected columns: '
        'box_type (e.g. "Hobby Box"), packs_per_box, cards_per_pack, msrp (optional), '
        'hit_description (e.g. "Autographs"), per_box (optional average, e.g. "2.00"), '
        'odds (optional, e.g. "1:12 packs", used when no per-box average applies).'
    )

    def add_arguments(self, parser):
        parser.add_argument('csv_path', help='Path to the box odds CSV file')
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

                box_types_created, hits_created = self._import(options['csv_path'], set_obj)

                self.stdout.write(self.style.SUCCESS(
                    f'Set: {set_obj}\n'
                    f'Box types created: {box_types_created}\n'
                    f'Hits created: {hits_created}'
                ))

                if dry_run:
                    raise DryRunRollback
        except DryRunRollback:
            self.stdout.write(self.style.WARNING('Dry run — no changes were saved.'))

    def _import(self, csv_path, set_obj):
        box_types_created = 0
        hits_created = 0
        with open(csv_path, newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            required = {'box_type', 'packs_per_box', 'cards_per_pack', 'hit_description'}
            if not required.issubset(set(reader.fieldnames or [])):
                raise CommandError(f'CSV must have columns: {", ".join(sorted(required))}')

            for row in reader:
                box_type_name = row['box_type'].strip()
                hit_description = row['hit_description'].strip()
                if not box_type_name or not hit_description:
                    continue

                msrp = (row.get('msrp') or '').strip()
                box_type, was_created = BoxType.objects.get_or_create(
                    set=set_obj, name=box_type_name,
                    defaults={
                        'packs_per_box': int(row['packs_per_box']),
                        'cards_per_pack': int(row['cards_per_pack']),
                        'msrp': msrp or None,
                    },
                )
                box_types_created += was_created

                per_box = (row.get('per_box') or '').strip()
                _, hit_was_created = BoxHit.objects.get_or_create(
                    box_type=box_type, description=hit_description,
                    defaults={
                        'per_box': per_box or None,
                        'odds': (row.get('odds') or '').strip(),
                    },
                )
                hits_created += hit_was_created

        return box_types_created, hits_created
