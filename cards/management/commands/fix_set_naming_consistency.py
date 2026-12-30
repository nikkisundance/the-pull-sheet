from django.core.management.base import BaseCommand
from django.db import transaction

from cards.models import Set
from cards.views import warm_set_detail_cache


class _DryRunRollback(Exception):
    pass


# One-off naming-consistency pass across the whole checklist catalog: each
# tuple is (manufacturer, sport, year, current name, corrected name). Found
# by grouping every Set by (manufacturer, sport, year) and comparing against
# that same brand's name in other years — matched by name rather than pk so
# this runs safely against both the local dev DB and production (their pks
# differ, but the (manufacturer, sport, year, name) tuples don't).
#
# Two kinds of fixes:
#  - Same brand, different years, inconsistent name text (e.g. "Prizm" one
#    year, "Prizm Football" every other year) — pick whichever text the
#    other years of that brand already use.
#  - Missing sport/league qualifier with no other-year precedent to match,
#    following fix_set_titles.py's established precedent of adding a
#    qualifier rather than stripping one (e.g. "Absolute" -> "Absolute K
#    League").
FIXES = [
    ('Panini', 'Basketball', '2024-25', 'Prizm', 'Prizm Basketball'),
    ('Panini', 'Football', '2026', 'Prizm', 'Prizm Football'),
    ('Panini', 'Soccer', '2019-20', 'Prizm English Premier League Soccer', 'Prizm Premier League'),
    ('Panini', 'Soccer', '2018', 'Prizm World Cup', 'Prizm FIFA World Cup'),
    ('Upper Deck', 'Hockey', '2025-26', 'Artifacts Hockey', 'Artifacts'),
    ('Upper Deck', 'Hockey', '2025-26', 'Black Diamond Hockey', 'Black Diamond'),
    ('Upper Deck', 'Hockey', '2025-26', 'Series 1 Hockey', 'Series 1'),
    ('Topps', 'Tennis', '2026', 'Chrome Tennis', 'Topps Chrome Tennis'),
    ('Topps', 'Wrestling', '2026', 'Chrome', 'Chrome WWE'),
    ('Topps', 'Wrestling', '2025', 'WWE Exalted', 'Exalted WWE'),
    ('Topps', 'Football', '2025', 'Topps Chrome', 'Chrome Football'),
    ('Topps', 'Football', '2026', 'Bowman Best University', 'Bowman University Best'),
    ('Topps', 'Soccer', '2019-20', 'UEFA Champions League Chrome Sapphire', 'Chrome Sapphire UEFA Champions League'),
    ('Topps', 'Soccer', '2020-21', 'UEFA Champions League Stadium Club Chrome', 'Stadium Club Chrome UEFA Champions League'),
    ('Topps', 'Soccer', '2025-26', 'Topps Chrome UEFA Club Competitions', 'Chrome UEFA Club Competitions'),
    ('Topps', 'Soccer', '2025-26', 'Pristine EPL', 'Pristine Premier League'),
    ('Topps', 'Soccer', '2025-26', 'Stadium Club Chrome UCL', 'Stadium Club Chrome UEFA Champions League'),
    ('Panini', 'Basketball', '2024-25', 'Hoops', 'NBA Hoops'),
    ('Panini', 'Football', '2025', 'Certified', 'Certified Football'),
    ('Panini', 'Football', '2023', 'Donruss', 'Donruss Football'),
    ('Panini', 'Football', '2026', 'Donruss', 'Donruss Football'),
    ('Panini', 'Football', '2025', 'Donruss Elite', 'Donruss Elite Football'),
    ('Panini', 'Soccer', '2022-23', 'Chronicles', 'Chronicles Soccer'),
    ('Topps', 'Basketball', '2026-27', 'Basketball', 'Topps Basketball'),
    ('Upper Deck', 'Golf', '2024', 'Golf', 'Upper Deck Golf'),
    ('Upper Deck', 'Golf', '2026', 'Golf', 'Upper Deck Golf'),
    ('Topps', 'Basketball', '1996-97', 'Topps Chrome Basketball', 'Chrome Basketball'),
    ('Topps', 'Basketball', '1992-93', 'Topps Stadium Club Basketball', 'Stadium Club'),
    ('Topps', 'Basketball', '1993-94', 'Topps Finest Basketball', 'Finest Basketball'),
    ('Topps', 'Baseball', '1993', 'Topps Finest', 'Finest'),
    # 2026 Topps Royalty Tennis was imported twice under different
    # --set-name values ("Royalty" and "Topps Royalty Tennis"), producing
    # two Set rows with identical 1,047-card checklists. "Royalty" has the
    # more complete overview (8 images vs. 7, polished description vs. a
    # draft-style one with internal sourcing notes), so it's the one kept
    # and renamed here; its duplicate is deleted below in handle().
    ('Topps', 'Tennis', '2026', 'Royalty', 'Royalty Tennis'),
]

# (manufacturer, sport, year, name) of the duplicate Set to delete outright,
# once FIXES above has renamed the one being kept.
DUPLICATE_TO_DELETE = ('Topps', 'Tennis', '2026', 'Topps Royalty Tennis')


class Command(BaseCommand):
    help = (
        'One-off pass to make checklist titles consistent across years for the same '
        'brand (see FIXES above), plus removing one duplicate Set. Updates Set.name '
        '(which regenerates slug and display_title) and rewarms that set\'s caches so '
        'the fix is visible immediately, without waiting for the next deploy.'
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

                manufacturer, sport, year, name = DUPLICATE_TO_DELETE
                try:
                    dupe = Set.objects.get(manufacturer__name=manufacturer, sport__name=sport, year=year, name=name)
                except Set.DoesNotExist:
                    self.stdout.write(self.style.WARNING(
                        f'[{manufacturer}/{sport}/{year}] no duplicate named {name!r}, skipped'
                    ))
                else:
                    self.stdout.write(f'Deleting duplicate: {dupe.display_title} ({dupe.cards.count()} cards)')
                    dupe.delete()

                if dry_run:
                    raise _DryRunRollback
        except _DryRunRollback:
            self.stdout.write(self.style.WARNING('Dry run — no changes were saved.'))
