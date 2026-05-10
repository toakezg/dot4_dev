Courier = neutral (NOT XP4L-specific)

This is the key correction.

Courier command notes:

```
Dry-run check:
python stub.py --xp4l-root "F:\vaultforge\vaultforge-xp4l" --vault-root "F:\XP4Life"

Live processing:
--live

Example live command:
python stub.py --xp4l-root "F:\vaultforge\vaultforge-xp4l" --vault-root "F:\XP4Life" --live

Discover every dot4 inbox under F:\, run them, and save the routes:
python stub.py --target-all --save-targets --xp4l-root "F:\vaultforge\vaultforge-xp4l" --vault-root "F:\XP4Life"

Reuse cached dot4 inbox routes on the next run:
python stub.py --target-found --xp4l-root "F:\vaultforge\vaultforge-xp4l" --vault-root "F:\XP4Life"
```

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

When `--target-all` is used, the courier scans `F:\` for `.4\inbox\events`
locations while skipping common deep folders like `.git`, `.venv`, `.obsidian`,
`node_modules`, and other build/cache trees.

`--save-targets` writes a local `.dot4-targets.json` cache beside `stub.py`.
`--target-found` reuses that cache and ignores the drive scan.

Default courier mode is dry-run. Use --live only when you intentionally want
the adapter to finalize processed/rejected moves.
