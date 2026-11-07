"""Roster sync source plugins (issue #17).

One module per source (dailyfaceoff, ahl); each exposes a `base.Source`
subclass. `sources()` / `get_source(key)` register them.
"""
