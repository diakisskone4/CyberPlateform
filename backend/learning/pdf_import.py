"""
Import de questions de quiz depuis un PDF.

Format reconnu (souple) :

    1. Quel port utilise HTTPS ? (2 points)
    A) 80
    B) 443 *
    C) 22
    Explication : HTTPS utilise le port 443 par défaut.

    Question 2 : Que signifie SOC ?
    a. Security Operations Center
    b. System On Chip
    Réponse : A

- Question : numéro suivi de « . », « ) », « - » ou « : » (ou « Question 2 : »).
- Options : lettre A à H suivie de « ) », « . », « - » ou « : ».
- Bonne réponse : « * », « ✓ », « ✔ », « (x) » ou « (correct) » sur l'option,
  ou une ligne « Réponse : B » / « Bonne réponse : B ».
- Points (facultatif, 1 par défaut) : « (2 points) », « (2 pts) », « [2 pts] »
  dans l'énoncé, ou une ligne « Points : 2 ».
- Explication (facultative) : ligne « Explication : … ».
"""
import io
import re
import unicodedata

LETTERS = 'ABCDEFGH'

RE_QUESTION = re.compile(r'^(?:(?:question|q)\s*(\d{1,3})\s*[.):\-–]?|(\d{1,3})\s*[.):\-–])\s*(.*)$', re.IGNORECASE)
RE_OPTION = re.compile(r'^(?:[-•–▪]\s*)?[\(\[]?([A-Ha-h])\s*[.):\-–\]]\s*(.+)$')
RE_ANSWER = re.compile(
    r'^(?:bonne\s+r[ée]ponse|r[ée]ponse(?:\s+correcte)?|correct(?:e)?(?:\s+answer)?|answer|solution)\s*[:=]\s*'
    r'\(?([A-Ha-h])\b',
    re.IGNORECASE,
)
RE_POINTS_LINE = re.compile(r'^(?:points?|pts?|bar[èe]me)\s*[:=]\s*(\d+(?:[.,]\d+)?)', re.IGNORECASE)
RE_POINTS_INLINE = re.compile(r'[\(\[]\s*(\d+(?:[.,]\d+)?)\s*(?:points?|pts?)\s*[\)\]]', re.IGNORECASE)
RE_EXPLANATION = re.compile(r'^(?:explication|justification|explanation|commentaire)\s*[:=]\s*(.*)$', re.IGNORECASE)
RE_CORRECT_MARK = re.compile(r'(?:\s*(?:\*+|✓|✔|☑|\((?:x|correct|bonne\s+r[ée]ponse)\)|\[(?:x|correct)\]))\s*$', re.IGNORECASE)
RE_LEADING_MARK = re.compile(r'^(?:\*|✓|✔|☑)\s*')
RE_NOISE = re.compile(r'^(?:page\s*\d+(?:\s*(?:/|sur|of)\s*\d+)?|\d+\s*/\s*\d+)$', re.IGNORECASE)


def extract_text(file_obj):
    """Texte brut d'un PDF (toutes les pages)."""
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(file_obj.read()))
    return '\n'.join((page.extract_text() or '') for page in reader.pages)


def _clean(line):
    line = unicodedata.normalize('NFKC', line).replace('\u00a0', ' ')
    return re.sub(r'\s+', ' ', line).strip()


def _points(value):
    try:
        return max(1, round(float(value.replace(',', '.'))))
    except (TypeError, ValueError):
        return 1


def parse_quiz_text(text):
    """Analyse le texte et retourne {"questions": [...], "warnings": [...]}."""
    questions = []
    current = None
    mode = 'question'  # question | choice | explanation

    def finish():
        if current is not None:
            questions.append(current)

    for raw in (text or '').splitlines():
        line = _clean(raw)
        if not line or RE_NOISE.match(line):
            continue

        m_answer = RE_ANSWER.match(line)
        m_points = RE_POINTS_LINE.match(line)
        m_expl = RE_EXPLANATION.match(line)
        m_option = RE_OPTION.match(line)
        m_question = RE_QUESTION.match(line)

        if current is not None and m_answer:
            current['answer_letter'] = m_answer.group(1).upper()
            mode = 'question' if not current['choices'] else 'choice'
            continue
        if current is not None and m_points:
            current['points'] = _points(m_points.group(1))
            continue
        if current is not None and m_expl:
            current['explanation'] = m_expl.group(1)
            mode = 'explanation'
            continue
        if current is not None and m_option and mode != 'explanation':
            body = m_option.group(2)
            is_correct = bool(RE_CORRECT_MARK.search(body) or RE_LEADING_MARK.match(body))
            body = RE_LEADING_MARK.sub('', RE_CORRECT_MARK.sub('', body)).strip()
            current['choices'].append({'letter': m_option.group(1).upper(), 'text': body, 'is_correct': is_correct})
            mode = 'choice'
            continue
        if m_question and m_question.group(3):
            finish()
            q_text = m_question.group(3)
            points = 1
            m_inline = RE_POINTS_INLINE.search(q_text)
            if m_inline:
                points = _points(m_inline.group(1))
                q_text = RE_POINTS_INLINE.sub('', q_text).strip()
            current = {'text': q_text, 'points': points, 'explanation': '', 'choices': [], 'answer_letter': None}
            mode = 'question'
            continue

        # Ligne de continuation (texte coupé sur plusieurs lignes dans le PDF)
        if current is None:
            continue
        if mode == 'explanation':
            current['explanation'] = (current['explanation'] + ' ' + line).strip()
        elif mode == 'choice' and current['choices']:
            last = current['choices'][-1]
            if RE_CORRECT_MARK.search(line):
                last['is_correct'] = True
                line = RE_CORRECT_MARK.sub('', line).strip()
            last['text'] = (last['text'] + ' ' + line).strip()
        else:
            m_inline = RE_POINTS_INLINE.search(line)
            if m_inline:
                current['points'] = _points(m_inline.group(1))
                line = RE_POINTS_INLINE.sub('', line).strip()
            current['text'] = (current['text'] + ' ' + line).strip()
    finish()

    # Résolution de la bonne réponse et contrôles
    result, warnings = [], []
    for idx, q in enumerate(questions, start=1):
        if q['answer_letter']:
            for c in q['choices']:
                c['is_correct'] = c['letter'] == q['answer_letter']
        correct = [c for c in q['choices'] if c['is_correct']]
        if len(correct) > 1:
            for c in correct[1:]:
                c['is_correct'] = False
            warnings.append(f"Question {idx} : plusieurs bonnes réponses marquées, seule la première est gardée.")
        issues = []
        if len(q['choices']) < 2:
            issues.append("moins de deux options de réponse")
        if not any(c['is_correct'] for c in q['choices']):
            issues.append("bonne réponse non trouvée")
        if issues:
            warnings.append(f"Question {idx} : {', '.join(issues)}.")
        result.append({
            'text': q['text'],
            'points': q['points'],
            'explanation': q['explanation'],
            'choices': [{'text': c['text'], 'is_correct': c['is_correct']} for c in q['choices']],
            'is_valid': not issues,
        })
    if not result:
        warnings.append(
            "Aucune question reconnue. Vérifiez que le PDF contient du texte (pas une image scannée) "
            "et que les questions sont numérotées (1. … ) avec des options A) B) C)."
        )
    return {'questions': result, 'warnings': warnings}
