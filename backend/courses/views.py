from rest_framework import generics, viewsets, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from django.db.models import Q
from .models import Certification, Module, Chapter, Video
from .serializers import (
    CertificationListSerializer, CertificationDetailSerializer,
    VideoSerializer, AdminCertificationSerializer, AdminModuleSerializer,
    AdminChapterSerializer, AdminVideoSerializer
)
from authentication.views import IsAdminUserPermission
from .storage import get_r2_config, get_r2_client, get_usage, get_quota_bytes

class CertificationListView(generics.ListAPIView):
    serializer_class = CertificationListSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        queryset = Certification.objects.filter(is_published=True).order_by('id')
        search = self.request.query_params.get('search', None)
        level = self.request.query_params.get('level', None)

        if search:
            queryset = queryset.filter(
                Q(title__icontains=search) |
                Q(description__icontains=search) |
                Q(short_description__icontains=search)
            )
        if level and level != 'ALL':
            queryset = queryset.filter(level=level)

        return queryset


class CertificationDetailView(generics.RetrieveAPIView):
    serializer_class = CertificationDetailSerializer
    permission_classes = [permissions.AllowAny]
    lookup_field = 'slug'

    def get_queryset(self):
        return Certification.objects.filter(is_published=True)

    def get_object(self):
        lookup = self.kwargs.get(self.lookup_field)
        # Support either slug or integer ID
        if lookup.isdigit():
            return generics.get_object_or_404(Certification, pk=int(lookup))
        return generics.get_object_or_404(Certification, slug=lookup)


class VideoPlaybackView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request, pk):
        video = generics.get_object_or_404(Video, pk=pk)
        user = request.user if request.user.is_authenticated else None
        
        is_accessible = video.is_accessible_to_user(user)
        if not is_accessible:
            return Response({
                "error": "LOCKED",
                "message": "Cette vidéo est réservée aux apprenants inscrits à ce module ou à cette certification.",
                "is_free": False,
                "is_accessible": False,
                "module_id": video.chapter.module.id,
                "module_title": video.chapter.module.title,
                "module_price": video.chapter.module.price,
                "certification_id": video.chapter.module.certification.id,
                "certification_title": video.chapter.module.certification.title,
                "certification_price": video.chapter.module.certification.price,
            }, status=status.HTTP_403_FORBIDDEN)

        # Find next and previous video in the module/certification
        module = video.chapter.module
        all_videos = list(Video.objects.filter(chapter__module=module).order_by('chapter__order', 'order', 'id'))
        current_idx = -1
        for i, v in enumerate(all_videos):
            if v.id == video.id:
                current_idx = i
                break

        prev_video_id = all_videos[current_idx - 1].id if current_idx > 0 else None
        next_video_id = all_videos[current_idx + 1].id if (current_idx >= 0 and current_idx < len(all_videos) - 1) else None

        # User progress if authenticated
        watched_seconds = 0
        is_completed = False
        if user:
            from learning.models import VideoProgress
            prog = VideoProgress.objects.filter(user=user, video=video).first()
            if prog:
                watched_seconds = prog.watched_seconds
                is_completed = prog.is_completed

        serializer = VideoSerializer(video, context={'request': request})
        return Response({
            "video": serializer.data,
            "playback_url": request.build_absolute_uri(video.video_file.url) if video.video_file else video.video_url,
            "watched_seconds": watched_seconds,
            "is_completed": is_completed,
            "prev_video_id": prev_video_id,
            "next_video_id": next_video_id,
            "module_id": module.id,
            "module_title": module.title,
            "certification_id": module.certification.id,
            "certification_title": module.certification.title,
            "certification_slug": module.certification.slug,
        })


# Admin CRUD Viewsets
class AdminCertificationViewSet(viewsets.ModelViewSet):
    queryset = Certification.objects.all().order_by('id')
    serializer_class = AdminCertificationSerializer
    permission_classes = [IsAdminUserPermission]


