import re

from django.db import models


def leading_number(value):
    match = re.search(r'\d+', value)
    return int(match.group()) if match else 999999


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
    sort_key = models.IntegerField(default=0, editable=False)

    class Meta:
        ordering = ['set', 'subset', 'sort_key', 'card_number']

    def save(self, *args, **kwargs):
        self.sort_key = leading_number(self.card_number)
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.set} #{self.card_number}'


class Variation(models.Model):
    card = models.ForeignKey(Card, on_delete=models.CASCADE, related_name='variations')
    name = models.CharField(max_length=150, help_text='e.g. "Gold Refractor", "Superfractor"')
    print_run = models.PositiveIntegerField(null=True, blank=True, help_text='Numbered to, if applicable')
    is_autograph = models.BooleanField(default=False)
    is_relic = models.BooleanField(default=False)

    class Meta:
        ordering = ['card', 'name']

    def __str__(self):
        suffix = f'/{self.print_run}' if self.print_run else ''
        return f'{self.card} - {self.name}{suffix}'
