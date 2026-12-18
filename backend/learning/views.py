from rest_framework import generics, viewsets, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from django.shortcuts import get_object_or_404
from .models import VideoProgress, Quiz, Question, Choice, QuizAttempt
from .serializers import (
    VideoProgressSerializer, VideoProgressUpdateSerializer,
    StudentQuizSerializer, AdminQuizSerializer, AdminQuestionSerializer,
    AdminChoiceSerializer, QuizSubmitSerializer, QuizAttemptSerializer
)
from courses.models import Video, Chapter, Module, Certification
from certificates.models import Certificate
from interactions.models import Notification, AuditLog
from authentication.views import IsAdminUserPermission

class UpdateVideoProgressView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = VideoProgressUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        video_id = serializer.validated_data['video_id']
        watched_seconds = serializer.validated_data.get('watched_seconds', 0)
        is_completed = serializer.validated_data.get('is_completed', False)

        video = get_object_or_404(Video, pk=video_id)

        # Auto-complete if watched >= 90% of duration
        if video.duration_seconds > 0 and watched_seconds >= (video.duration_seconds * 0.9):
            is_completed = True

        progress, created = VideoProgress.objects.get_or_create(
            user=request.user,
            video=video,
            defaults={
                'watched_seconds': watched_seconds,
                'is_completed': is_completed
            }
        )

        if not created:
            progress.watched_seconds = max(progress.watched_seconds, watched_seconds)
            if is_completed:
                progress.is_completed = True
            progress.save()

        # Calculate module progress
        module = video.chapter.module
        total_module_videos = Video.objects.filter(chapter__module=module).count()
        completed_module_videos = VideoProgress.objects.filter(
            user=request.user,
            video__chapter__module=module,
            is_completed=True
        ).count()
        module_percent = round((completed_module_videos / total_module_videos) * 100) if total_module_videos > 0 else 0

        # Le certificat peut aussi être débloqué en terminant la dernière vidéo
        # (si tous les quiz étaient déjà réussis).
        certificate_code = None
        if progress.is_completed:
            certificate_code = QuizSubmitView._try_issue_certificate(request, module.certification)

        return Response({
            "success": True,
            "video_id": video.id,
            "watched_seconds": progress.watched_seconds,
            "is_completed": progress.is_completed,
            "module_percent": module_percent,
            "certificate_issued": certificate_code is not None,
            "certificate_code": certificate_code,
        })


class ResumeCourseView(APIView):
    """
    Returns the exact video to resume for a given certification.
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, cert_id):
        certification = get_object_or_404(Certification, pk=cert_id)
        all_videos = Video.objects.filter(
            chapter__module__certification=certification
        ).order_by('chapter__module__order', 'chapter__order', 'order', 'id')

        if not all_videos.exists():
            return Response({"error": "Aucune vidéo disponible dans cette certification."}, status=status.HTTP_404_NOT_FOUND)

        # Find the last video watched with progress
        last_progress = VideoProgress.objects.filter(
            user=request.user,
            video__in=all_videos
        ).order_by('-last_watched_at').first()

        target_video = None
        if last_progress and not last_progress.is_completed:
            target_video = last_progress.video
            resume_seconds = last_progress.watched_seconds
        else:
            # Look for the first uncompleted video
            completed_ids = set(VideoProgress.objects.filter(
                user=request.user,
                video__in=all_videos,
                is_completed=True
            ).values_list('video_id', flat=True))

            for v in all_videos:
                if v.id not in completed_ids:
                    target_video = v
                    break
            
            # If all are completed, default to the first video
            if not target_video:
                target_video = all_videos.first()
            resume_seconds = 0

        return Response({
            "video_id": target_video.id,
            "video_title": target_video.title,
            "chapter_id": target_video.chapter.id,
            "chapter_title": target_video.chapter.title,
            "module_id": target_video.chapter.module.id,
            "module_title": target_video.chapter.module.title,
            "certification_id": certification.id,
            "certification_title": certification.title,
            "resume_seconds": resume_seconds
        })


class MarkChapterCompleteView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, chapter_id):
        chapter = get_object_or_404(Chapter, pk=chapter_id)
        for video in chapter.videos.all():
            prog, _ = VideoProgress.objects.get_or_create(user=request.user, video=video)
            prog.is_completed = True
            prog.watched_seconds = video.duration_seconds
            prog.save()
        return Response({"message": f"Chapitre '{chapter.title}' marqué comme terminé avec succès."})


class StudentQuizDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        quiz = get_object_or_404(Quiz, pk=pk)
        serializer = StudentQuizSerializer(quiz)
        
        # Check previous attempts
        previous_attempts = QuizAttempt.objects.filter(user=request.user, quiz=quiz)
        has_passed = previous_attempts.filter(passed=True).exists()
        best_score = previous_attempts.order_by('-percentage').first()

        return Response({
            "quiz": serializer.data,
            "has_passed": has_passed,
            "best_percentage": best_score.percentage if best_score else None,
            "total_attempts": previous_attempts.count()
        })


class ModuleQuizDetailView(APIView):
    """
    Résout le quiz rattaché à un module donné (le frontend ne connaît que
    l'ID du module, pas l'ID du quiz lui-même).
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, module_id):
        quiz = Quiz.objects.filter(
            module_id=module_id, quiz_type=Quiz.QuizType.MODULE_QUIZ
        ).order_by('id').first()
        if not quiz:
            return Response({"error": "Aucun quiz pour ce module."}, status=status.HTTP_404_NOT_FOUND)
        serializer = StudentQuizSerializer(quiz)

        previous_attempts = QuizAttempt.objects.filter(user=request.user, quiz=quiz)
        has_passed = previous_attempts.filter(passed=True).exists()
        best_score = previous_attempts.order_by('-percentage').first()

        return Response({
            "quiz": serializer.data,
            "has_passed": has_passed,
            "best_percentage": best_score.percentage if best_score else None,
            "total_attempts": previous_attempts.count()
        })


