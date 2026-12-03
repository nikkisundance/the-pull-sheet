import csv

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from cards.models import Manufacturer, Set, SetImage, Sport
from cards.views import warm_set_detail_cache


class DryRunRollback(Exception):
    pass


class Command(BaseCommand):
    help = (
        'Set the overview description and hero images for an existing set. '
        'Images CSV expected columns: image_url, caption (optional), order (optional, '
        'defaults to row order). Replaces any existing images for the set.'
    )

    def add_arguments(self, parser):
        parser.add_argument('images_csv', help='Path to the hero images CSV file')
        parser.add_argument('--set-name', required=True, help='Set name, e.g. "Chrome Football"')
        parser.add_argument('--sport', required=True, help='Sport name, e.g. "Football"')
        parser.add_argument('--manufacturer', required=True, help='Manufacturer name, e.g. "Topps"')
        parser.add_argument('--year', required=True, help='Year or season, e.g. "2026" or "2024-25"')
        parser.add_argument('--description-file', help='Optional path to a text file with the overview description')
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

                if options['description_file']:
                    with open(options['description_file'], encoding='utf-8') as f:
                        set_obj.description = f.read().strip()
                        set_obj.save()

                images_created = self._import_images(options['images_csv'], set_obj)

                self.stdout.write(self.style.SUCCESS(
                    f'Set: {set_obj}\n'
                    f'Images set: {images_created}'
                ))

                if dry_run:
                    raise DryRunRollback
        except DryRunRollback:
            self.stdout.write(self.style.WARNING('Dry run — no changes were saved.'))
            return

        # The set detail page caches its fully-rendered HTML (see
        # cards/views.py); re-render and re-cache it now so a visitor isn't
        # stuck seeing the pre-overview version for up to 24h.
        warm_set_detail_cache(set_obj)

    def _import_images(self, csv_path, set_obj):
        with open(csv_path, newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            if 'image_url' not in (reader.fieldnames or []):
                raise CommandError('Images CSV must have an "image_url" column')
            rows = list(reader)

        set_obj.images.all().delete()
        created = 0
        for i, row in enumerate(rows):
            image_url = row['image_url'].strip()
            if not image_url:
                continue
            order = (row.get('order') or '').strip()
            SetImage.objects.create(
                set=set_obj,
                image_url=image_url,
                caption=(row.get('caption') or '').strip(),
                order=int(order) if order.isdigit() else i,
            )
            created += 1

        return created
