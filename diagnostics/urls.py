from django.urls import path

from . import views

app_name = "diagnostics"

urlpatterns = [
    path("diagnostics/", views.catalog, name="catalog"),
    path("diagnostics/links/", views.links, name="links"),
    path("diagnostics/links/<int:pk>/", views.link_detail, name="link_detail"),
    path("diagnostics/links/<int:pk>/toggle/", views.link_toggle, name="link_toggle"),
    path("diagnostics/result/<int:pk>/", views.result, name="result"),
    path("diagnostics/result/<int:pk>/pdf/", views.result_pdf, name="result_pdf"),
    path("diagnostics/<slug:slug>/", views.detail, name="detail"),
    path("diagnostics/<slug:slug>/take/", views.take, name="take"),
    path("t/<uuid:token>/", views.take_link, name="take_link"),
]
