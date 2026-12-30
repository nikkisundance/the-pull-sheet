from django.core.management.base import BaseCommand
from django.db import transaction

from cards.models import Set
from cards.views import warm_set_detail_cache


class _DryRunRollback(Exception):
    pass


# Second naming-consistency pass, found by pulling every set's displayed
# title directly from production's sitemap (not the local dev DB, whose pks
# and even some names have drifted from production) and looking for exact
# title collisions. Two kinds of fixes, both pure renames (no deletions,
# unlike the first pass's one-off duplicate removal):
#
#  - Sport-qualifier collisions: two different real products in the same
#    year ended up with the identical displayed title because neither got a
#    sport qualifier (e.g. "2023 Panini Select" was both Baseball and
#    Football). Verified live which sport is which before writing this.
#  - Chrome Sapphire parallel-release naming: these "reissue the year's
#    checklist as an all-chromium parallel" releases were named three
#    different ways across the catalog ("Chrome Sapphire UFC", "Chrome WWE
#    Sapphire", "Chrome Formula 1 Sapphire Edition"). Standardizing on
#    "Chrome <Sport> Sapphire Edition" -- the 2019-20 UEFA Champions League
#    set's own description text already calls it "Chrome Sapphire Edition",
#    confirming that's the real branding, just missing from the Set.name.
FIXES = [
    # Sport-qualifier collisions
    ('Panini', 'Baseball', '2023', 'Select', 'Select Baseball'),
    ('Panini', 'Football', '2023', 'Select', 'Select Football'),
    ('Panini', 'Baseball', '2024', 'Select', 'Select Baseball'),
    ('Panini', 'Football', '2024', 'Select', 'Select Football'),
    ('Panini', 'Soccer', '2023-24', 'Donruss', 'Donruss Soccer'),
    ('Panini', 'Basketball', '2023-24', 'Donruss', 'Donruss Basketball'),
    ('Panini', 'Racing', '2026', 'Immaculate', 'Immaculate NASCAR'),
    ('Panini', 'Football', '2026', 'Immaculate', 'Immaculate Football'),
    ('Topps', 'Football', '2026', 'Stadium Club', 'Stadium Club Football'),
    ('Topps', 'Wrestling', '2026', 'Stadium Club', 'Stadium Club WWE'),
    # Chrome Sapphire naming standardization
    ('Topps', 'MMA', '2026', 'Chrome Sapphire UFC', 'Chrome UFC Sapphire Edition'),
    ('Topps', 'Football', '2025', 'Chrome Sapphire Football', 'Chrome Football Sapphire Edition'),
    ('Topps', 'Baseball', '2026', 'Chrome Sapphire Baseball', 'Chrome Baseball Sapphire Edition'),
    ('Topps', 'Soccer', '2019-20', 'Chrome Sapphire UEFA Champions League', 'Chrome UEFA Champions League Sapphire Edition'),
    ('Topps', 'Soccer', '2025-26', 'Chrome Sapphire UEFA Club Competitions', 'Chrome UEFA Club Competitions Sapphire Edition'),
    ('Topps', 'Wrestling', '2025', 'Chrome WWE Sapphire', 'Chrome WWE Sapphire Edition'),
    ('Topps', 'Wrestling', '2026', 'Chrome WWE Sapphire', 'Chrome WWE Sapphire Edition'),
]


class Command(BaseCommand):
    help = (
        'Second naming-consistency pass: resolve same-year title collisions with sport '
        'qualifiers, and standardize Chrome Sapphire parallel-release naming. Pure renames, '
        'matched by (manufacturer, sport, year, name) so it is safe to run on any environment.'
    )

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='Report what would change without saving')

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        try:
            with transaction.atomic():
                for manufacturer, sport, year, old_name, new_name in FIXES:
                    try:
                        set_obj = Set.objects.select_related('manufacturer', 'sport').get(
                            manufacturer__name=manufacturer, sport__name=sport, year=year, name=old_name,
                        )
                    except Set.DoesNotExist:
                        self.stdout.write(self.style.WARNING(
                            f'[{manufacturer}/{sport}/{year}] no set named {old_name!r}, skipped'
                        ))
                        continue

                    old_title = set_obj.display_title
                    set_obj.name = new_name
                    set_obj.save()
                    self.stdout.write(f'{old_title} -> {set_obj.display_title}')
                    if not dry_run:
                        warm_set_detail_cache(set_obj)

                if dry_run:
                    raise _DryRunRollback
        except _DryRunRollback:
            self.stdout.write(self.style.WARNING('Dry run — no changes were saved.'))
