"""People, by phone number, and their conversations (no GTK here, so it can be tested).

contacts.json (next to doorman.conf): {"(555) 555-0142": {"name": "Marina"}, "(555) 555-0177": {"auto": true}}.
Whoever calls or texts is added by itself ("auto"), so nobody's history gets lost; an entry with a name is one the owner
made. The two are shown apart."""
import json, os, re


class Contacts:
    def __init__(self, path):
        self.path = path
        try:
            with open(path, encoding="utf-8") as f:
                self.people = json.load(f)
        except (OSError, ValueError):
            self.people = {}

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
        self.people[number] = {"name": name} if name else {"auto": True}
        self.save()

    def name(self, number):
        return self.people.get(number, {}).get("name") or number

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
    return f"You: {text}" if side == "you" and entry.get("kind") == "text" else text