class AdminModuleViewSet(viewsets.ModelViewSet):
    queryset = Module.objects.all().order_by('order', 'id')
    serializer_class = AdminModuleSerializer
    permission_classes = [IsAdminUserPermission]

    def get_queryset(self):
        queryset = super().get_queryset()
        cert_id = self.request.query_params.get('certification', None)
        if cert_id:
            queryset = queryset.filter(certification_id=cert_id)
        return queryset


class AdminChapterViewSet(viewsets.ModelViewSet):
    queryset = Chapter.objects.all().order_by('order', 'id')
    serializer_class = AdminChapterSerializer
    permission_classes = [IsAdminUserPermission]

    def get_queryset(self):
        queryset = super().get_queryset()
        module_id = self.request.query_params.get('module', None)
        if module_id:
            queryset = queryset.filter(module_id=module_id)
        return queryset


class AdminVideoViewSet(viewsets.ModelViewSet):
    queryset = Video.objects.all().order_by('order', 'id')
    serializer_class = AdminVideoSerializer
    permission_classes = [IsAdminUserPermission]

    def get_queryset(self):
        queryset = super().get_queryset()
        chapter_id = self.request.query_params.get('chapter', None)
        if chapter_id:
            queryset = queryset.filter(chapter_id=chapter_id)
        return queryset


