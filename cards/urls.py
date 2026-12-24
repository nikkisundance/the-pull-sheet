from django.http import HttpResponse
from django.urls import path
from django.views.generic import RedirectView, TemplateView

from . import views

app_name = 'cards'


def ads_txt(request):
    return HttpResponse(
        'google.com, pub-4609847600405491, DIRECT, f08c47fec0942fa0\n',
        content_type='text/plain',
    )


def robots_txt(request):
    return HttpResponse(
        'User-agent: *\nAllow: /\nSitemap: https://mypullsheet.com/sitemap.xml\n',
        content_type='text/plain',
    )


urlpatterns = [
    path('', views.SetListView.as_view(), name='set_list'),
    path('search/', views.CardSearchView.as_view(), name='search'),
    # Old numeric-only URLs, kept as permanent redirects to the slugged
    # canonical URL below so existing search-engine indexing isn't lost.
    path('sets/<int:pk>/', views.SetDetailRedirectView.as_view(), name='set_detail_legacy'),
    path('sets/<int:pk>-<slug:slug>/', views.SetDetailView.as_view(), name='set_detail'),
    path('news/', views.NewsListView.as_view(), name='news_list'),
    path('news/<slug:slug>/', views.NewsDetailView.as_view(), name='news_detail'),
    path('about/', TemplateView.as_view(template_name='cards/about.html'), name='about'),
    path('guide/', TemplateView.as_view(template_name='cards/guide.html'), name='guide'),
    path('history/', TemplateView.as_view(template_name='cards/history.html'), name='history'),
    # Folded into the Collecting Guide as sections of one comprehensive page;
    # these redirects preserve the URLs in case they were shared or indexed.
    path(
        'print-runs-and-value/',
        RedirectView.as_view(url='/guide/#print-runs-and-value', permanent=True),
    ),
    path(
        'rookie-cards-by-sport/',
        RedirectView.as_view(url='/guide/#rookie-cards-by-sport', permanent=True),
    ),
    path('privacy/', TemplateView.as_view(template_name='cards/privacy.html'), name='privacy'),
    path('ads.txt', ads_txt, name='ads_txt'),
    path('robots.txt', robots_txt, name='robots_txt'),
]
