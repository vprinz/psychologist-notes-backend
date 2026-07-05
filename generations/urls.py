from rest_framework.routers import DefaultRouter

from .views import GenerationViewSet

router = DefaultRouter()
router.register("generations", GenerationViewSet, basename="generation")

urlpatterns = router.urls
