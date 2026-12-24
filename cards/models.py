import re
import unicodedata

from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify


def strip_accents(value):
    return ''.join(c for c in unicodedata.normalize('NFD', value) if unicodedata.category(c) != 'Mn')


def sequence_number(value):
    """The trailing run of digits, e.g. 20 for "90CB-20" or 1 for "LL-1".

    Uses the last digit run rather than the first so a brand-prefix number
    shared by every card in a subset (the "90" in "90CB-*") doesn't dominate
    the real, distinguishing sequence number that follows it.

    A trailing ".N" disambiguator (added when two real cards share one
    checklist number, e.g. "697.2") is ignored for sorting purposes so the
    disambiguated card lands next to the original "697" instead of sorting
    as if it were card 2 — unless stripping it leaves no digits at all, in
    which case the whole string (e.g. "FAR.21", its own number) is used.
    """
    without_suffix = re.sub(r'\.\d+$', '', value)
    matches = re.findall(r'\d+', without_suffix)
    if not matches:
        matches = re.findall(r'\d+', value)
    return int(matches[-1]) if matches else 999999


class Sport(models.Model):
    name = models.CharField(max_length=50, unique=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class Manufacturer(models.Model):
    name = models.CharField(max_length=100, unique=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class Team(models.Model):
    name = models.CharField(max_length=100)
    sport = models.ForeignKey(Sport, on_delete=models.CASCADE, related_name='teams')
    league = models.CharField(max_length=100, blank=True)

    class Meta:
        ordering = ['sport', 'name']
        unique_together = ('name', 'sport')

    def __str__(self):
        return self.name


class Player(models.Model):
    name = models.CharField(max_length=150)
    # Diacritic-stripped copy of name, kept in sync in save(), so search can
    # match "Jose Ramirez" against "José Ramírez" via a plain-column trigram
    # index — Postgres won't allow indexing unaccent() directly since it's
    # STABLE, not IMMUTABLE.
    name_unaccent = models.CharField(max_length=150, editable=False)
    sport = models.ForeignKey(Sport, on_delete=models.CASCADE, related_name='players')

    # A trigram GIN index on UPPER(name_unaccent) backs the icontains search
    # in CardSearchView — see migration 0016. It's expression-based (to
    # match the UPPER(col) LIKE UPPER(%pattern%) SQL Django's icontains
    # generates on PostgreSQL) so it's created via raw SQL rather than
    # Meta.indexes, which can't represent it correctly.

    class Meta:
        ordering = ['name']
        unique_together = ('name', 'sport')

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        self.name_unaccent = strip_accents(self.name)
        super().save(*args, **kwargs)


class Set(models.Model):
    name = models.CharField(max_length=200, help_text='e.g. "Topps Chrome", "Finest UEFA Club Competitions"')
    sport = models.ForeignKey(Sport, on_delete=models.CASCADE, related_name='sets')
    manufacturer = models.ForeignKey(Manufacturer, on_delete=models.CASCADE, related_name='sets')
    year = models.CharField(max_length=10, help_text='e.g. "2026" or "2024-25"')
    release_date = models.DateField(null=True, blank=True)
    description = models.TextField(blank=True, help_text='Short overview of the release, shown at the top of the set page')
    # Cosmetic copy of display_title for SEO-friendly URLs (see get_absolute_url) —
    # lookups are always by pk, so a stale slug after a rename just means an
    # outdated-looking but still-working URL, never a 404.
    slug = models.SlugField(max_length=220, blank=True, editable=False)

    class Meta:
        ordering = ['-year', 'name']
        unique_together = ('name', 'year', 'sport')

    @property
    def display_title(self):
        # Avoids "Topps Topps Series 1"-style duplication for sets whose
        # name already leads with the manufacturer (e.g. "Topps Chrome").
        if self.name.lower().startswith(self.manufacturer.name.lower()):
            return f'{self.year} {self.name}'
        return f'{self.year} {self.manufacturer} {self.name}'

    def __str__(self):
        return self.display_title

    def save(self, *args, **kwargs):
        self.slug = slugify(self.display_title)[:220]
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse('cards:set_detail', args=[self.pk, self.slug])


class Card(models.Model):
    set = models.ForeignKey(Set, on_delete=models.CASCADE, related_name='cards')
    card_number = models.CharField(max_length=20)
    subset = models.CharField(max_length=150, default='Base', help_text='e.g. "Base", "Rookie Autographs"')
    players = models.ManyToManyField(Player, related_name='cards', blank=True)
    team = models.ForeignKey(Team, on_delete=models.SET_NULL, null=True, blank=True, related_name='cards')
    is_rookie = models.BooleanField(default=False)
    is_autograph = models.BooleanField(default=False)
    is_relic = models.BooleanField(default=False)
    notes = models.CharField(max_length=255, blank=True)
    image_url = models.URLField(blank=True, help_text='Manufacturer-promoted image of this card, if available')
    sort_key = models.IntegerField(default=0, editable=False)
    # See Set.slug — same cosmetic, pk-is-canonical-lookup approach.
    slug = models.SlugField(max_length=255, blank=True, editable=False)

    class Meta:
        ordering = ['set', 'subset', 'sort_key', 'card_number']
        unique_together = ('set', 'subset', 'card_number')

    def save(self, *args, **kwargs):
        self.sort_key = sequence_number(self.card_number)
        self.slug = slugify(f'{self.set.display_title} {self.subset} {self.card_number}')[:255]
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.set} #{self.card_number}'


class SetImage(models.Model):
    set = models.ForeignKey(Set, on_delete=models.CASCADE, related_name='images')
    # Some retailers' CDNs serve images at long, hash-based paths well past
    # URLField's default 200-char cap (e.g. Midwest Cards' S3 bucket).
    image_url = models.URLField(max_length=500)
    caption = models.CharField(max_length=150, blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['set', 'order', 'id']

    def __str__(self):
        return f'{self.set} image {self.order}'


class Variation(models.Model):
    card = models.ForeignKey(Card, on_delete=models.CASCADE, related_name='variations')
    name = models.CharField(max_length=150, help_text='e.g. "Gold Refractor", "Superfractor"')
    print_run = models.PositiveIntegerField(null=True, blank=True, help_text='Numbered to, if applicable')
    is_autograph = models.BooleanField(default=False)
    is_relic = models.BooleanField(default=False)

    # Pull odds, as published in the manufacturer's official checklist/odds
    # sheet for each box format — standard hobby notation, "1 in N packs"
    # (not cards). Stored as the raw odds string (e.g. "1:42", "1:1,148")
    # rather than a number since not every parallel is offered in every box
    # format, and manufacturers sometimes publish ranges or "N/A".
    odds_hobby = models.CharField(max_length=24, blank=True)
    odds_value = models.CharField(max_length=24, blank=True)
    odds_hanger = models.CharField(max_length=24, blank=True)
    odds_fanatics = models.CharField(max_length=24, blank=True)
    odds_mega = models.CharField(max_length=24, blank=True)

    class Meta:
        ordering = ['card', '-print_run', 'name']
        unique_together = ('card', 'name')

    def __str__(self):
        suffix = f'/{self.print_run}' if self.print_run else ''
        return f'{self.card} - {self.name}{suffix}'

    @property
    def odds(self):
        odds = {
            'Hobby': self.odds_hobby,
            'Value': self.odds_value,
            'Hanger': self.odds_hanger,
            'Fanatics': self.odds_fanatics,
            'Mega': self.odds_mega,
        }
        return odds if any(odds.values()) else None


class NewsPost(models.Model):
    """A hobby/release-news post (new sets, checklist reveals, release-date
    changes, brand announcements) — not tied to pricing data. Published via
    the add_news_post management command (see cards/management/commands) or
    directly through the admin.
    """
    title = models.CharField(max_length=200)
    # See Set.slug/Card.slug — same auto-generated-on-save approach, except
    # this one has to be unique since it's the whole URL (no pk fallback).
    slug = models.SlugField(max_length=220, unique=True, blank=True, editable=False)
    summary = models.CharField(max_length=300, help_text='Shown in the news list and used as the meta description')
    body = models.TextField(help_text='Paragraphs separated by a blank line')
    related_set = models.ForeignKey(
        Set, on_delete=models.SET_NULL, null=True, blank=True, related_name='news_posts',
        help_text='Optional — cross-links this post with a specific set',
    )
    published_at = models.DateTimeField(default=timezone.now)
    is_published = models.BooleanField(default=True)

    class Meta:
        ordering = ['-published_at']

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.title)[:200]
            slug = base_slug
            suffix = 2
            while NewsPost.objects.exclude(pk=self.pk).filter(slug=slug).exists():
                slug = f'{base_slug}-{suffix}'
                suffix += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse('cards:news_detail', args=[self.slug])
