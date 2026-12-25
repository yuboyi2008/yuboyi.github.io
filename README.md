# 31duuv.com

GitHub Pages serves the static catalog. Only the POST and OPTIONS endpoint at /api/quote needs a Cloudflare Worker. GitHub Pages cannot run worker.mjs. The original production revision is preserved on backup/pre-1224-7474d64.

## Catalog

Maintain the equipment feed through [the catalog workflow](.github/CATALOG.md). Edit i18n/en.json and its 18 peers together. Use trusted dictionaries only, since some entries contain inline markup. Never interpolate customer data into a dictionary. Homepage promotions are curated separately. No laser power, bed size, pricing or production time should be inferred from a model code.

Use Python 3.13 and the dependencies pinned in .github/workflows/catalog.yml. Run `python build.py` to regenerate the English homepage, public catalog manifest, product pages with HTML tables where available, JSON-LD, llms.txt, robots.txt and sitemap.xml. The sitemap lists the homepage and one canonical URL per equipment ID. Share /products/{id}.html?lang=es for a specific language. Missing technical data is handled through a spec request. Review both the workflow output and the generated page before merging.

## Quote delivery

See [Worker configuration and release checks](workers/quote-api/README.md). This candidate uses Worker mode. Activate only after verifying the route and authorized recipient. The WhatsApp-only fallback is selected with the script attribute data-quote-mode="whatsapp". Cart is a grouped Quote. Free Sample and Distributor share the quote dialog. No payment details are collected. The API accepts only the two production HTTPS origins.

When CRM_REQUIRED is enabled, the backend must acknowledge the exact lead ID after its transaction commits. The default success policy means a provider accepted a notification and returned a positive receipt. This is not a durable CRM, a read receipt or a payment. A timeout can occur after acceptance. Check for duplicate messages before acting. On error the form remains editable, and WhatsApp opens a prepared draft. A person still needs to send it. The page does not store customer details after reload.

## Local verification

Use Node 24, Python with lxml and Playwright, and installed Edge. Run from the repository root.

```
python tests/verify.py
python tests/site_gate.py
python tests/catalog_sync_test.py
python tests/review_sync.py
python tests/assets_sync.py
python tests/deep_links.py
npm install --prefix qa/lh --ignore-scripts --no-audit --no-fund lighthouse@13.0.1
node tests/performance.mjs
npm install --prefix qa/cf --no-audit --no-fund wrangler@4.177.0
node tests/workerd.cjs
```

The browser suite starts an ephemeral loopback HTTP server, imports the Worker and substitutes test handlers for notifications and verification. External navigation is intercepted. Set TEST_BROWSER to a compatible Playwright Chromium channel if needed. The second suite exercises workerd through Miniflare and intercepts Worker subrequests. The test server includes local-only scenario controls. Never expose it publicly. Screenshots, results and tool dependencies are under ignored qa/. A Wrangler deploy --dry-run is a bundle check only.
