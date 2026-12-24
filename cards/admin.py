from django.contrib import admin

from .models import Sport, Manufacturer, Team, Player, Set, Card, Variation, SetImage, NewsPost


@admin.register(Sport)
class SportAdmin(admin.ModelAdmin):
    search_fields = ['name']


@admin.register(Manufacturer)
class ManufacturerAdmin(admin.ModelAdmin):
    search_fields = ['name']


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ['name', 'sport', 'league']
    list_filter = ['sport', 'league']
    search_fields = ['name']


@admin.register(Player)
class PlayerAdmin(admin.ModelAdmin):
    list_display = ['name', 'sport']
    list_filter = ['sport']
    search_fields = ['name']


class SetImageInline(admin.TabularInline):
    model = SetImage
    extra = 1


@admin.register(Set)
class SetAdmin(admin.ModelAdmin):
    list_display = ['name', 'manufacturer', 'sport', 'year']
    list_filter = ['sport', 'manufacturer', 'year']
    search_fields = ['name']
    inlines = [SetImageInline]


class VariationInline(admin.TabularInline):
    model = Variation
    extra = 1


@admin.register(Card)
class CardAdmin(admin.ModelAdmin):
    list_display = ['set', 'card_number', 'subset', 'team', 'is_rookie', 'is_autograph', 'is_relic', 'image_url']
    list_filter = ['set', 'subset', 'is_rookie', 'is_autograph', 'is_relic']
    search_fields = ['card_number', 'players__name']
    autocomplete_fields = ['team', 'players']
    inlines = [VariationInline]


@admin.register(Variation)
class VariationAdmin(admin.ModelAdmin):
    list_display = ['card', 'name', 'print_run', 'is_autograph', 'is_relic']
    list_filter = ['is_autograph', 'is_relic']


@admin.register(NewsPost)
class NewsPostAdmin(admin.ModelAdmin):
    list_display = ['title', 'published_at', 'is_published', 'related_set']
    list_filter = ['is_published']
    search_fields = ['title', 'body']
    autocomplete_fields = ['related_set']
    date_hierarchy = 'published_at'


