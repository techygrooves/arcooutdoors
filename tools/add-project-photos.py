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
it gives you.

NEW PHOTOGRAPHS GO AT THE FRONT. This is the whole point and it was learned the
hard way. The gallery shows the first 18 photographs and holds the rest behind
Load More, 15 per press. A batch appended to the end of 45 existing tiles lands
at positions 46-67, which is four presses down: the client uploaded 22 new
photographs, deployed, pressed Load More twice, counted 48 photographs and
reported - correctly - that they were all the old ones. Newest first is also
simply what a visitor expects of a recent-work gallery.

Every tile's position therefore decides three attributes, and this script sets
all of them from scratch on every run rather than trusting what is there:

  position 1-3   fetchpriority="high"   the first masonry row, the LCP candidates
  position 4-6   neither                still above the fold, loaded eagerly
  position 7+    loading="lazy"         never fetched unless scrolled to
  beyond the
  first-paint
  count          hidden                 revealed by Load More

`main.js` READS `hidden` rather than recomputing it from `data-step`, so the
markup alone decides what a visitor gets on first paint. It also reads the tile
count from the DOM, so Load More and the "Showing N of M" counter need no edits.
"""
import pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGE = ROOT / "projects" / "index.html"
BASE = "https://ik.imagekit.io/pkdkzdayg"
FOLDER = "arco_outdoors"
ALT = "Completed outdoor project by Arco Outdoors"

HIGH_PRIORITY = 3      # first masonry row
EAGER = 6              # above the fold, but not an LCP candidate

TILE = '''        <figure class="pgallery__item">
          <a class="pgallery__link" href="{base}/tr:w-1600,q-85,f-auto/{folder}/{name}" data-lightbox
             aria-label="Open project photograph {n} of {total} at full size">
            <img src="{base}/tr:w-800,q-80,f-auto/{folder}/{name}" alt="{alt}" decoding="async">
          </a>
        </figure>
'''

TILE_RE = re.compile(r'[ \t]*<figure class="pgallery__item"[^>]*>.*?</figure>\n', re.S)


def existing(html):
    return re.findall(r'tr:w-800[^/]*/%s/([^"?]+)' % re.escape(FOLDER), html)


def first_paint_count(tiles):
    """How many tiles the page currently shows before Load More is pressed.

    Returns None when the gallery holds nothing back, so a small gallery that
    shows everything keeps showing everything.
    """
    visible = [t for t in tiles if 'hidden' not in t.split('>', 1)[0]]
    return None if len(visible) == len(tiles) else len(visible)


def normalise(tile, pos, first_paint):
    """Set hidden / fetchpriority / loading from the tile's position alone."""
    head, rest = tile.split('>', 1)
    head = re.sub(r'\s*hidden', '', head)
    if first_paint is not None and pos > first_paint:
        head += ' hidden'
    tile = head + '>' + rest

    tile = re.sub(r'\s*fetchpriority="high"', '', tile)
    tile = re.sub(r'\s*loading="lazy"', '', tile)
    if pos <= HIGH_PRIORITY:
        tile = tile.replace(' decoding=', ' fetchpriority="high" decoding=', 1)
    elif pos > EAGER:
        tile = tile.replace(' decoding=', ' loading="lazy" decoding=', 1)
    return tile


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

    tiles = TILE_RE.findall(html)
    if not tiles:
        print("Could not find the gallery tiles in %s" % PAGE)
        return 1
    total = len(tiles) + len(wanted)
    first_paint = first_paint_count(tiles)

    fresh = [TILE.format(base=BASE, folder=FOLDER, name=n, n=i, total=total, alt=ALT)
             for i, n in enumerate(wanted, 1)]

    # newest first, then everything that was already there, in its own order
    order = [normalise(t, i, first_paint)
             for i, t in enumerate(fresh + tiles, 1)]

    start = html.index(tiles[0])
    end = html.index(tiles[-1]) + len(tiles[-1])
    html = html[:start] + "".join(order) + html[end:]

    # every tile carries the running total, so they all move when the count does
    seq = iter(range(1, total + 1))
    html = re.sub(r'aria-label="Open project photograph \d+ of \d+ at full size"',
                  lambda m: 'aria-label="Open project photograph %d of %d at full size"'
                            % (next(seq), total), html)

    PAGE.write_text(html, encoding="utf-8")
    for i, n in enumerate(wanted, 1):
        print("  added at position %d: %s" % (i, n))
    shown = total if first_paint is None else first_paint
    print("\n%d photograph(s) on /projects/ now." % total)
    print("%d visible on first paint, %d behind Load More." % (shown, total - shown))
    print("The new photographs lead the gallery, so they are what a visitor sees.")
    print("Next: python3 tools/stamp-assets.py && python3 tools/check-links.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
