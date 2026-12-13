import itertools
from collections import defaultdict

from django.core.management.base import BaseCommand

from cards.models import Set, Variation


class Command(BaseCommand):
    help = (
        'Scan every set for the kinds of data problems that are easy to '
        'introduce with a bad import command but hard to notice without '
        'visiting every set page by hand: suspicious/self-duplicating set '
        'names, likely duplicate sets, empty sets, and parallels that are '
        'numbered on some cards but blank on others despite sharing a name. '
        'Report-only by default; pass --fix-print-runs to repair the last '
        'category (safe, since the correct value already exists elsewhere '
        'in the same set).'
    )

    def add_arguments(self, parser):
        parser.add_argument('--set', type=int, help='Limit the audit to one set, by pk')
        parser.add_argument('--fix-print-runs', action='store_true', help=(
            'Fill in blank print runs for a (set, parallel name) pair that '
            'has a known, consistent non-blank print run elsewhere in the '
            'same set.'
        ))

    def handle(self, *args, **options):
        queryset = Set.objects.select_related('sport', 'manufacturer')
        if options['set']:
            queryset = queryset.filter(pk=options['set'])
        sets = list(queryset)

        self.audit_suspicious_names(sets)
        self.audit_duplicate_sets(sets)
        self.audit_renamed_duplicates(sets)
        self.audit_empty_sets(sets)
        self.audit_print_run_gaps(sets, fix=options['fix_print_runs'])

    def audit_suspicious_names(self, sets):
        self.stdout.write(self.style.MIGRATE_HEADING('Suspicious set names'))
        found = False
        for s in sets:
            problems = []
            if s.year and s.year in s.name:
                problems.append(f'name contains its own year ("{s.year}")')
            manufacturer_name = s.manufacturer.name.lower()
            if s.name.lower().count(manufacturer_name) > 1:
                problems.append(f'manufacturer name ("{s.manufacturer}") appears more than once')
            if problems:
                found = True
                self.stdout.write(
                    f'  [{s.pk}] {s.display_title} — name field is {s.name!r}: {"; ".join(problems)}'
                )
        if not found:
            self.stdout.write('  none found')
        self.stdout.write('')

    # Below this, an identical card count between two unrelated sets in the
    # same sport/manufacturer/year is too common (round, small checklist
    # sizes) to mean anything on its own.
    DUPLICATE_CARD_COUNT_FLOOR = 30

    def audit_duplicate_sets(self, sets):
        # Scoped to an *exact* card-count match, not name similarity —
        # related products routinely share a word (Chrome / Cosmic Chrome,
        # Donruss / Donruss Optic), but an accidental re-import of the same
        # checklist under a new name reproduces the same card count exactly.
        self.stdout.write(self.style.MIGRATE_HEADING('Possible duplicate sets'))
        found = False
        groups = defaultdict(list)
        for s in sets:
            groups[(s.sport_id, s.manufacturer_id, s.year)].append(s)
        for group in groups.values():
            if len(group) < 2:
                continue
            counted = [(s, s.cards.count()) for s in group]
            for (a, count_a), (b, count_b) in itertools.combinations(counted, 2):
                if count_a == count_b and count_a >= self.DUPLICATE_CARD_COUNT_FLOOR:
                    found = True
                    self.stdout.write(
                        f'  [{a.pk}] {a.display_title} and [{b.pk}] {b.display_title} '
                        f'both have exactly {count_a} cards'
                    )
        if not found:
            self.stdout.write('  none found')
        self.stdout.write('')

    def audit_renamed_duplicates(self, sets):
        # Catches the case audit_duplicate_sets can't: the same product
        # imported twice under two different Set.name values (e.g. "Stadium
        # Club" and "Stadium Club Basketball"), where one import is older or
        # incomplete so the card counts don't match exactly either. Stripping
        # the set's own sport name off the end of its name field and
        # comparing within (sport, manufacturer, year) catches exactly this
        # — a name that's otherwise identical except for a redundant/missing
        # sport-name suffix — without flagging real sub-brands like "Donruss"
        # vs "Donruss Optic", whose extra word isn't the sport's name.
        self.stdout.write(self.style.MIGRATE_HEADING(
            'Sets that may be duplicates under inconsistent naming '
            '(same name once the sport name is stripped off the end)'
        ))
        found = False
        groups = defaultdict(list)
        for s in sets:
            groups[(s.sport_id, s.manufacturer_id, s.year)].append(s)

        def normalize(name, sport_name):
            name = name.lower().strip()
            sport_name = sport_name.lower().strip()
            if sport_name and name.endswith(sport_name):
                name = name[:-len(sport_name)].strip()
            return name

        for group in groups.values():
            if len(group) < 2:
                continue
            normed = [(s, normalize(s.name, s.sport.name)) for s in group]
            for (a, na), (b, nb) in itertools.combinations(normed, 2):
                if na == nb:
                    found = True
                    count_a = a.cards.count()
                    count_b = b.cards.count()
                    self.stdout.write(
                        f'  [{a.pk}] {a.display_title} ({count_a} cards) and '
                        f'[{b.pk}] {b.display_title} ({count_b} cards) — '
                        f'names match once "{a.sport.name}" is stripped off the end'
                    )
        if not found:
            self.stdout.write('  none found')
        self.stdout.write('')

    def audit_empty_sets(self, sets):
        self.stdout.write(self.style.MIGRATE_HEADING('Empty sets (0 cards)'))
        found = False
        for s in sets:
            if s.cards.count() == 0:
                found = True
                self.stdout.write(f'  [{s.pk}] {s.display_title}')
        if not found:
            self.stdout.write('  none found')
        self.stdout.write('')

    def audit_print_run_gaps(self, sets, fix):
        # Scoped to (subset, name), not just name, since the same literal
        # parallel name (e.g. "Gold", "Base") is routinely reused by
        # unrelated inserts within one set, each with its own print run —
        # only *within* a single subset should one name mean one number.
        self.stdout.write(self.style.MIGRATE_HEADING(
            'Parallels numbered on some cards but blank on others (same subset, same name)'
        ))
        found = False
        total_fixed = 0
        for s in sets:
            variations = (
                Variation.objects.filter(card__set=s)
                .select_related('card')
                .only('id', 'name', 'print_run', 'card__subset')
            )
            by_subset_name = defaultdict(list)
            for v in variations:
                by_subset_name[(v.card.subset, v.name)].append(v)

            for (subset, name), vs in by_subset_name.items():
                known_runs = {v.print_run for v in vs if v.print_run is not None}
                if len(known_runs) != 1:
                    # Either no known print run to compare against, or the
                    # name itself maps to more than one print run even
                    # within this one subset — a different, rarer problem
                    # worth a human eye rather than a guess.
                    if len(known_runs) > 1:
                        found = True
                        self.stdout.write(
                            f'  [{s.pk}] {s.display_title} — {subset}: "{name}" has '
                            f'conflicting print runs {sorted(known_runs)} — needs a human look'
                        )
                    continue
                known_run = known_runs.pop()
                blanks = [v for v in vs if v.print_run is None]
                if not blanks:
                    continue
                found = True
                self.stdout.write(
                    f'  [{s.pk}] {s.display_title} — {subset}: "{name}" is /{known_run} on '
                    f'{len(vs) - len(blanks)} card(s) but blank on {len(blanks)} card(s)'
                )
                if fix:
                    for v in blanks:
                        v.print_run = known_run
                    Variation.objects.bulk_update(blanks, ['print_run'])
                    total_fixed += len(blanks)

        if not found:
            self.stdout.write('  none found')
        if fix:
            self.stdout.write(self.style.SUCCESS(f'  fixed {total_fixed} variation(s)'))
        self.stdout.write('')
