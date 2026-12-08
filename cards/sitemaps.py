from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from .models import Card, Set


class StaticViewSitemap(Sitemap):
    changefreq = 'monthly'
    priority = 1.0

    def items(self):
        return ['cards:set_list', 'cards:about']

    def location(self, item):
        return reverse(item)


class SetSitemap(Sitemap):
    changefreq = 'weekly'
    priority = 0.8

    def items(self):
        return Set.objects.only('pk', 'slug')


class CardSitemap(Sitemap):
    # Keeps each sitemap page (and Google's per-request crawl budget) small;
    # django.contrib.sitemaps automatically splits this into multiple
    # sitemap-cards.xml?p=N pages, indexed from sitemap.xml.
    limit = 20000
    changefreq = 'monthly'
    priority = 0.5

    def items(self):
        return Card.objects.only('pk', 'slug')