class AdminVideoUploadTokenView(APIView):
    """
    Délivre une URL d'upload pré-signée Cloudflare R2 (API compatible S3) pour
    téléverser une vidéo directement depuis le navigateur. Le fichier ne
    transite pas par Vercel (limite de 4,5 Mo par requête).

    Variables d'environnement requises :
      R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_BUCKET,
      R2_PUBLIC_URL (ex. https://pub-xxxx.r2.dev ou un domaine personnalisé)
    """
    permission_classes = [IsAdminUserPermission]

    def post(self, request):
        import os, re, uuid

        cfg, missing = get_r2_config()
        if missing:
            return Response(
                {"error": f"Stockage vidéo non configuré (variables manquantes : {', '.join(missing)})."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        filename = str(request.data.get('filename') or 'video.mp4')
        content_type = str(request.data.get('content_type') or 'video/mp4')
        if not content_type.startswith('video/'):
            return Response({"error": "Seuls les fichiers vidéo sont acceptés."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            size = int(request.data.get('size') or 0)
        except (TypeError, ValueError):
            size = 0
        if size <= 0:
            return Response({"error": "Taille du fichier manquante."}, status=status.HTTP_400_BAD_REQUEST)

        # Quota de l'espace de stockage vidéo
        s3 = get_r2_client(cfg)
        quota = get_quota_bytes()
        used, _ = get_usage(cfg, s3)
        if used + size > quota:
            gb = 1024 ** 3
            return Response({
                "error": (f"Espace de stockage insuffisant : {used / gb:.2f} Go utilisés sur {quota / gb:.0f} Go, "
                          f"et cette vidéo fait {size / gb:.2f} Go. Supprimez des vidéos ou augmentez le quota."),
                "used_bytes": used, "quota_bytes": quota,
            }, status=status.HTTP_400_BAD_REQUEST)

        base, ext = os.path.splitext(os.path.basename(filename))
        safe_base = re.sub(r'[^A-Za-z0-9_-]+', '-', base).strip('-')[:60] or 'video'
        safe_ext = re.sub(r'[^A-Za-z0-9]', '', ext)[:5].lower() or 'mp4'
        key = f"videos/{uuid.uuid4().hex[:12]}-{safe_base}.{safe_ext}"

        # Envoi en plusieurs morceaux (multipart) : chaque morceau est renvoyé en
        # cas de coupure réseau, et la taille n'est plus limitée à 5 Go.
        part_size = max(16 * 1024 * 1024, -(-size // 9000))      # >= 16 Mo, <= 9000 morceaux
        part_count = max(1, -(-size // part_size))
        mpu = s3.create_multipart_upload(Bucket=cfg['R2_BUCKET'], Key=key, ContentType=content_type)
        upload_id = mpu['UploadId']
        part_urls = [
            s3.generate_presigned_url(
                'upload_part',
                Params={'Bucket': cfg['R2_BUCKET'], 'Key': key, 'UploadId': upload_id, 'PartNumber': n},
                ExpiresIn=24 * 3600,
            )
            for n in range(1, part_count + 1)
        ]
        return Response({
            "key": key,
            "upload_id": upload_id,
            "part_size": part_size,
            "part_urls": part_urls,
            "public_url": f"{cfg['R2_PUBLIC_URL'].rstrip('/')}/{key}",
            "content_type": content_type,
        })


class AdminVideoUploadCompleteView(APIView):
    """Assemble les morceaux envoyés (fin de l'envoi multipart)."""
    permission_classes = [IsAdminUserPermission]

    def post(self, request):
        cfg, missing = get_r2_config()
        if missing:
            return Response({"error": "Stockage vidéo non configuré."}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        key = str(request.data.get('key') or '')
        upload_id = str(request.data.get('upload_id') or '')
        parts = request.data.get('parts') or []
        if not key.startswith('videos/') or not upload_id or not parts:
            return Response({"error": "Paramètres d'envoi invalides."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            clean_parts = sorted(
                ({"PartNumber": int(p['part_number']), "ETag": str(p['etag'])} for p in parts),
                key=lambda p: p["PartNumber"],
            )
            get_r2_client(cfg).complete_multipart_upload(
                Bucket=cfg['R2_BUCKET'], Key=key, UploadId=upload_id,
                MultipartUpload={"Parts": clean_parts},
            )
        except Exception as exc:
            return Response({"error": f"Assemblage de la vidéo impossible : {exc.__class__.__name__}"},
                            status=status.HTTP_502_BAD_GATEWAY)
        return Response({"public_url": f"{cfg['R2_PUBLIC_URL'].rstrip('/')}/{key}"})


class AdminVideoUploadAbortView(APIView):
    """Annule un envoi interrompu et libère les morceaux déjà envoyés."""
    permission_classes = [IsAdminUserPermission]

    def post(self, request):
        cfg, missing = get_r2_config()
        key = str(request.data.get('key') or '')
        upload_id = str(request.data.get('upload_id') or '')
        if missing or not key.startswith('videos/') or not upload_id:
            return Response({"aborted": False})
        try:
            get_r2_client(cfg).abort_multipart_upload(Bucket=cfg['R2_BUCKET'], Key=key, UploadId=upload_id)
        except Exception:
            return Response({"aborted": False})
        return Response({"aborted": True})


class AdminStorageStatsView(APIView):
    """Espace de stockage vidéo : utilisé / quota (tableau de bord admin)."""
    permission_classes = [IsAdminUserPermission]

    FREE_TIER_BYTES = 10 * 1024 ** 3        # 10 Go gratuits chez Cloudflare R2
    PRICE_PER_GB_MONTH = 0.015              # USD, stockage standard R2 au-delà

    def get(self, request):
        cfg, missing = get_r2_config()
        if missing:
            return Response({"configured": False, "missing": missing})
        try:
            total_bytes, object_count = get_usage(cfg)
        except Exception as exc:  # identifiants invalides, réseau...
            return Response(
                {"configured": True, "error": f"Lecture du stockage impossible : {exc.__class__.__name__}"},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        quota = get_quota_bytes()
        billable_gb = max(0, total_bytes - self.FREE_TIER_BYTES) / 1024 ** 3
        return Response({
            "configured": True,
            "bucket": cfg['R2_BUCKET'],
            "total_bytes": total_bytes,
            "quota_bytes": quota,
            "available_bytes": max(0, quota - total_bytes),
            "object_count": object_count,
            "videos_in_catalog": Video.objects.exclude(video_url='').count(),
            "free_tier_bytes": self.FREE_TIER_BYTES,
            "estimated_monthly_cost_usd": round(billable_gb * self.PRICE_PER_GB_MONTH, 2),
        })
