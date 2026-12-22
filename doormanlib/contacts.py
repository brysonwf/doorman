"""People, by phone number, and their conversations (no GTK here, so it can be tested).

contacts.json (next to doorman.conf): {"(555) 555-0142": {"name": "Marina"}, "(555) 555-0177": {"auto": true}}.
Whoever calls or texts is added by itself ("auto"), so nobody's history gets lost; an entry with a name is one the owner
made. The two are shown apart."""
import json, os, re
from .history import pretty


class Contacts:
    def __init__(self, path):
        self.path, self.read, self.me = path, None, None       # me: this phone's own number, never written down
        self.load()

    def load(self):
        try:
            self.read = os.stat(self.path).st_mtime_ns
            with open(self.path, encoding="utf-8") as f:
                kept = json.load(f)
        except (OSError, ValueError):
            kept = {}
        self.people = {}
        for number, entry in kept.items():                     # the same number written two ways is one person
            known = self.people.setdefault(pretty(number), {})
            known.update(entry)
            if known.get("name"):
                known.pop("auto", None)

    def fresh(self, number):
        """The name, also when another program (the window) changed the file."""
        if os.path.exists(self.path) and os.stat(self.path).st_mtime_ns != self.read:
            self.load()
        return self.name(number)

    def save(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        new = self.path + ".new"
        with open(os.open(new, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
            json.dump(self.people, f, indent=1, ensure_ascii=False)
        os.replace(new, self.path)

    def seen(self, numbers):
        """Adds the ones not known yet."""
        new = [n for n in dict.fromkeys(numbers) if n not in self.people and is_person(n)]
        if new:
            self.people.update((n, {"auto": True}) for n in new)
            self.save()

    def rename(self, number, name):
        """An empty name: back to one that was added by itself."""
        name = " ".join(name.split())
        kept = {"blocked": True} if self.blocked(number) else {}
        self.people[number] = kept | ({"name": name} if name else {"auto": True})
        self.save()

    def block(self, number, on):
        entry = self.people.setdefault(number, {"auto": True})
        entry.pop("blocked", None)
        if on:
            entry["blocked"] = True
        self.save()

    def blocked(self, number):
        self.fresh(number)
        return bool(self.people.get(number, {}).get("blocked"))

    def add_cards(self, text):
        """Everyone in a .vcf file (Google, iPhone and Android export one). Returns how many numbers."""
        text, count = re.sub(r"\r?\n[ \t]", "", text), 0            # long lines are folded
        for card in re.split(r"(?i)BEGIN:VCARD", text)[1:]:
            fields = [(k.split(";")[0].split(".")[-1].upper(), v.strip()) for k, _c, v in
                      (row.partition(":") for row in card.splitlines()) if v.strip()]
            name = next((v for k, v in fields if k == "FN"), "").replace("\\,", ",")
            for number in [pretty(re.sub(r"[^0-9+]", "", v)) for k, v in fields if k == "TEL"]:
                if name and number:
                    self.people[number] = {"name": name} | ({"blocked": True} if self.people.get(number, {}).get("blocked") else {})
                    count += 1
        self.save()
        return count

    def name(self, number):
        return self.people.get(number, {}).get("name") or ("Me" if number and number == self.me else number)

    def named(self, number):
        return bool(self.people.get(number, {}).get("name"))

    def listed(self):
        """The owner's own first, by name; then the added ones."""
        return sorted(self.people, key=lambda n: (not self.named(n), self.name(n).lower()))


def is_person(number):
    """Not "unknown", and not a short code (a bank's, the carrier's)."""
    return len(re.sub(r"\D", "", number)) >= 7


def threads(entries):
    """Conversations, the newest first: [(number, its calls and texts)]."""
    out = {}
    for e in entries:
        out.setdefault(e["number"], []).append(e)
    return sorted(out.items(), key=lambda t: t[1][-1]["when"], reverse=True)


def last_line(entry):
    side, text = entry["items"][-1]
    text = "Picture" if text.startswith("file://") else text
    return f"You: {text}" if side == "you" and entry.get("kind") == "text" else text