class QuizSubmitView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        quiz = get_object_or_404(Quiz, pk=pk)
        serializer = QuizSubmitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user_answers = serializer.validated_data['answers'] # { "q_id": choice_id }
        total_points = 0.0
        earned_points = 0.0
        results_breakdown = []

        questions = quiz.questions.all()
        for q in questions:
            q_points = q.points
            total_points += q_points
            
            chosen_choice_id = user_answers.get(str(q.id)) or user_answers.get(q.id)
            correct_choice = q.choices.filter(is_correct=True).first()
            
            is_q_correct = False
            try:
                chosen_choice_id = int(chosen_choice_id) if chosen_choice_id is not None else None
            except (TypeError, ValueError):
                chosen_choice_id = None
            if correct_choice and chosen_choice_id and chosen_choice_id == correct_choice.id:
                is_q_correct = True
                earned_points += q_points

            results_breakdown.append({
                "question_id": q.id,
                "question_text": q.text,
                "chosen_choice_id": chosen_choice_id,
                "correct_choice_id": correct_choice.id if correct_choice else None,
                "is_correct": is_q_correct,
                "explanation": q.explanation,
                "points_earned": q_points if is_q_correct else 0
            })

        percentage = round((earned_points / total_points) * 100, 1) if total_points > 0 else 100.0
        passed = percentage >= quiz.pass_percentage

        attempt = QuizAttempt.objects.create(
            user=request.user,
            quiz=quiz,
            score=earned_points,
            total_points=total_points,
            percentage=percentage,
            passed=passed,
            answers_data=results_breakdown
        )

        # Notify user
        if passed:
            Notification.objects.create(
                user=request.user,
                title=f"Félicitations ! Évaluation réussie : {quiz.title}",
                message=f"Vous avez obtenu {percentage}% au quiz '{quiz.title}'.",
                notification_type=Notification.Type.QUIZ_PASSED
            )

        # Check certification completion if final exam or certification-level evaluation passed
        certificate_issued = False
        certificate_code = None
        cert = quiz.certification or (quiz.module.certification if quiz.module else None)

        if cert and passed:
            certificate_code = self._try_issue_certificate(request, cert)
            certificate_issued = certificate_code is not None

        return Response({
            "attempt_id": attempt.id,
            "score": earned_points,
            "total_points": total_points,
            "percentage": percentage,
            "passed": passed,
            "pass_percentage": quiz.pass_percentage,
            "results_breakdown": results_breakdown,
            "certificate_issued": certificate_issued,
            "certificate_code": certificate_code
        })


    @staticmethod
    def _try_issue_certificate(request, cert):
        """
        Délivre le certificat si :
          1. toutes les vidéos de la certification sont terminées ;
          2. tous les quiz de la certification (modules + examen final) sont réussis.
        Retourne le numéro du certificat, ou None si les conditions ne sont pas remplies.
        """
        user = request.user
        total_vids = Video.objects.filter(chapter__module__certification=cert).count()
        completed_vids = VideoProgress.objects.filter(
            user=user, video__chapter__module__certification=cert, is_completed=True
        ).count()
        if total_vids == 0 or completed_vids < total_vids:
            return None

        from django.db.models import Q
        cert_quizzes = Quiz.objects.filter(Q(certification=cert) | Q(module__certification=cert)).distinct()
        best_scores = []
        final_exam_score = None
        for q in cert_quizzes:
            best = QuizAttempt.objects.filter(user=user, quiz=q, passed=True).order_by('-percentage').first()
            if not best:
                return None
            best_scores.append(best.percentage)
            if q.quiz_type == Quiz.QuizType.FINAL_EXAM:
                final_exam_score = best.percentage

        if final_exam_score is not None:
            final_score = final_exam_score
        elif best_scores:
            final_score = round(sum(best_scores) / len(best_scores), 1)
        else:
            final_score = 100.0

        certif_obj, created = Certificate.objects.get_or_create(
            user=user, certification=cert, defaults={'final_score': final_score}
        )
        verify_base = f"{request.scheme}://{request.get_host()}/verify"
        if created or 'localhost' in (certif_obj.qr_code_data_uri or '') or not certif_obj.qr_code_data_uri:
            certif_obj.generate_qr_code(base_url=verify_base)
            certif_obj.save()

        if created:
            Notification.objects.create(
                user=user,
                title=f"Certificat Obtenu : {cert.title}",
                message=f"Félicitations ! Votre certificat pour '{cert.title}' est disponible avec le numéro unique {certif_obj.certificate_code}.",
                notification_type=Notification.Type.CERTIFICATE_ISSUED,
                link_url="/certificates"
            )
        return certif_obj.certificate_code


