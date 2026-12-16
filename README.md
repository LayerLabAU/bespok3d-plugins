# LayerLab plugins for Bespok3d

Two printer plugins for the Snapmaker U1, for the [Bespok3d](https://bespok3d.app) app:

- **Spool Tags Writer** (`spool-tags-writer/`): lets the U1's own RFID reader write NFC spool tags.
  It is the printer side of [Spool Tags](https://layerlab.store/pages/spool-tags), a free OrcaSlicer add-on.
- **SimplyPrint Bridge** (`simplyprint/`): puts the U1 in SimplyPrint, with spools assigned from their tags.
  Unofficial: made by LayerLab, not by SimplyPrint.

Install them from the Bespok3d app. Guide and downloads: https://layerlab.store/pages/spool-tags

## Releasing

Push a tag like `release-v1`. `.github/workflows/release.yml` builds and signs both plugins with
b3-builder, puts them on a GitHub release, and opens a pull request to `Bespok3d/main-index`.
