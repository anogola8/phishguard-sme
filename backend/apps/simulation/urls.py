from django.urls import path
from . import views

urlpatterns = [
    path("<str:token>/", views.landing, name="simulation-landing"),
    path("<str:token>/prompt/", views.credential_prompt, name="simulation-prompt"),
    path("<str:token>/complete/", views.complete, name="simulation-complete"),
]