class AdminQuizPdfPreviewView(APIView):
    """Lit un PDF de quiz et renvoie les questions reconnues (aucun enregistrement)."""
    permission_classes = [IsAdminUserPermission]
    MAX_BYTES = 4 * 1024 * 1024  # limite des requêtes Vercel : 4,5 Mo

    def post(self, request):
        from .pdf_import import extract_text, parse_quiz_text
        upload = request.FILES.get('file')
        if not upload:
            return Response({"error": "Aucun fichier PDF reçu."}, status=status.HTTP_400_BAD_REQUEST)
        if not upload.name.lower().endswith('.pdf'):
            return Response({"error": "Le fichier doit être un PDF."}, status=status.HTTP_400_BAD_REQUEST)
        if upload.size > self.MAX_BYTES:
            return Response({"error": "PDF trop volumineux (4 Mo maximum)."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            text = extract_text(upload)
        except Exception:
            return Response({"error": "Impossible de lire ce PDF (fichier protégé ou endommagé)."},
                            status=status.HTTP_400_BAD_REQUEST)
        if not text.strip():
            return Response({"error": "Ce PDF ne contient pas de texte lisible (probablement une image scannée)."},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response(parse_quiz_text(text))


class AdminQuizImportView(APIView):
    """Ajoute en une seule fois les questions (et leurs réponses) validées dans l'aperçu."""
    permission_classes = [IsAdminUserPermission]

    def post(self, request, pk):
        from django.db import transaction
        quiz = get_object_or_404(Quiz, pk=pk)
        items = request.data.get('questions') or []
        if not isinstance(items, list) or not items:
            return Response({"error": "Aucune question à importer."}, status=status.HTTP_400_BAD_REQUEST)

        cleaned = []
        for idx, item in enumerate(items, start=1):
            text = str(item.get('text') or '').strip()
            choices = [c for c in (item.get('choices') or []) if str(c.get('text') or '').strip()]
            correct = [c for c in choices if c.get('is_correct')]
            if not text or len(choices) < 2 or len(correct) != 1:
                return Response({"error": f"Question {idx} invalide : un énoncé, au moins deux options et une seule bonne réponse sont requis."},
                                status=status.HTTP_400_BAD_REQUEST)
            try:
                points = max(1, int(item.get('points') or 1))
            except (TypeError, ValueError):
                points = 1
            cleaned.append((text, str(item.get('explanation') or '').strip(), points, choices))

        start_order = (quiz.questions.order_by('-order').values_list('order', flat=True).first() or 0) + 1
        with transaction.atomic():
            for offset, (text, explanation, points, choices) in enumerate(cleaned):
                question = Question.objects.create(
                    quiz=quiz, text=text, explanation=explanation, points=points, order=start_order + offset
                )
                Choice.objects.bulk_create([
                    Choice(question=question, text=str(c['text']).strip()[:500], is_correct=bool(c.get('is_correct')))
                    for c in choices
                ])
            AuditLog.objects.create(
                user=request.user,
                action=f"Import PDF de {len(cleaned)} question(s) dans le quiz « {quiz.title} »"[:255],
                target_model="Quiz",
                target_id=str(quiz.id),
                details=f"{len(cleaned)} question(s) ajoutée(s) depuis un PDF.",
            )
        return Response({"imported": len(cleaned)}, status=status.HTTP_201_CREATED)


# Admin Quiz ViewSets
class AdminQuizViewSet(viewsets.ModelViewSet):
    queryset = Quiz.objects.all().order_by('id')
    serializer_class = AdminQuizSerializer
    permission_classes = [IsAdminUserPermission]


class AdminQuestionViewSet(viewsets.ModelViewSet):
    queryset = Question.objects.all().order_by('order', 'id')
    serializer_class = AdminQuestionSerializer
    permission_classes = [IsAdminUserPermission]


class AdminChoiceViewSet(viewsets.ModelViewSet):
    queryset = Choice.objects.all().order_by('id')
    serializer_class = AdminChoiceSerializer
    permission_classes = [IsAdminUserPermission]
