import re

from django.db import models


def sequence_number(value):
    """The trailing run of digits, e.g. 20 for "90CB-20" or 1 for "LL-1".

    Uses the last digit run rather than the first so a brand-prefix number
    shared by every card in a subset (the "90" in "90CB-*") doesn't dominate
    the real, distinguishing sequence number that follows it.
    """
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
    sport = models.ForeignKey(Sport, on_delete=models.CASCADE, related_name='players')

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class Set(models.Model):
    name = models.CharField(max_length=200, help_text='e.g. "Topps Chrome", "Finest UEFA Club Competitions"')
    sport = models.ForeignKey(Sport, on_delete=models.CASCADE, related_name='sets')
    manufacturer = models.ForeignKey(Manufacturer, on_delete=models.CASCADE, related_name='sets')
    year = models.CharField(max_length=10, help_text='e.g. "2026" or "2024-25"')
    release_date = models.DateField(null=True, blank=True)
    description = models.TextField(blank=True, help_text='Short overview of the release, shown at the top of the set page')

    class Meta:
        ordering = ['-year', 'name']
        unique_together = ('name', 'year', 'sport')

    def __str__(self):
        return f'{self.year} {self.manufacturer} {self.name}'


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

    class Meta:
        ordering = ['set', 'subset', 'sort_key', 'card_number']

    def save(self, *args, **kwargs):
        self.sort_key = sequence_number(self.card_number)
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.set} #{self.card_number}'


class SetImage(models.Model):
    set = models.ForeignKey(Set, on_delete=models.CASCADE, related_name='images')
    image_url = models.URLField()
    caption = models.CharField(max_length=150, blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['set', 'order', 'id']

    def __str__(self):
        return f'{self.set} image {self.order}'


class BoxType(models.Model):
    set = models.ForeignKey(Set, on_delete=models.CASCADE, related_name='box_types')
    name = models.CharField(max_length=100, help_text='e.g. "Hobby Box", "Jumbo Box", "Blaster"')
    packs_per_box = models.PositiveIntegerField()
    cards_per_pack = models.PositiveIntegerField()
    msrp = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)

    class Meta:
        ordering = ['set', 'name']
        unique_together = ('set', 'name')

    def __str__(self):
        return f'{self.set} - {self.name}'


class BoxHit(models.Model):
    box_type = models.ForeignKey(BoxType, on_delete=models.CASCADE, related_name='hits')
    description = models.CharField(max_length=150, help_text='e.g. "Autographs", "Relics", "Parallels /99 or less"')
    per_box = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True,
        help_text='Average guaranteed per box, e.g. 2.00',
    )
    odds = models.CharField(max_length=50, blank=True, help_text='e.g. "1:12 packs", used when no per-box average is given')

    class Meta:
        ordering = ['box_type', '-per_box']

    def __str__(self):
        return f'{self.box_type} - {self.description}'


class Variation(models.Model):
    card = models.ForeignKey(Card, on_delete=models.CASCADE, related_name='variations')
    name = models.CharField(max_length=150, help_text='e.g. "Gold Refractor", "Superfractor"')
    print_run = models.PositiveIntegerField(null=True, blank=True, help_text='Numbered to, if applicable')
    is_autograph = models.BooleanField(default=False)
    is_relic = models.BooleanField(default=False)

    class Meta:
        ordering = ['card', '-print_run', 'name']

    def __str__(self):
        suffix = f'/{self.print_run}' if self.print_run else ''
        return f'{self.card} - {self.name}{suffix}'
