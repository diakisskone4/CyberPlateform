import React, { useState } from 'react';
import { Award, Printer, Check, Copy, Lock } from 'lucide-react';

// Certificat de réussite White Tech Academy.
// Mise en page inspirée du modèle fourni (fond clair, angles rouges, bandeau
// sombre), aux couleurs et au nom de l'académie : le certificat atteste la
// réussite d'une formation de la plateforme, pas une certification d'éditeur.

const RED = '#d71f26';
const DARK = '#2f363d';

// Toutes les tailles sont en "cqw" (pourcentage de la largeur du certificat)
// pour que le rendu soit identique à l'écran, sur mobile et à l'impression.
const cq = (n) => `${n}cqw`;

const ShieldLock = ({ size, color = RED }) => (
  <svg viewBox="0 0 100 116" style={{ width: size, height: 'auto' }} aria-hidden="true">
    <defs>
      <linearGradient id="shieldGrad" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0%" stopColor="#ef4444" />
        <stop offset="100%" stopColor="#8b0d12" />
      </linearGradient>
    </defs>
    <path d="M50 2 L96 18 V54 C96 84 76 104 50 114 C24 104 4 84 4 54 V18 Z" fill="#9aa1a8" />
    <path d="M50 9 L89 23 V54 C89 80 72 97 50 106 C28 97 11 80 11 54 V23 Z" fill={color === RED ? 'url(#shieldGrad)' : color} />
    <rect x="34" y="52" width="32" height="26" rx="4" fill="#fff" />
    <path d="M40 52 V44 C40 31 60 31 60 44 V52" stroke="#fff" strokeWidth="6" fill="none" />
    <circle cx="50" cy="63" r="4" fill={RED} />
    <rect x="48" y="63" width="4" height="9" fill={RED} />
  </svg>
);

