from django.urls import path

from .views import RpcView, StatusView

urlpatterns = [path("status/", StatusView.as_view()), path("rpc/", RpcView.as_view())]
