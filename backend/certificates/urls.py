from rest_framework.routers import SimpleRouter

from .views import CertificateViewSet

router = SimpleRouter(use_regex_path=False)
router.register("", CertificateViewSet, basename="certificate")
urlpatterns = router.urls
