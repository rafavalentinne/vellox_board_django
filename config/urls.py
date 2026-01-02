from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path("admin/", admin.site.urls),

    # Login/Logout do Django:
    # /accounts/login/
    # /accounts/logout/
    path("accounts/", include("django.contrib.auth.urls")),

    # Seu app (inclui "/")
    path("", include("boards.urls")),
]
