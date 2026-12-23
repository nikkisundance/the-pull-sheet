from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from .models import Set


class StaticViewSitemap(Sitemap):
    changefreq = 'monthly'
    priority = 1.0

    def items(self):
        return [
            'cards:set_list',
            'cards:about',
            'cards:guide',
            'cards:print_runs_value',
            'cards:rookie_cards_by_sport',
        ]

    def location(self, item):
        return reverse(item)


class SetSitemap(Sitemap):
    changefreq = 'weekly'
    priority = 0.8

    def items(self):
        return Set.objects.only('pk', 'slug')
