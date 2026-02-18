"""Django urlpatterns declaration for nautobot_ssot_luca_csv app."""

from django.templatetags.static import static
from django.urls import path
from django.views.generic import RedirectView
from nautobot.apps.urls import NautobotUIViewSetRouter


from nautobot_ssot_luca_csv import views


app_name = "nautobot_ssot_luca_csv"
router = NautobotUIViewSetRouter()

# The standard is for the route to be the hyphenated version of the model class name plural.
# for example, ExampleModel would be example-models.
router.register("luca-csvs", views.LucaCSVUIViewSet)


urlpatterns = [
    path("docs/", RedirectView.as_view(url=static("nautobot_ssot_luca_csv/docs/index.html")), name="docs"),
]

urlpatterns += router.urls
