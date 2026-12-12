# Price checker for your Mac

Checks every product link in the material list from your own computer, in a real Chrome window, so Lowe's,
Menards, Amazon and Costco answer the way they do when you browse. Then it rebuilds `Material_List_441_390.xlsx`
with today's prices, stock and "discontinued" flags.

## One-time setup (about 5 minutes)

1. Unzip `estimate.zip` anywhere (for example your Desktop). You get a folder `estimate` with `local_checker` inside.
2. Open **Terminal** and go to the checker folder. Type `cd ` (with a space), drag the `local_checker` folder
   onto the Terminal window, and press Return.
3. Install it:

       bash setup_mac.sh

   It needs Python 3 (`python3 --version` should print 3.9 or newer; if not, install it from python.org).
   Google Chrome is used if it is installed; otherwise a separate Chromium is used.
4. Sign in and pick your stores, once:

       bash run.sh --setup

   A Chrome window opens four pages, one after another. Sign in to Costco (member prices), set **Morgantown**
   as your store at Home Depot and Lowe's, and **Westover** at Menards. Press Return in Terminal after each one.
   This is remembered in its own Chrome profile (`~/.material-list-chrome`), separate from your normal Chrome.

## Every time you want fresh prices

    bash run.sh

- It goes through about 300 product pages, one every few seconds (30-40 minutes). Leave the Chrome window open.
  You can keep using the computer.
- If a site shows a "verify you are human" check, Terminal says so and waits. Finish the check in the Chrome
  window and press Return.
- When it finishes it rebuilds `../Material_List_441_390.xlsx`. Open it in Excel and the totals recalculate.
- A screenshot of every page is saved in `shots/`, so you can see exactly what it read.

Only some stores, or only what's missing:

    bash run.sh --only lowes menards costco amazon
    bash run.sh --missing

## Getting the results back to Claude

Send `estimate/local_live.json` to Claude in the chat (or commit it to the repository under `existing/estimate/`).
Claude rebuilds the list from it.

## What "100 %" means here

The checker reads the price each site publishes on the product page (the same number you see). Things it cannot fix:

- A link that points to a category or search page (about 50 of them) has no single price. Those lines keep
  their old price and say so. Ask Claude to swap in exact product links.
- Prices can differ between online and your store's shelf, and change daily. With your store set, the page shows
  your store's price.
- If a page changes its layout, the price may not be found. The line says "page read but no price shown", and
  the screenshot shows what to check.

It does not hide that it's automated or get around a site's checks: you do the human checks yourself when asked.
