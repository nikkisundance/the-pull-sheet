from django.urls import path
from django.views.generic import TemplateView

from . import views

app_name = 'cards'

urlpatterns = [
    path('', views.SetListView.as_view(), name='set_list'),
    path('search/', views.CardSearchView.as_view(), name='search'),
    path('sets/<int:pk>/', views.SetDetailView.as_view(), name='set_detail'),
    path('cards/<int:pk>/', views.CardDetailView.as_view(), name='card_detail'),
    path('about/', TemplateView.as_view(template_name='cards/about.html'), name='about'),
    path('privacy/', TemplateView.as_view(template_name='cards/privacy.html'), name='privacy'),
]
