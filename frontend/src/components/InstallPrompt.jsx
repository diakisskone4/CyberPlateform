import React, { useEffect, useState } from 'react';
import { Download, Share, PlusSquare, X } from 'lucide-react';

// Invite à installer l'application (PWA).
// - Android / Chrome / Edge (PC, tablette) : bouton qui ouvre la boîte d'installation native.
// - iPhone / iPad (Safari) : pas d'installation automatique possible, on affiche la marche à suivre.

const DISMISS_KEY = 'cwta_install_dismissed_at';
const DISMISS_DAYS = 14;

const isStandalone = () =>
  window.matchMedia('(display-mode: standalone)').matches || window.navigator.standalone === true;

const isIOS = () =>
  /iphone|ipad|ipod/i.test(navigator.userAgent) ||
  (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1); // iPadOS

const recentlyDismissed = () => {
  const at = Number(localStorage.getItem(DISMISS_KEY) || 0);
  return at && Date.now() - at < DISMISS_DAYS * 24 * 3600 * 1000;
};

const InstallPrompt = () => {
  const [deferredPrompt, setDeferredPrompt] = useState(null);
  const [showIOS, setShowIOS] = useState(false);
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    if (isStandalone() || recentlyDismissed()) return;

    const onBeforeInstall = (e) => {
      e.preventDefault();
      setDeferredPrompt(e);
      setVisible(true);
    };
    const onInstalled = () => setVisible(false);

    window.addEventListener('beforeinstallprompt', onBeforeInstall);
    window.addEventListener('appinstalled', onInstalled);

    if (isIOS()) {
      setShowIOS(true);
      setVisible(true);
    }

    return () => {
      window.removeEventListener('beforeinstallprompt', onBeforeInstall);
      window.removeEventListener('appinstalled', onInstalled);
    };
  }, []);

  const dismiss = () => {
    localStorage.setItem(DISMISS_KEY, String(Date.now()));
    setVisible(false);
  };

  const install = async () => {
    if (!deferredPrompt) return;
    deferredPrompt.prompt();
    const { outcome } = await deferredPrompt.userChoice;
    setDeferredPrompt(null);
    if (outcome === 'accepted') setVisible(false);
  };

  if (!visible) return null;

  return (
    <div className="fixed bottom-4 left-4 right-4 sm:left-auto sm:right-6 sm:max-w-sm z-[60] print:hidden">
      <div className="glass-card rounded-2xl border border-cyan-500/40 bg-slate-950/95 p-4 shadow-2xl shadow-cyan-500/10">
        <div className="flex items-start gap-3">
          <img src="/icons/icon-192.png" alt="" className="w-11 h-11 rounded-xl shrink-0" />
          <div className="flex-1 min-w-0">
            <p className="text-sm font-bold text-white">Installer Cyber WTA</p>
            {showIOS ? (
              <p className="text-xs text-slate-300 mt-1 leading-relaxed">
                Touchez <Share className="inline w-3.5 h-3.5 text-cyan-400 -mt-0.5" /> <strong>Partager</strong> dans Safari,
                puis <PlusSquare className="inline w-3.5 h-3.5 text-cyan-400 -mt-0.5" /> <strong>Sur l'écran d'accueil</strong>.
              </p>
            ) : (
              <p className="text-xs text-slate-300 mt-1">
                Accédez à vos formations comme une application, depuis votre écran d'accueil ou votre bureau.
              </p>
            )}
            {!showIOS && (
              <button onClick={install} className="btn-cyber text-xs px-4 py-2 mt-3 inline-flex items-center gap-2">
                <Download className="w-4 h-4" />
                Installer l'application
              </button>
            )}
          </div>
          <button onClick={dismiss} className="p-1 text-slate-500 hover:text-white" aria-label="Fermer">
            <X className="w-4 h-4" />
          </button>
        </div>
      </div>
    </div>
  );
};

export default InstallPrompt;
