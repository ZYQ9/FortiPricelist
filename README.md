# FortiPricelist

A web page for working with the Fortinet price list spreadsheet.

**Use it:** https://fortipricelist.com/

Open the page in Chrome or Edge and drop a Fortinet price list (.xlsx) onto it.

## Features

- **Browse**: products grouped by family and model, with 1, 3 and 5 year prices side by side and the ordering guide links at the top of each section.
- **Search**: across every SKU, model and description.
- **Compare**: the differences between two price lists (price increases and decreases, added and removed SKUs, description changes).
- **BOM**: tick offerings while browsing, then set the term, quantity and discount in the BOM. Compare the BOM against other price lists and export a Fortinet-branded Excel workbook.

## Your price list stays on your computer

- The spreadsheet is read inside your browser. It is never uploaded, and this site has no server that could receive it.
- Price lists and BOMs are saved only in your browser's local storage (IndexedDB and localStorage) for this site. Other people using the page cannot see them.
- The site has its own domain, so no other website shares its browser storage.
- The page carries a Content Security Policy that blocks it from sending data anywhere (`connect-src 'none'`, `form-action 'none'`) and from loading code from any other site. The spreadsheet libraries are bundled in `vendor/` instead of loaded from a CDN.
- **Clear my saved data** at the bottom of the page deletes everything the page has saved in your browser.
- No pricing data is stored in this repository. Price list files are excluded by `.gitignore`.

## Libraries

- [SheetJS Community Edition](https://sheetjs.com) 0.20.3 (Apache 2.0), reads the price list.
- [ExcelJS](https://github.com/exceljs/exceljs) 4.4.0 (MIT), writes the Excel export.

License texts are in `vendor/`.
