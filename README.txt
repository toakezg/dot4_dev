Courier = neutral (NOT XP4L-specific)

This is the key correction.

The courier is currently implemented in:

stub.py

It should:

pick up active .4 event batches
deliver them to the current adapter
avoid owning scoring or XP rules

It should NOT own XP4L scoring, state, or direct consumer logic.

Think:

postman, not accountant

Current adapter target:

F:\.4\inbox\events
  -> F:\vaultforge\vaultforge-xp4l
  -> python -m vaultforge_xp4l

Default courier mode is dry-run. Use --live only when you intentionally want
the adapter to finalize processed/rejected moves.
