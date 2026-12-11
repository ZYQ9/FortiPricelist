# FortiPricelist

A single-file web page for working with the Fortinet price list spreadsheet.

Open `Fortinet Price List Viewer.html` in Chrome or Edge and drop a Fortinet price list (.xlsx) onto the page.

## Features

- **Browse**: products grouped by family and model, with 1, 3 and 5 year prices side by side and the ordering guide links at the top of each section.
- **Search**: across every SKU, model and description.
- **Compare**: the differences between two price lists (price increases and decreases, added and removed SKUs, description changes).
- **BOM**: tick offerings while browsing, then set the term, quantity and discount in the BOM. Compare the BOM against other price lists and export a Fortinet-branded Excel workbook.

## Data and privacy

- The price list is read in the browser and kept in the browser's local storage. Nothing is uploaded.
- No pricing data is stored in this repository. Price list files are excluded by `.gitignore`.
- An internet connection is needed the first time a spreadsheet is read or exported, to load the SheetJS and ExcelJS libraries from their CDNs.
