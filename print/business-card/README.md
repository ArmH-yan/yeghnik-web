# YEGHNIK business card

- Size: 85 × 55 mm trim, 3 mm bleed (PDF page 91 × 61 mm), 4 mm safe zone
- Page 1 is the front (brand side), page 2 is the back (person side)
- Colours: Ink `#0b0d10`, Signal Gold `#E8B84A`, Steel `#8b9bb3`, Paper `#edebe6`
- Fonts (embedded in the PDF, files in `fonts/`): Literata Light, Space Grotesk, JetBrains Mono, Noto Serif Armenian

## Make a card for a person
1. Open `business-card.html` in a text editor and change the lines marked `EDIT`:
   name, role, phone, email, website, address. Put one word of the name in `<em>` for the gold italic.
2. QR: put a QR image or SVG inside `<div class="qr">`, or delete that block.
3. Re-export from PowerShell in this folder:

```powershell
$edge = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
$url  = "file:///F:/yeghnik-web/print/business-card/business-card.html"
& $edge --headless=new --no-pdf-header-footer --virtual-time-budget=3000 --print-to-pdf="$PWD\yeghnik-business-card-print.pdf" $url
```

Preview in a browser: open the HTML. Add `?guides` to the URL for trim (red) and safe (blue) lines.

## Before printing
- Ask the print shop for a proof: the dark backgrounds are RGB; they will convert to CMYK (ask for a rich black).
- Suggested stock: 350–400 g matte or soft-touch; gold foil on the mark, "One" and the name accent if the budget allows.
