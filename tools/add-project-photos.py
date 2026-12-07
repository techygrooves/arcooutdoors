#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Adds photographs to the gallery on /projects/.

    python3 tools/add-project-photos.py IMG_0501.JPEG IMG_0502.JPEG ...
    python3 tools/add-project-photos.py --list          # show what is there now

The project photographs are NOT stored in this repository or on the web host.
They live in the client's ImageKit library, under the `arco_outdoors` folder,
and ImageKit resizes and compresses each one on the fly: `tr:w-800,q-80,f-auto`
for the grid tile, `tr:w-1600,q-85` for the lightbox. That is why the page can
show dozens of photographs without serving dozens of multi-megabyte phone JPEGs.

So the workflow is: upload to ImageKit first, then run this with the file names
it gives you. It appends a tile per photograph and renumbers the aria-labels on
every tile, which is the part that is easy to get wrong by hand -- each one
reads "Open project photograph N of TOTAL" and the total moves when the count
does. Load More and the counter need no changes: main.js reads the tile count
from the DOM.
"""
import pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGE = ROOT / "projects" / "index.html"
BASE = "https://ik.imagekit.io/pkdkzdayg"
FOLDER = "arco_outdoors"
ALT = "Completed outdoor project by Arco Outdoors"

TILE = '''        <figure class="pgallery__item"{hidden}>
          <a class="pgallery__link" href="{base}/tr:w-1600,q-85,f-auto/{folder}/{name}" data-lightbox
             aria-label="Open project photograph {n} of {total} at full size">
            <img src="{base}/tr:w-800,q-80,f-auto/{folder}/{name}" alt="{alt}" loading="lazy" decoding="async">
          </a>
        </figure>
'''


def existing(html):
    return re.findall(r'tr:w-800[^/]*/%s/([^"?]+)' % re.escape(FOLDER), html)


def uses_load_more(html):
    """True when the gallery already holds tiles back behind Load More.

    The page ships the first screenful visible and the rest carrying `hidden`;
    main.js reads that attribute rather than recomputing it, so whatever the
    markup says is what a visitor gets on first paint. An appended tile with no
    `hidden` is therefore live immediately, and appending a batch of them
    silently multiplies the first-paint count - 18 photographs became 40 the
    first time this script was used in anger. Match what the page is doing.
    """
    return any('hidden' in a
               for a in re.findall(r'<figure class="pgallery__item"([^>]*)>', html))


def main():
    html = PAGE.read_text(encoding="utf-8")
    have = existing(html)

    if "--list" in sys.argv or len(sys.argv) < 2:
        print("%d photograph(s) on /projects/:\n" % len(have))
        for i, n in enumerate(have, 1):
            print("  %2d. %s" % (i, n))
        print("\nAdd more:  python3 tools/add-project-photos.py IMG_0501.JPEG ...")
        return 0

    # Accept anything a person can realistically paste: bare names, whole
    # ImageKit URLs with or without transformations, several per line, comma or
    # space separated, quoted, or a file of them (- for stdin). Copying 36 URLs
    # out of a dashboard produces messy input and it should still just work.
    args = [a for a in sys.argv[1:] if a != "--list"]
    blob = []
    for a in args:
        if a == "-":
            blob.append(sys.stdin.read())
        elif (ROOT / a).is_file() or pathlib.Path(a).is_file():
            blob.append(pathlib.Path(a).read_text(encoding="utf-8"))
        else:
            blob.append(a)
    tokens = re.split(r'[\s,;]+', " ".join(blob))

    wanted = []
    for raw in tokens:
        # strip quotes, brackets and stray punctuation left by a copy-paste
        name = raw.strip().strip('\'"<>()[]|').rsplit("/", 1)[-1].split("?")[0]
        name = name.strip().strip('.,;')
        if not name or "." not in name:
            continue
        if name in have or name in wanted:
            print("  already on the page, skipping: %s" % name)
            continue
        wanted.append(name)
    if not wanted:
        print("Nothing new to add.")
        return 0

    close = html.rindex("</figure>") + len("</figure>\n")
    total = len(have) + len(wanted)
    hidden = " hidden" if uses_load_more(html) else ""
    added = "".join(
        TILE.format(base=BASE, folder=FOLDER, name=n, n=len(have) + i, total=total,
                    alt=ALT, hidden=hidden)
        for i, n in enumerate(wanted, 1))
    html = html[:close] + added + html[close:]

    # every tile carries the running total, so they all move when the count does
    seq = iter(range(1, total + 1))
    html = re.sub(r'aria-label="Open project photograph \d+ of \d+ at full size"',
                  lambda m: 'aria-label="Open project photograph %d of %d at full size"'
                            % (next(seq), total), html)

    PAGE.write_text(html, encoding="utf-8")
    for n in wanted:
        print("  added: %s" % n)
    shown = sum(1 for a in re.findall(r'<figure class="pgallery__item"([^>]*)>', html)
                if "hidden" not in a)
    print("\n%d photograph(s) on /projects/ now." % total)
    print("%d visible on first paint, %d behind Load More."
          % (shown, total - shown))
    if hidden:
        print("New tiles were added hidden, matching the rest of the gallery.")
    print("Next: python3 tools/stamp-assets.py && python3 tools/check-links.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
