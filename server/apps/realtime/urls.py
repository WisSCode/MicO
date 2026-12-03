from django.urls import path

from apps.realtime import views

urlpatterns = [path("realtime/ticket/", views.TicketView.as_view(), name="ws-ticket")]
