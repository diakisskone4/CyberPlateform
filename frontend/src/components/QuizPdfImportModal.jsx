import React, { useState } from 'react';
import { FileText, Upload, X, AlertCircle, CheckCircle, Loader2, AlertTriangle } from 'lucide-react';
import { learningAPI } from '../api';

const LETTERS = 'ABCDEFGH';

const FORMAT_EXAMPLE = `1. Quel port utilise HTTPS ? (2 points)
A) 80
B) 443 *
C) 22
Explication : HTTPS utilise le port 443.

2. Que signifie SOC ?
A) Security Operations Center
B) System On Chip
Réponse : A`;

// Import de questions depuis un PDF : lecture, aperçu modifiable, puis enregistrement.
const QuizPdfImportModal = ({ quiz, onClose, onImported }) => {
  const [step, setStep] = useState('select'); // select | preview
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [questions, setQuestions] = useState([]);
  const [warnings, setWarnings] = useState([]);

  const errorText = (err, fallback) => err.response?.data?.error || fallback;

  const handleFile = async (file) => {
    if (!file) return;
    setError('');
    if (!file.name.toLowerCase().endsWith('.pdf')) {
      setError('Choisissez un fichier PDF.');
      return;
    }
    if (file.size > 4 * 1024 * 1024) {
      setError('PDF trop volumineux (4 Mo maximum).');
      return;
    }
    setLoading(true);
    try {
      const res = await learningAPI.previewQuizPdf(file);
      setQuestions((res.data.questions || []).map((q) => ({ ...q, include: q.is_valid })));
      setWarnings(res.data.warnings || []);
      setStep('preview');
    } catch (err) {
      setError(errorText(err, "Impossible de lire ce PDF."));
    } finally {
      setLoading(false);
    }
  };

  const updateQuestion = (index, patch) => {
    setQuestions((prev) => prev.map((q, i) => {
      if (i !== index) return q;
      const next = { ...q, ...patch };
      const valid = next.text.trim() && next.choices.length >= 2 && next.choices.filter((c) => c.is_correct).length === 1;
      return { ...next, is_valid: Boolean(valid) };
    }));
  };

  const setCorrect = (qIndex, cIndex) => {
    const q = questions[qIndex];
    const choices = q.choices.map((c, i) => ({ ...c, is_correct: i === cIndex }));
    updateQuestion(qIndex, { choices, include: true });
  };

  const selected = questions.filter((q) => q.include && q.is_valid);

  const handleImport = async () => {
    if (!selected.length) return;
    setLoading(true);
    setError('');
    try {
      const payload = selected.map(({ text, points, explanation, choices }) => ({ text, points, explanation, choices }));
      const res = await learningAPI.importQuizQuestions(quiz.id, payload);
      onImported(res.data.imported);
    } catch (err) {
      setError(errorText(err, "L'import a échoué. Réessayez."));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-md">
      <div className="glass-card rounded-3xl border border-slate-700 max-w-3xl w-full max-h-[90vh] flex flex-col">
        {/* En-tête */}
        <div className="p-6 border-b border-slate-800 flex items-start justify-between gap-4">
          <div>
            <h3 className="font-heading font-bold text-lg text-white flex items-center gap-2">
              <FileText className="w-5 h-5 text-purple-400" />
              Importer des questions depuis un PDF
            </h3>
            <p className="text-xs text-slate-400 mt-1">Dans : <strong className="text-slate-200">{quiz.title}</strong></p>
          </div>
          <button type="button" onClick={onClose} className="p-2 text-slate-400 hover:text-white" aria-label="Fermer">
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="p-6 overflow-y-auto space-y-4 text-xs">
          {error && (
            <div className="p-3 rounded-xl bg-red-500/10 border border-red-500/30 text-red-300 flex items-start gap-2">
              <AlertCircle className="w-4 h-4 shrink-0" />{error}
            </div>
          )}

          {step === 'select' && (
            <>
              <label className={`block rounded-2xl border-2 border-dashed border-slate-700 hover:border-purple-400/60 bg-slate-950/40 p-8 text-center cursor-pointer transition-colors ${loading ? 'opacity-60 pointer-events-none' : ''}`}>
                <input type="file" accept="application/pdf,.pdf" className="hidden" onChange={(e) => handleFile(e.target.files?.[0])} />
                {loading ? (
                  <Loader2 className="w-8 h-8 text-purple-400 mx-auto animate-spin" />
                ) : (
                  <Upload className="w-8 h-8 text-purple-400 mx-auto" />
                )}
                <p className="text-sm font-semibold text-white mt-3">{loading ? 'Lecture du PDF…' : 'Choisir un fichier PDF'}</p>
                <p className="text-slate-500 mt-1">4 Mo maximum. Le PDF doit contenir du texte (pas une image scannée).</p>
              </label>

              <div className="rounded-2xl bg-slate-900/70 border border-slate-800 p-4 space-y-2">
                <p className="font-semibold text-slate-200">Format attendu dans le PDF</p>
                <pre className="font-mono text-[11px] text-cyan-200 whitespace-pre-wrap leading-relaxed">{FORMAT_EXAMPLE}</pre>
                <ul className="text-slate-400 space-y-1 list-disc pl-4">
                  <li>Questions numérotées : <code>1.</code>, <code>1)</code> ou <code>Question 1 :</code></li>
                  <li>Options : <code>A)</code>, <code>a.</code>, <code>B -</code> … (jusqu'à H)</li>
                  <li>Bonne réponse : <code>*</code> ou <code>✓</code> après l'option, ou une ligne <code>Réponse : B</code></li>
                  <li>Points (facultatif, 1 par défaut) : <code>(2 points)</code>, <code>[3 pts]</code> ou une ligne <code>Points : 2</code></li>
                  <li>Explication (facultative) : une ligne <code>Explication : …</code></li>
                </ul>
              </div>
            </>
          )}

          {step === 'preview' && (
            <>
              <div className="flex flex-wrap items-center gap-3">
                <span className="badge-cyan text-[11px]">{questions.length} question(s) trouvée(s)</span>
                <span className="text-emerald-400 font-semibold">{selected.length} prête(s) à importer</span>
              </div>

              {warnings.length > 0 && (
                <div className="p-3 rounded-xl bg-amber-500/10 border border-amber-500/30 text-amber-200 space-y-1">
                  <div className="flex items-center gap-2 font-semibold"><AlertTriangle className="w-4 h-4" /> À vérifier</div>
                  {warnings.map((w) => <p key={w}>• {w}</p>)}
                  <p className="text-amber-300/80">Cliquez sur la bonne option d'une question pour la corriger.</p>
                </div>
              )}

              <div className="space-y-3">
                {questions.map((q, qi) => (
                  <div
                    key={qi}
                    className={`p-4 rounded-xl border space-y-3 ${q.is_valid ? 'bg-slate-900/60 border-slate-800' : 'bg-amber-950/20 border-amber-500/40'} ${!q.include ? 'opacity-50' : ''}`}
                  >
                    <div className="flex items-start gap-3">
                      <input
                        type="checkbox"
                        checked={q.include}
                        disabled={!q.is_valid}
                        onChange={(e) => updateQuestion(qi, { include: e.target.checked })}
                        className="mt-1 cursor-pointer"
                        aria-label="Importer cette question"
                      />
                      <div className="flex-1 space-y-2">
                        <p className="font-semibold text-white text-sm">{qi + 1}. {q.text}</p>
                        <div className="space-y-1.5">
                          {q.choices.map((c, ci) => (
                            <button
                              type="button"
                              key={ci}
                              onClick={() => setCorrect(qi, ci)}
                              className={`w-full text-left flex items-center gap-2 px-3 py-1.5 rounded-lg border transition-colors ${c.is_correct ? 'border-emerald-500/50 bg-emerald-500/10 text-emerald-300' : 'border-slate-800 text-slate-300 hover:border-slate-600'}`}
                            >
                              {c.is_correct ? <CheckCircle className="w-3.5 h-3.5 shrink-0" /> : <span className="w-3.5 h-3.5 rounded-full border border-slate-600 shrink-0" />}
                              <span className="font-mono text-slate-500">{LETTERS[ci]})</span> {c.text}
                            </button>
                          ))}
                          {q.choices.length < 2 && <p className="text-amber-300">Moins de deux options trouvées : question ignorée.</p>}
                        </div>
                        {q.explanation && <p className="text-slate-400 font-mono">Explication : {q.explanation}</p>}
                      </div>
                      <label className="flex items-center gap-1.5 text-slate-400 shrink-0">
                        <input
                          type="number"
                          min="1"
                          value={q.points}
                          onChange={(e) => updateQuestion(qi, { points: Math.max(1, Number(e.target.value) || 1) })}
                          className="w-14 px-2 py-1 rounded-lg bg-slate-900 border border-slate-700 text-white"
                        />
                        pt
                      </label>
                    </div>
                  </div>
                ))}
              </div>
            </>
          )}
        </div>

        {/* Pied */}
        <div className="p-5 border-t border-slate-800 flex justify-between gap-2">
          {step === 'preview' ? (
            <button type="button" onClick={() => { setStep('select'); setQuestions([]); setWarnings([]); setError(''); }} className="btn-secondary text-xs px-3 py-1.5">
              Choisir un autre PDF
            </button>
          ) : <span />}
          <div className="flex gap-2">
            <button type="button" onClick={onClose} className="btn-secondary text-xs px-3 py-1.5">Annuler</button>
            {step === 'preview' && (
              <button
                type="button"
                onClick={handleImport}
                disabled={loading || !selected.length}
                className="btn-cyber text-xs px-4 py-1.5 disabled:opacity-50 flex items-center gap-2"
              >
                {loading && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                Ajouter {selected.length} question(s)
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default QuizPdfImportModal;
