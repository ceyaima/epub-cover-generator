# epub-cover-generator
A python script that was mdae to generate covers for ao3 epubs. Though it should still work with epubs that are not from ao3 but have metadata.

**!! WARNING: the colors of the covers are based on the third tag in the epub metadata. If the epub you are trying to process does not have at least three tags, this script may not work**

### Example Covers
> covers are based on apple books' generated covers

<img src="example-cover/example-cover.png">

## Usage
```
add.py "/path/to/file.epub"
```
will replace the epub with an epub that has the generated cover injected into its metadata
```
add.py --cover "path/to/cover.jpg"
```
will replace the epub with an epub that has `cover.jpg` injected into its metadata
```
add.py [-h] [--cover COVER] path

positional arguments:
  path

options:
  -h, --help     show this help message and exit
  --cover COVER
```

## Known Issues
- The `fandom_colors` logic is flawed. Specifiying which fandom is which color using the json might not always work.
- Authors with especially long names overflow

i'll fix them later
