"""Search-and-link store for the sync page (issue #20).

When a source lists a player none of the matchers can find in the open
save, the Sync page offers a search box: the user finds the game player the
source entry refers to (the search normalises accents and punctuation, the
same way as the source matchers) and links the two names. The link is
remembered in data/links.json, keyed per source:

    {"dailyfaceoff": {"Joe Bloggs": "Joe Bloggs Smith"},
     "ahl": {"Zoe Newforward": "Zoe Nforward"}}

The file is local user data - never committed (denylisted in .gitignore and
scripts/check_data_hygiene.py, the same way data/ratings_override.csv was
handled in issue #21). It stores game *names* (a player id is also accepted
as a value), not game ids alone: ids are per-save, names keep working when
another save of the same players is opened. When two players share the name
the value is "Elias Pettersson #6801": the id says which one, and it only
counts while that id still carries that name.

Every source's matching path consults `linked_player_id` as a FIRST-PASS
override before running its own name matcher (AHL: ahl_sync.plan, before
AhlMatcher.find; DFO: dailyfaceoff.Planner.match, before the norm match).
The override only wins when the linked player is present in the open save -
otherwise the source's normal matcher runs, so a link to a player this save
does not carry never mis-matches some other player.
"""
import json, os, re
HERE = os.path.dirname(os.path.abspath(__file__))

from dfo_match import norm   # the shared normalisation (issue #17)

_LINKS = os.path.join(HERE, '..', '..', 'data', 'links.json')
# Up to 2026.12.7 the store landed in tool/data by mistake; it is still read until the next link is saved.
_OLD_LINKS = os.path.join(HERE, '..', 'data', 'links.json')


def _resolve(path):
    return path or _LINKS


def load_links(path=None):
    """-> {source_key: {source_player_name: game_player_name_or_id}}.
    {} when the file is absent or unparseable (a local convenience file -
    the user re-links the few names it held, the preview then behaves as if
    there were no links at all)."""
    p = _resolve(path)
    if path is None and not os.path.exists(p):
        p = _OLD_LINKS
    try:
        with open(p, encoding='utf8') as f:
            data = json.load(f)
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def save_links(links, path=None):
    """Write the store back (atomic enough for a single-user local file)."""
    p = _resolve(path)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w', encoding='utf8') as f:
        json.dump(links, f, ensure_ascii=False, indent=1, sort_keys=True)


def links_for(source_key, path=None):
    """The {source player name: game player name} table of one source."""
    return load_links(path).get(source_key) or {}


def link_player(source_key, source_name, game_name, path=None):
    """Remember that `source_name` (written as the source lists it) is the
    game player `game_name`. -> the source's updated link table."""
    links = load_links(path)
    t = dict(links.get(source_key) or {})
    t[source_name] = game_name
    links[source_key] = t
    save_links(links, path)
    return t


def unlink_player(source_key, source_name, path=None):
    """Forget a link. -> True when something was removed, False when there
    was no such link."""
    links = load_links(path)
    t = links.get(source_key) or {}
    if source_name not in t:
        return False
    t.pop(source_name)
    if t:
        links[source_key] = t
    else:
        links.pop(source_key, None)
    save_links(links, path)
    return True


def linked_player_ids(m, source_key, source_name, path=None):
    """The open save's player ids `source_name` is linked to: [] when there
    is no link or the linked player is not in this save, several when the
    link is a bare name that more than one player carries.

    The stored game name is matched against the save's player names with
    the shared normalisation (accents / punctuation ignored). A stored
    value that looks like a game id is used when the name matches nobody."""
    v = str(links_for(source_key, path).get(source_name, ''))
    tagged = re.fullmatch(r'(.*\S)\s*#(\d+)', v)
    name, num = tagged.groups() if tagged else (v, None)
    want = norm(name)
    if not want:
        return []
    ids = [i for i in range(m.d.P.n) if m.names[i][1] and norm(''.join(m.names[i])) == want]
    if num is not None and int(num) in ids:
        return [int(num)]
    if not ids and v.isdigit() and int(v) < m.d.P.n:
        return [int(v)]
    return ids


def linked_player_id(m, source_key, source_name, path=None):
    """The first of linked_player_ids, or None (the source's normal matcher
    then runs - a link never mis-matches a different player)."""
    ids = linked_player_ids(m, source_key, source_name, path)
    return ids[0] if ids else None
