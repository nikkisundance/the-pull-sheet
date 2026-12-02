import time

from django.core.management.base import BaseCommand

from cards.models import Set
from cards.views import warm_set_categories_cache


class Command(BaseCommand):
    help = (
        'Recompute and cache every set\'s checklist page categories. Run at '
        'deploy time (see build.sh) so the new code goes live with a warm '
        'cache instead of making the first visitor to each set page pay '
        'for a cold one.'
    )

    def handle(self, *args, **options):
        started = time.monotonic()
        sets = list(Set.objects.all())
        for i, set_obj in enumerate(sets, start=1):
            warm_set_categories_cache(set_obj)
            self.stdout.write(f'[{i}/{len(sets)}] warmed {set_obj}')
        elapsed = time.monotonic() - started
        self.stdout.write(self.style.SUCCESS(
            f'Warmed {len(sets)} sets in {elapsed:.1f}s'
        ))
