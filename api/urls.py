from django.urls import path
from . import views

urlpatterns = [
    path("users/", views.users_collection_api, name="api_users_collection"),
    path("users/<int:user_id>/", views.user_detail_api, name="api_user_detail"),
    path("transactions/", views.transactions_api, name="api_transactions"),
]