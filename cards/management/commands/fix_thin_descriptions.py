from django.core.management.base import BaseCommand
from django.db import transaction

from cards.models import Set
from cards.views import warm_set_detail_cache


class _DryRunRollback(Exception):
    pass


# pk -> real overview description, replacing a placeholder ("2016-17 Panini
# X Soccer" with no further detail). Facts cross-checked against Panini
# America's own product blog and Cardboard Connection/Checklist Center.
DESCRIPTIONS = {
    457: (
        "2016-17 Panini Select Soccer, released December 30, 2016, brought Panini's "
        "premium multi-tier Select format to the international game, with a 100-card "
        "base checklist led by Cristiano Ronaldo and Lionel Messi chased by Multi-Color "
        "and Silver Prizm parallels, plus Blue (#/299) and Red (#/199). Hobby boxes "
        "average roughly one autograph and one relic apiece, backed by inserts such as "
        "Equalizers, National Pride, Select Few, and Sky's the Limit."
    ),
    458: (
        "2016-17 Panini Black Gold Soccer, released in early January 2017, pairs a "
        "162-card base checklist — with Bronze (#/99), Uncommon (#/75), Rare (#/35), "
        "and 1/1 Black Gold parallels — with metal-medallion inserts like Man of the "
        "Match and Stars. A 55-card autograph checklist includes Antoine Griezmann and "
        "Fernando Torres, while the 81-card Gilded Signatures insert adds Holo Gold "
        "(#/25) and 1/1 Black Gold parallels alongside a 15-card Memorabilia Autographs "
        "set. Hobby boxes average two autographs, two inserts, three base cards, and "
        "one base parallel."
    ),
    459: (
        "2016-17 Panini Aficionado Soccer, released April 26, 2017, brings Panini's "
        "retro-styled Aficionado brand to the international game, headlined by Robert "
        "Lewandowski on the base checklist and chased by Artist's Proof Red (#/99), "
        "Bronze (#/49), 1/1 Gold, and a blue-foiled First Kick parallel. Inserts include "
        "the globe-themed Global Reach, the Maradona-and-Pelé Endorsements, and Forza!, "
        "while autographs — numbered to 149 or fewer and spanning Pelé, Maradona, "
        "Neymar, Christian Pulisic, and Cristiano Ronaldo — land through Endorsements, "
        "First Impressions, and International Ink. Hobby boxes average one autograph, "
        "one memorabilia card, five inserts, and ten parallels."
    ),
    460: (
        "2016-17 Panini Revolution Soccer, released June 14, 2017, built its 200-card "
        "base checklist around 28 clubs from 14 countries, chased by parallels like "
        "Astro, Fractal, Hyperplaid, Infinite, Sunburst, Galactic, Cosmic, Magna, and "
        "Disco. Hobby boxes run 8 packs of 5 cards across 16 boxes per case, averaging "
        "at least eight parallels and five inserts per box, with autographs landing "
        "roughly once every two boxes."
    ),
}


class Command(BaseCommand):
    help = (
        'One-off fix for checklist overview descriptions that were just a bare '
        '"{year} Panini X Soccer" placeholder with no real content (see DESCRIPTIONS '
        'above). Only touches Set.description — leaves hero images untouched — and '
        'rewarms each set\'s cache so the fix is visible immediately.'
    )

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='Report what would change without saving')

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        try:
            with transaction.atomic():
                for pk, new_description in DESCRIPTIONS.items():
                    try:
                        set_obj = Set.objects.get(pk=pk)
                    except Set.DoesNotExist:
                        self.stdout.write(self.style.WARNING(f'[{pk}] no such set, skipped'))
                        continue

                    if set_obj.description == new_description:
                        self.stdout.write(f'[{pk}] {set_obj}: already up to date')
                        continue

                    set_obj.description = new_description
                    set_obj.save()
                    self.stdout.write(f'[{pk}] {set_obj}: description updated')
                    if not dry_run:
                        warm_set_detail_cache(set_obj)

                if dry_run:
                    raise _DryRunRollback
        except _DryRunRollback:
            self.stdout.write(self.style.WARNING('Dry run — no changes were saved.'))
