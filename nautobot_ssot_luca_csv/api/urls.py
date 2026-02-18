"""Django API urlpatterns declaration for nautobot_ssot_luca_csv app."""

from nautobot.apps.api import OrderedDefaultRouter

from nautobot_ssot_luca_csv.api import views

router = OrderedDefaultRouter()
# add the name of your api endpoint, usually hyphenated model name in plural, e.g. "my-model-classes"
router.register("luca-csvs", views.LucaCSVViewSet)

app_name = "nautobot_ssot_luca_csv-api"
urlpatterns = router.urls
