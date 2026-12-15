"""Executable synthetic contract. Only a trusted host calls these methods, serially."""
from dataclasses import dataclass
import hashlib
import json
import re
from uuid import uuid4


@dataclass(frozen=True)
class Entry:
    kind: str
    text: str
    sources: tuple[str, ...]


def valid_ref(key):
    return isinstance(key, str) and bool(re.fullmatch(r"[a-z][a-z0-9-]{0,31}@[1-9][0-9]{0,8}", key))


class Session:
    def __init__(self, subject, app, session):
        self.scope = (subject, app, session)
        if not all(isinstance(x, str) and x.strip() for x in self.scope):
            raise ValueError("scope")
        self.epoch = 0
        self.items = {}
        self.no_model = set()
        self.hidden = set()
        self.deleted = set()
        self.receipts = {}
        self.pending = {}

    def change(self):
        self.epoch += 1
        self.pending.clear()

    def current(self, scope, epoch):
        return self.scope == scope and type(epoch) is int and epoch == self.epoch

    def original(self, scope, epoch, key, text):
        if not self.current(scope, epoch) or not self.fresh(key, text, "user-original"):
            return "invalid"
        self.items[key] = Entry("user-original", text, ())
        self.change()
        return "added"

    def fresh(self, key, text, kind):
        if not valid_ref(key) or key in self.items or not isinstance(text, str) or not text.strip():
            return False
        name, rev = key.split("@")
        prev = self.items.get(name + "@" + str(int(rev) - 1))
        return rev == "1" or (prev is not None and prev.kind == kind and
                              name + "@" + str(int(rev) - 1) not in self.deleted)

    def available(self, key, kind, purpose):
        if not valid_ref(key) or key not in self.items or key in self.hidden:
            return False
        return self.items[key].kind == kind and (purpose == "show" or
                (purpose == "model" and key not in self.no_model))

    def show(self, scope, epoch, key, kind):
        if not self.current(scope, epoch):
            return "unavailable", None
        if key is None:
            return "clarify", None
        if not self.available(key, kind, "show"):
            return "unavailable", None
        return "show", self.items[key].text

    def begin(self, scope, epoch, selected):
        """Selected exact sources are authorized for one request only."""
        if not self.current(scope, epoch) or not selected:
            return None
        keys = []
        for key, kind in selected:
            if not self.available(key, kind, "model") or key in keys:
                return None
            keys.append(key)
        ticket = uuid4().hex
        self.pending[ticket] = tuple(keys)
        return ticket

    def payload(self, scope, ticket):
        if scope != self.scope or ticket not in self.pending:
            return None
        return [(self.items[k].kind, self.items[k].text) for k in self.pending[ticket]]

    def finish(self, scope, ticket, key, text):
        if scope != self.scope or ticket not in self.pending:
            return "discard"
        keys = self.pending.pop(ticket)
        if not self.fresh(key, text, "assistant-draft"):
            return "discard"
        self.items[key] = Entry("assistant-draft", text, keys)
        self.change()
        return "added"

    def restrict(self, scope, actor, op, epoch, action, key=None):
        if (scope != self.scope or actor != "user" or not isinstance(op, str) or not op.strip()
                or type(epoch) is not int or action not in ("cut", "withdraw", "hide", "delete")
                or not (key is None if action == "cut" else valid_ref(key))):
            return "invalid"
        fingerprint = hashlib.sha256(json.dumps([epoch, action, key]).encode()).digest()
        if op in self.receipts:
            return "replay" if self.receipts[op] == fingerprint else "conflict"
        if not self.current(scope, epoch):
            return "stale"
        if key is not None and (key not in self.items or key in self.deleted):
            return "unavailable"
        affected = set(self.items) if action == "cut" else {key}
        # Sources always exist before the entry is appended, so insertion order is topological.
        for ref, item in self.items.items():
            if affected.intersection(item.sources):
                affected.add(ref)
        self.no_model.update(affected)
        if action in ("hide", "delete"):
            self.hidden.update(affected)
        if action == "delete":
            self.deleted.update(affected)
            for ref in affected:
                old = self.items[ref]
                self.items[ref] = Entry(old.kind, "", old.sources)
        self.receipts[op] = fingerprint
        self.change()
        return "applied"
