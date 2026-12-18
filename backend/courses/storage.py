"""
Stockage des vidéos de la plateforme.

Le backend gère un espace de stockage vidéo avec un quota fixe (20 Go par
défaut, variable VIDEO_STORAGE_QUOTA_GB). Les fichiers sont physiquement
conservés dans le bucket Cloudflare R2, car les fonctions Vercel n'ont pas de
disque persistant ; Django contrôle tout :
  - il délivre les autorisations d'envoi (admins uniquement),
  - il refuse un envoi qui dépasserait le quota,
  - il supprime le fichier quand la vidéo est supprimée.
"""
import os
import logging

logger = logging.getLogger(__name__)

R2_ENV_KEYS = ('R2_ACCOUNT_ID', 'R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'R2_BUCKET', 'R2_PUBLIC_URL')

GB = 1024 ** 3


def get_quota_bytes():
    try:
        quota_gb = float(os.environ.get('VIDEO_STORAGE_QUOTA_GB', '20'))
    except ValueError:
        quota_gb = 20.0
    return int(quota_gb * GB)


def get_r2_config():
    """Retourne (config, liste des variables manquantes)."""
    cfg = {k: os.environ.get(k, '').strip() for k in R2_ENV_KEYS}
    return cfg, [k for k, v in cfg.items() if not v]


def get_r2_client(cfg):
    import boto3
    from botocore.config import Config
    return boto3.client(
        's3',
        endpoint_url=f"https://{cfg['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",
        aws_access_key_id=cfg['R2_ACCESS_KEY_ID'],
        aws_secret_access_key=cfg['R2_SECRET_ACCESS_KEY'],
        region_name='auto',
        config=Config(signature_version='s3v4'),
    )


def get_usage(cfg, client=None):
    """Espace utilisé : (octets, nombre de fichiers)."""
    s3 = client or get_r2_client(cfg)
    total_bytes, object_count = 0, 0
    for page in s3.get_paginator('list_objects_v2').paginate(Bucket=cfg['R2_BUCKET']):
        for obj in page.get('Contents', []):
            total_bytes += obj['Size']
            object_count += 1
    return total_bytes, object_count


def key_from_public_url(url, cfg):
    """Clé du fichier dans le bucket, ou None si l'URL n'est pas une vidéo stockée chez nous."""
    base = cfg['R2_PUBLIC_URL'].rstrip('/') + '/'
    if url and url.startswith(base):
        return url[len(base):]
    return None


def delete_video_file(url):
    """Supprime le fichier d'une vidéo stockée (sans effet pour un lien externe)."""
    cfg, missing = get_r2_config()
    if missing:
        return False
    key = key_from_public_url(url, cfg)
    if not key:
        return False
    try:
        get_r2_client(cfg).delete_object(Bucket=cfg['R2_BUCKET'], Key=key)
        return True
    except Exception:  # la suppression en base ne doit jamais échouer à cause du stockage
        logger.exception("Suppression du fichier vidéo impossible : %s", key)
        return False
