# ALPHA WOMEN

A small, warm website for young mothers, mothers, single mothers, career women, and grandmothers. Page text lives in [`content/`](content/). One stylesheet, [`assets/site.css`](assets/site.css), is shared by every page. The editing screen cannot change it.

The site is set up for GitHub Pages at <https://earneddd214.github.io/alphawomenhq-site/>. `alphawomenhq.com` is not connected. Setup, the editor login, and the later domain steps are in [SETUP.md](SETUP.md).

## Preview locally

```bash
python3 -m pip install -r requirements.txt
python3 build.py
python3 -m http.server -d dist
```

Open <http://localhost:8000/>.

To preview the project-site path instead of a future domain root:

```bash
mkdir -p /tmp/alphawomen-preview
rm -rf /tmp/alphawomen-preview/alphawomenhq-site
cp -a dist /tmp/alphawomen-preview/alphawomenhq-site
python3 -m http.server -d /tmp/alphawomen-preview
```

Open <http://localhost:8000/alphawomenhq-site/> and <http://localhost:8000/alphawomenhq-site/links/>.

## Edit page text

Teammates can edit the Markdown files in a browser at `/admin/` once the login steps in SETUP.md are done. Publishing a change commits it to `main`, and GitHub Actions rebuilds the site.
