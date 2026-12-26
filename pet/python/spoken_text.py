"""Turn a written reply into words to say: no Markdown, emoji or symbol names."""
import re
import unicodedata

_HOUR = re.compile(r'\b([01]?\d|2[0-3]):([0-5]\d)(?::[0-5]\d)?(?:\s*([ap])\.?\s?m\b\.?)?', re.I)
_MERIDIEM = re.compile(r'\b(\d{1,2})\s*([ap])\.?\s?m\b\.?', re.I)
# Words written in capitals; real initials such as GPU or USB are still spelled.
_SHOUTED = re.compile(r'\b(?:[BCDFGHJKLMNÑPQRSTVWXYZ][AEIOUÁÉÍÓÚ][A-ZÑ]|(?=\w*[AEIOU])[A-ZÁÉÍÓÚÑ]{5,})\b')
# English names spelled the way they sound in Spanish.
_NAMES = {
    'spotify': 'espótifai', 'discord': 'díscord', 'whatsapp': 'guátsap', 'youtube': 'yutub', 'gmail': 'yimeil',
    'google': 'gúgol', 'steam': 'estim', 'email': 'ímeil', 'bluetooth': 'blútuz', 'wifi': 'uáifai', 'wi-fi': 'uáifai',
    'netflix': 'nétflix', 'openclaw': 'ópen clo', 'ollama': 'olama', 'proxmox': 'próxmox', 'dayver': 'dáiver',
    'github': 'guítjab', 'notion': 'nóushon', 'tiktok': 'tictoc', 'uber': 'úber', 'playlist': 'pléilist',
    'online': 'onláin', 'claude': 'clod',
}
_NAME = re.compile(r'\b(?:' + '|'.join(_NAMES) + r')\b', re.I)
_KEEP = set('.,;:?!¿¡()%$€+=°\'"')


def _part(letter, hour):
    if letter.lower() == 'a':
        return ' de la mañana'
    return ' de la noche' if 8 <= hour <= 11 else ' de la tarde'


def _hour(match):
    hour, minute, letter = int(match[1]), int(match[2]), match[3]
    said = str(hour) + (f' y {minute}' if minute else '' if letter else ' en punto')
    return said + (_part(letter, hour) if letter else '')


def spoken_text(text, respell=True):
    text = unicodedata.normalize('NFC', text)
    text = re.sub(r'^\s*(?:#{1,6}\s+|>\s+|[-*•+]\s+)', '', text, flags=re.M)
    if respell:
        text = _NAME.sub(lambda m: _NAMES[m[0].lower()], text)
    text = _SHOUTED.sub(lambda m: m[0].lower(), text)
    text = _HOUR.sub(_hour, text)
    text = _MERIDIEM.sub(lambda m: m[1] + _part(m[2], int(m[1])), text)
    text = text.replace('…', '.').replace('&', ' y ')
    text = re.sub(r'\s[-–—]+\s|[–—|]', ', ', text)
    text = re.sub(r'\.{2,}', '.', text)
    text = ''.join(c if c.isalnum() or c.isspace() or c in _KEEP or unicodedata.category(c) == 'Mn' and c != '\ufe0f'
                   else ' ' for c in text)
    text = re.sub(r'\s+([.,;:?!)])', r'\1', text)
    text = re.sub(r'([,;:])(?:\s*[,;:])+', r'\1', text)
    return re.sub(r'\s+', ' ', text).strip()
