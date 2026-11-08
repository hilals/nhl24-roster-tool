"""Roster sync source plugins (issue #17).

One module per source (dailyfaceoff, ahl); each exposes a `base.Source`
subclass. `sources()` / `get_source(key)` register them.
"""
from . import ahl, dailyfaceoff
from . import base  # noqa: F401  re-exported: `from sources import base`

# registration: key -> Source class (see base.Source.key)
REGISTRY = {cls.key: cls for cls in (dailyfaceoff.DailyFaceoffSource, ahl.AhlSource)}


def sources():
    """-> {key: Source class} for every registered source."""
    return dict(REGISTRY)


def get_source(key):
    """-> the Source class registered under `key`. KeyError (with the known keys) when unknown."""
    try:
        return REGISTRY[key]
    except KeyError:
        raise KeyError('unknown sync source %r (known: %s)' % (key, ', '.join(sorted(REGISTRY))))

