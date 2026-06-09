from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from drf_yasg import openapi
from drf_yasg.views import get_schema_view
from rest_framework import permissions

from hostels.urls import floor_urlpatterns, room_urlpatterns

schema_view = get_schema_view(
    openapi.Info(
        title='HallPass API',
        default_version='v1',
        description='Smart hostel allocation and room booking API for Caleb University.',
        contact=openapi.Contact(email='admin@calebuniversity.edu.ng'),
    ),
    public=True,
    permission_classes=[permissions.AllowAny],
)

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/auth/', include('accounts.urls')),
    path('api/hostels/', include('hostels.urls')),
    path('api/floors/', include(floor_urlpatterns)),
    path('api/rooms/', include(room_urlpatterns)),
    path('api/bookings/', include('bookings.urls')),
    path('api/porter/', include('porter.urls')),
    path('api/admin/', include('bookings.admin_urls')),
    path('', schema_view.with_ui('swagger', cache_timeout=0), name='swagger-ui'),
    path('api/redoc/', schema_view.with_ui('redoc', cache_timeout=0), name='redoc'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
