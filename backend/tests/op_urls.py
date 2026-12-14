from django.urls import path

from operations.http import build_api
from tests.ops import TEST_OPERATIONS

api = build_api(TEST_OPERATIONS, namespace="tests")

urlpatterns = [path("api/v1/", api.urls)]
