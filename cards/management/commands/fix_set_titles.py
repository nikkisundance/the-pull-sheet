from django.core.management.base import BaseCommand
from django.db import transaction

from cards.models import Set
from cards.views import warm_set_detail_cache


class _DryRunRollback(Exception):
    pass


# pk -> corrected Set.name. Each was confirmed against that set's own
# description, which already names the qualifier (league/event/sport)
# missing from the displayed title — e.g. pk 489 displayed as "2025 Panini
# Absolute" while its own description reads "2025 Panini Absolute K League
# Soccer brings Panini's Absolute brand to South Korea's K League...".
# The three "Chrome Sapphire" pairs (414/418, 411/412/415) were previously
# indistinguishable from each other in listings/search despite being
# different sports.
FIXES = {
    489: 'Absolute K League',
    493: 'National Treasures NASCAR',
    494: 'Turn Four NASCAR',
    480: 'Donruss Road to Qatar',
    414: 'Chrome Sapphire Football',
    418: 'Chrome Tennis Sapphire Edition',
    415: 'Chrome Sapphire UFC',
    411: 'Chrome Sapphire Baseball',
    412: 'Chrome Tennis Sapphire Edition',
}


class Command(BaseCommand):
    help = (
        'One-off fix for checklist titles missing a qualifier that each set\'s own '
        'description already states explicitly (see FIXES above). Updates Set.name '
        '(which regenerates slug and display_title) and rewarms that set\'s caches '
        'so the fix is visible immediately, without waiting for the next deploy.'
    )

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='Report what would change without saving')

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        try:
            with transaction.atomic():
                for pk, new_name in FIXES.items():
                    try:
                        set_obj = Set.objects.select_related('manufacturer').get(pk=pk)
                    except Set.DoesNotExist:
                        self.stdout.write(self.style.WARNING(f'[{pk}] no such set, skipped'))
                        continue

                    old_title = set_obj.display_title
                    if set_obj.name == new_name:
                        self.stdout.write(f'[{pk}] already correct: {old_title}')
                        continue

                    set_obj.name = new_name
                    set_obj.save()
                    self.stdout.write(f'[{pk}] {old_title} -> {set_obj.display_title}')
                    if not dry_run:
                        warm_set_detail_cache(set_obj)

                if dry_run:
                    raise _DryRunRollback
        except _DryRunRollback:
            self.stdout.write(self.style.WARNING('Dry run — no changes were saved.'))
