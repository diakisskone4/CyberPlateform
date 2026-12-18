from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    CertificationListView, CertificationDetailView, VideoPlaybackView,
    AdminCertificationViewSet, AdminModuleViewSet, AdminChapterViewSet, AdminVideoViewSet,
    AdminVideoUploadTokenView, AdminStorageStatsView,
    AdminVideoUploadCompleteView, AdminVideoUploadAbortView,
)

router = DefaultRouter()
router.register('admin/certifications', AdminCertificationViewSet, basename='admin_certifications')
router.register('admin/modules', AdminModuleViewSet, basename='admin_modules')
router.register('admin/chapters', AdminChapterViewSet, basename='admin_chapters')
router.register('admin/videos', AdminVideoViewSet, basename='admin_videos')

urlpatterns = [
    # Public & Student routes
    path('certifications/', CertificationListView.as_view(), name='certification_list'),
    path('certifications/<str:slug>/', CertificationDetailView.as_view(), name='certification_detail'),
    path('videos/<int:pk>/playback/', VideoPlaybackView.as_view(), name='video_playback'),

    # Admin routes
    path('admin/storage/', AdminStorageStatsView.as_view(), name='admin_storage_stats'),
    path('admin/videos/upload-complete/', AdminVideoUploadCompleteView.as_view(), name='admin_video_upload_complete'),
    path('admin/videos/upload-abort/', AdminVideoUploadAbortView.as_view(), name='admin_video_upload_abort'),
    path('admin/videos/upload-token/', AdminVideoUploadTokenView.as_view(), name='admin_video_upload_token'),
    path('', include(router.urls)),
]