const CertificateView = ({ certificate }) => {
  const [copied, setCopied] = useState(false);

  if (!certificate) return null;

  const verificationUrl = `${window.location.origin}/verify/${certificate.certificate_code}`;
  const issueDate = certificate.issue_date
    ? new Date(certificate.issue_date).toLocaleDateString('fr-FR', { day: '2-digit', month: 'long', year: 'numeric' })
    : '';

  const handleCopyLink = () => {
    navigator.clipboard.writeText(verificationUrl);
    setCopied(true);
    setTimeout(() => setCopied(false), 2500);
  };

  return (
    <div className="space-y-6">
      {/* Barre d'actions */}
      <div className="flex flex-wrap items-center justify-between gap-4 p-4 rounded-xl bg-slate-900/60 border border-slate-800 print:hidden">
        <div className="flex items-center gap-2">
          <Award className="w-5 h-5 text-emerald-400" />
          <span className="text-xs font-mono text-slate-300">
            Identifiant : <strong className="text-cyan-400">{certificate.certificate_code}</strong>
          </span>
        </div>
        <div className="flex items-center gap-3">
          <button onClick={handleCopyLink} className="btn-secondary text-xs px-3 py-1.5">
            {copied ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
            {copied ? 'Lien copié !' : 'Partager le lien de vérification'}
          </button>
          <button onClick={() => window.print()} className="btn-cyber text-xs px-4 py-1.5 flex items-center gap-2">
            <Printer className="w-4 h-4" />
            Imprimer / Télécharger (PDF)
          </button>
        </div>
      </div>

      {/* Certificat imprimable (format 4:3) */}
      <div className="certificate-print-area" style={{ containerType: 'inline-size' }}>
        <div
          style={{
            position: 'relative',
            width: '100%',
            aspectRatio: '4 / 3',
            background: '#f7f7f5',
            border: `${cq(0.35)} solid ${RED}`,
            overflow: 'hidden',
            fontFamily: "'Inter', 'Segoe UI', Arial, sans-serif",
            color: '#1f2328',
          }}
        >
          {/* Angles rouges */}
          <div style={{ position: 'absolute', top: 0, left: 0, width: cq(10), height: cq(10), background: RED, clipPath: 'polygon(0 0, 100% 0, 0 100%)' }} />
          <div style={{ position: 'absolute', bottom: cq(14.5), right: 0, width: cq(12), height: cq(12), background: RED, clipPath: 'polygon(100% 0, 100% 100%, 0 100%)' }} />

          {/* En-tête : académie + intitulé de la formation */}
          <div style={{ position: 'absolute', top: cq(4.5), left: cq(6), display: 'flex', alignItems: 'center', gap: cq(1.2) }}>
            <ShieldLock size={cq(4.2)} />
            <div style={{ lineHeight: 1.05 }}>
              <div style={{ fontWeight: 900, fontSize: cq(3.2), color: RED, letterSpacing: '-0.02em' }}>White Tech</div>
              <div style={{ fontWeight: 700, fontSize: cq(1.5), color: DARK, letterSpacing: '0.18em' }}>ACADEMY</div>
            </div>
          </div>
          <div style={{ position: 'absolute', top: cq(4.5), right: cq(4.5), maxWidth: cq(34), border: `${cq(0.3)} solid ${RED}`, borderRadius: cq(0.4), background: '#fff', padding: `${cq(0.6)} ${cq(1.2)}`, textAlign: 'right' }}>
            <div style={{ fontSize: cq(1.1), color: RED, fontWeight: 700, letterSpacing: '0.08em' }}>CERTIFICAT DE RÉUSSITE</div>
            <div style={{ fontSize: cq(2.2), fontWeight: 900, color: RED, lineHeight: 1.1 }}>
              {certificate.certification_title}
            </div>
          </div>

          {/* Corps */}
          <div style={{ position: 'absolute', top: cq(12.5), left: cq(8), right: cq(8), textAlign: 'center' }}>
            <div style={{ fontSize: cq(1.7), fontWeight: 600, letterSpacing: '0.06em', color: '#3d444b' }}>
              CE CERTIFICAT ATTESTE QUE
            </div>
            <div style={{ fontSize: cq(4.8), fontWeight: 900, letterSpacing: '0.02em', color: '#111', margin: `${cq(1.6)} 0`, textTransform: 'uppercase', lineHeight: 1.05 }}>
              {certificate.student_name}
            </div>
            <div style={{ fontSize: cq(1.8), color: '#3d444b' }}>
              a suivi avec succès l'ensemble des modules et réussi les évaluations de la formation
            </div>
            <div style={{ fontSize: cq(3.4), fontWeight: 800, color: RED, margin: `${cq(1.2)} 0 ${cq(0.8)}`, lineHeight: 1.1 }}>
              {certificate.certification_title}
            </div>
            <div style={{ fontSize: cq(1.8), color: '#3d444b' }}>
              et se voit décerner le présent certificat de réussite.
            </div>
          </div>

          {/* Médaillon gauche */}
          <div style={{ position: 'absolute', left: cq(5), top: cq(37), width: cq(17), height: cq(17), borderRadius: '50%', border: `${cq(0.45)} solid #8b949e`, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', background: '#fff' }}>
            <div style={{ fontSize: cq(1.3), fontWeight: 800, color: RED, marginBottom: cq(0.4) }}>White Tech</div>
            <div style={{ background: RED, color: '#fff', fontWeight: 800, fontSize: cq(1.5), padding: `${cq(0.5)} ${cq(1.2)}`, borderRadius: cq(0.3), maxWidth: cq(22), textAlign: 'center', lineHeight: 1.1 }}>
              {certificate.certification_level || 'Certifié'}
            </div>
            <Lock style={{ width: cq(2.4), height: cq(2.4), color: '#8b949e', marginTop: cq(0.6) }} />
          </div>

          {/* Bouclier droit */}
          <div style={{ position: 'absolute', right: cq(5.5), top: cq(30), opacity: 0.95 }}>
            <ShieldLock size={cq(13)} />
          </div>

          {/* Signature */}
          <div style={{ position: 'absolute', left: cq(29), top: cq(47.5), width: cq(26), textAlign: 'center' }}>
            <div style={{ fontFamily: "'Brush Script MT', 'Segoe Script', cursive", fontSize: cq(3), color: '#222', lineHeight: 1 }}>
              Diakaria Koné
            </div>
            <div style={{ height: cq(0.12), background: '#9aa1a8', margin: `${cq(0.8)} 0` }} />
            <div style={{ fontSize: cq(1.45), fontWeight: 800, color: '#222' }}>DIAKARIA KONÉ</div>
            <div style={{ fontSize: cq(1.25), color: '#3d444b' }}>Directeur pédagogique, White Tech Academy</div>
          </div>

          {/* Informations du certificat */}
          <div style={{ position: 'absolute', left: cq(59), top: cq(48.5), fontSize: cq(1.45), color: '#222', display: 'grid', gridTemplateColumns: 'auto auto 1fr', columnGap: cq(1.2), rowGap: cq(0.9) }}>
            <span>Date d'obtention</span><span>:</span><span>{issueDate}</span>
            <span>Score final</span><span>:</span><span>{certificate.final_score}%</span>
            <span>ID du certificat</span><span>:</span><span style={{ fontFamily: 'monospace', fontWeight: 700 }}>{certificate.certificate_code}</span>
          </div>

          {/* Bandeau bas */}
          <div style={{ position: 'absolute', left: 0, right: 0, bottom: 0, height: cq(14.5), background: DARK, display: 'flex', alignItems: 'center' }}>
            <div style={{ position: 'absolute', left: 0, top: 0, bottom: 0, width: cq(17), background: RED, clipPath: 'polygon(0 0, 100% 0, 75% 100%, 0 100%)' }} />
            <div style={{ position: 'relative', marginLeft: cq(19), display: 'flex', alignItems: 'center', gap: cq(2) }}>
              <ShieldLock size={cq(5.5)} color="#e5e7eb" />
              <div>
                <div style={{ color: '#fff', fontWeight: 800, fontSize: cq(2.8), letterSpacing: '0.05em' }}>WHITE TECH ACADEMY</div>
                <div style={{ color: '#d1d5db', fontSize: cq(1.6), letterSpacing: '0.06em' }}>LA CYBERSÉCURITÉ, NOTRE ENGAGEMENT</div>
              </div>
            </div>
            <div style={{ position: 'absolute', right: cq(3), bottom: cq(1.2), textAlign: 'center', width: cq(22) }}>
              {certificate.qr_code_data_uri && (
                <img
                  src={certificate.qr_code_data_uri}
                  alt="QR code de vérification"
                  style={{ width: cq(9.5), height: cq(9.5), background: '#fff', padding: cq(0.4), margin: '0 auto', display: 'block', border: `${cq(0.15)} solid #111` }}
                />
              )}
              <div style={{ color: '#fff', fontSize: cq(1.05), marginTop: cq(0.5), lineHeight: 1.3 }}>
                Vérifier ce certificat :<br />
                <span style={{ wordBreak: 'break-all' }}>{window.location.host}/verify</span>
              </div>
            </div>
          </div>

          {certificate.is_revoked && (
            <div style={{ position: 'absolute', inset: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', background: 'rgba(255,255,255,0.6)' }}>
              <div style={{ transform: 'rotate(-18deg)', border: `${cq(0.6)} solid ${RED}`, color: RED, fontWeight: 900, fontSize: cq(7), padding: `${cq(1)} ${cq(3)}` }}>RÉVOQUÉ</div>
            </div>
          )}
        </div>
      </div>

      <p className="text-[11px] text-slate-500 font-mono print:hidden">
        Authenticité vérifiable publiquement sur : <span className="text-cyan-400 underline">{verificationUrl}</span>
      </p>
    </div>
  );
};

export default CertificateView;
