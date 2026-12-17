"""Process-local conversation state; never persists business facts or credentials."""
from collections import deque
import re
import time


class ConversationContext:
    HISTORY_LIMIT = 8
    CANDIDATE_TTL = 300
    TRIAL_CONTEXT_LIMIT = 200

    def __init__(self, clock=None):
        self.clock = clock or time.monotonic
        self.histories = {}
        self.pending = {}
        self.trial_states = set()

    def clear(self, state):
        self.histories.pop(state, None)
        self.pending.pop(state, None)
        self.trial_states.discard(state)

    def activate(self, state, trial=False):
        # A change of data source or scope invalidates prior context for this ID.
        for old in tuple(self.histories):
            if old[0] == state[0] and old != state:
                self.clear(old)
        if trial and state not in self.trial_states:
            if len(self.trial_states) >= self.TRIAL_CONTEXT_LIMIT:
                oldest = next(key for key in self.histories if key in self.trial_states)
                self.clear(oldest)
            self.trial_states.add(state)
        elif not trial:
            self.trial_states.discard(state)
        self.histories.setdefault(state, deque(maxlen=self.HISTORY_LIMIT))

    def history(self, state):
        return [dict(item) for item in self.histories.get(state, ())]

    def select(self, state, message):
        """Consume one pending choice. Return original, confirmed ID, local error."""
        choice = self.pending.pop(state, None)
        if not re.fullmatch(r'[0-9]+', message):
            return message, None, None
        if not choice or self.clock() - choice[2] >= self.CANDIDATE_TTL:
            return message, None, 'Pilihan produk tidak tersedia atau kedaluwarsa. Silakan ulangi pertanyaan produk.'
        if not re.fullmatch(r'[1-5]', message) or int(message) > len(choice[1]):
            self.pending[state] = choice
            return message, None, 'Nomor pilihan tidak valid. Pilih nomor kandidat yang tersedia.'
        return choice[0], choice[1][int(message)-1], None

    def remember(self, state, original, confirmed, result, answer):
        self.pending.pop(state, None)
        status = result.get('status')
        if status not in ('ready', 'needs_clarification'):
            return
        self.histories.setdefault(state, deque(maxlen=self.HISTORY_LIMIT))
        if status == 'needs_clarification' and result.get('needs_clarification'):
            candidates = result.get('candidates', [])[:5]
            ids = tuple(c.get('product_id') for c in candidates)
            if ids and all(isinstance(x, str) and x.strip() for x in ids) and len(set(ids)) == len(ids):
                self.pending[state] = (original, ids, self.clock())
        self.histories[state].append({'role': 'user', 'content': confirmed if confirmed and status == 'ready' else original})
        self.histories[state].append({'role': 'assistant', 'content': answer})
