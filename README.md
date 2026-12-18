# LayerLab plugins for Bespok3d

Three printer plugins for the Snapmaker U1, for the [Bespok3d](https://bespok3d.app) app:

- **Spool Tags Writer** (`spool-tags-writer/`): lets the U1's own RFID reader write NFC spool tags.
  It is the printer side of [Spool Tags](https://layerlab.store/pages/spool-tags), a free OrcaSlicer add-on.
- **SimplyPrint Bridge** (`simplyprint/`): puts the U1 in SimplyPrint, with spools assigned from their tags.
  Unofficial: made by LayerLab, not by SimplyPrint.
- **Quiet Cover** (`quiet-cover/`): stops the false "top cover has been disconnected" alert after a
  Klipper restart.

Install them from the Bespok3d app. Guide and downloads: https://layerlab.store/pages/spool-tags

## Releasing

One plugin per release. Bump the plugin's `version` in its `manifest.json`, commit with
`git commit -s`, then push a tag `plugin-<name>-v<version>`, e.g. `plugin-spool-tags-writer-v1.0.7`.
`.github/workflows/release.yml` builds and signs that plugin with b3-builder, puts it on a GitHub
release, and opens a pull request to `Bespok3d/main-index`.
