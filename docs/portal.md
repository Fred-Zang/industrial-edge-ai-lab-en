# Standalone static portal

The portal explains architecture, experimental evidence, limitations and industrialization topics. It does not execute the lab or show live telemetry. The English edition presents local English validation separately from historical French evidence.

## Viewing and validation

```bash
make portal           # Check content and assets
make validate-portal  # Static checks, Ruff and tests
make serve            # http://127.0.0.1:8080/ (Ctrl+C to stop)
```

Only `portal/` is served. Never serve the repository root, which may contain private local files. The site has no remote JavaScript dependency. Commands are copyable; diagrams support zoom, pan and an enlarged view. The coverage matrix can be filtered. Python source paths are displayed and become repository links on standard GitHub Pages.

## Mermaid and maintenance

The six `portal/diagrams/*.mmd` files are the sources. The SVGs retain the historical Mermaid layout, with English labels adapted to the existing geometry; the rendering tools are not redistributed. Changing a diagram requires updating the Mermaid source, SVG and embedded source in `index.html`. Use approved Mermaid tooling and review the render. Third-party tooling licenses require review before distributing binaries; no Mermaid bundle is included.

`evidence.json` contains aggregated historical R04 and R06 results from November 26, 2026. Preserve their provenance. English validation is recorded in the separate `english_validation` object with its own date and scope. Keep the numbers displayed in `index.html` consistent. Do not publish raw logs, identifiers, private configuration or runtime data.

## GitHub Pages publication

`.github/workflows/pages.yml` validates and publishes only `portal/`. After creating and reviewing the new public repository, choose **Settings > Pages > Source: GitHub Actions**, then trigger the workflow manually or by a matching push to `main`. The successful deployment supplies the URL. No remote Python server is needed.

A future portfolio integration can host the same static folder under a subdirectory or link to GitHub Pages. Assets use relative paths. Outside standard GitHub Pages, code paths remain visible without automatic links. The initial English Pages deployment passed on commit `9881674`; the [public portal](https://zang-iaconsulting.com/industrial-edge-ai-lab-en/) uses the existing account domain. No DNS or custom-domain changes were needed for this publication.
