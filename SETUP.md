# Setup

The pages, the editor, and the publisher are already in this repository. A person still has to turn on GitHub Pages, connect editor login, and, at launch, let search engines see the site.

`alphawomenhq.com` is not connected. There is no `CNAME` file, and the build stops if one is added. Leave the domain alone until the owner says to connect it.

The public address, once Pages is on, is:

<https://earneddd214.github.io/alphawomenhq-site/>

The editor will be:

<https://earneddd214.github.io/alphawomenhq-site/admin/>

## Turn on GitHub Pages

The workflow is [`.github/workflows/pages.yml`](.github/workflows/pages.yml). It builds the site and can publish it when `main` changes. GitHub does not publish until Pages is set to GitHub Actions.

1. Merge the site branch into `main`.
2. Open the repository on GitHub: `earneddd214/alphawomenhq-site`.
3. Select **Settings**, then **Pages**.
4. Under **Build and deployment**, set **Source** to **GitHub Actions**. Do not choose **Deploy from a branch**. That would publish the raw files instead of the built site.
5. Open the **Actions** tab, open **Deploy GitHub Pages**, and run it if it is not already running. If GitHub asks you to approve the `github-pages` environment, approve it on that run.
6. When the run succeeds, open <https://earneddd214.github.io/alphawomenhq-site/>.

A pull request runs the build only. It does not publish. The publish step runs from `main`. If that step fails because Pages is still off, turn Pages on and run the workflow again. That failure is expected until step 4 is done.

To publish again later, merge to `main` or run **Deploy GitHub Pages** from the Actions tab.

Page links are relative. The same pages work at the project address above and, later, at the root of a domain. You do not rewrite the links when the domain is approved.

## Edit the words

Editors change Markdown in [`content/`](content/), not the HTML. The editing screen is Decap CMS at `/admin/` on the published site.

The screen lists six pages: Home, Mission & Vision, Content pillars, About, Contact, and Link in bio. Page addresses stay fixed. The screen cannot add a page.

What each page is for:

- **Home** holds the mission line, the tagline, the headings around the pillar grid, and the sample note. The sample note should keep the shape problem, then tips, then solution.
- **Content pillars** holds the ten short descriptions. Those same descriptions fill the grid on the home page.
- **About** is where the founder story goes. It is still a placeholder. See below.
- **Contact** is the email invitation. Keep it as an email link. Do not add a phone number or a form.
- **Link in bio** is the button list at `/links`. The social addresses are `#` until the accounts exist, and the buttons say TODO.

These are not in the editing screen, so an editor cannot change them there:

- [`assets/site.css`](assets/site.css), the only stylesheet
- [`templates/page.html`](templates/page.html), including the header, the footer, and the line under the logo
- [`templates/signup.html`](templates/signup.html), the email signup that collects nothing

The signup stays closed on purpose. It says **Coming soon**. Publishing from the editing screen cannot turn it into a working form.

The screen asks for a media folder, so the config names `uploads/`. The text toolbar has no image button. If an image is typed into the Markdown anyway, the build removes it. That folder is not a way to change the look of the site.

A person with Write access to the GitHub repository can still edit the stylesheet by editing files on GitHub. The editing screen itself does not offer that file. Give text-only teammates the Write role only if that leftover path is acceptable. GitHub has no separate “editing screen only” role.

Raw HTML in the body is removed when the site is built. A style tag, a class, or a script in the Markdown does not reach the published page.

For a section heading, start a line with `##`. To link to another page, use a root path such as `/contact/`. The build turns that into a relative link, so it works on the project address and later on a domain.

## Editor login

The editing screen is on the site, but **Login with GitHub** does not work until the steps below are done. Decap CMS cannot keep the GitHub secret on this static site, so a small Cloudflare Worker holds it.

You can still change the words before login exists. Edit the files in [`content/`](content/) on GitHub. The friendly screen is the part that needs the worker.

### 1. Publish the login helper

From a computer with Node.js, in the [`cms-auth/`](cms-auth/) folder:

```bash
npx wrangler login
npx wrangler deploy
```

Use a Cloudflare account you control. The worker name in [`cms-auth/wrangler.toml`](cms-auth/wrangler.toml) is `alphawomenhq-cms-auth`. Wrangler prints a `workers.dev` address. It looks like:

`https://alphawomenhq-cms-auth.<your-subdomain>.workers.dev`

Do not attach `alphawomenhq.com` to this worker. Do not add a custom domain route.

### 2. Create the GitHub OAuth app

On the GitHub account that should own the app (`earneddd214`): **Settings → Developer settings → OAuth Apps → New OAuth App**.

- Application name: `ALPHA WOMEN editor`
- Homepage URL: `https://earneddd214.github.io/alphawomenhq-site`
- Authorization callback URL: `https://alphawomenhq-cms-auth.<your-subdomain>.workers.dev/callback`

Use the real workers address from the deploy, with `/callback` on the end.

Copy the client ID. Generate a client secret. Do not put the secret in this repository, in a commit, or in the website files.

### 3. Store the secret on the worker

From [`cms-auth/`](cms-auth/), still logged into the same Cloudflare account:

```bash
npx wrangler secret put GITHUB_CLIENT_ID
npx wrangler secret put GITHUB_CLIENT_SECRET
```

Paste each value when asked. Wrangler stores them on Cloudflare. They do not go into the repo.

### 4. Point the editor at the worker

In [`admin/config.yml`](admin/config.yml), under `backend:`, add these two lines. `base_url` is the worker origin with no path on the end. It is not the website address.

```yaml
base_url: https://alphawomenhq-cms-auth.<your-subdomain>.workers.dev
auth_endpoint: auth
```

Do not set `base_url` to `https://earneddd214.github.io/alphawomenhq-site` or to `https://alphawomenhq.com`. The build rejects a `base_url` that points at either of those.

Commit that config change to `main` so the published editor can see it.

`site_url` and `display_url` stay on `https://earneddd214.github.io/alphawomenhq-site` until the owner approves the domain.

### 5. Invite editors

The worker asks GitHub for access when an editor logs in. A person can only change repositories their GitHub account can already write to.

Invite each editor under **Settings → Collaborators** with the **Write** role before they log in.

### 6. Try a save

1. Open <https://earneddd214.github.io/alphawomenhq-site/admin/>.
2. Select **Login with GitHub** and approve the app.
3. Open a page, change one sentence, and publish.
4. Confirm a new commit on `main` and a successful Actions run.
5. Refresh the live page and confirm the sentence changed.

Publishing writes straight to `main`. Read the sentence once more before you publish. The live page updates when the workflow succeeds, usually within a few minutes.

If GitHub shows the app but the editor says the repository was not found, the signed-in user does not have Write access to `earneddd214/alphawomenhq-site`.

To replace a client secret later, generate a new one on the OAuth app, then run `npx wrangler secret put GITHUB_CLIENT_SECRET` again from [`cms-auth/`](cms-auth/). Do not commit the new secret.

## Let search engines in, at launch

Every page, including the editor, currently has this tag:

```html
<meta name="robots" content="noindex">
```

It asks search engines not to list the site. That is intentional while the founder story and the social links are still placeholders.

When you are ready for the site to be found:

1. Delete that meta tag from [`templates/page.html`](templates/page.html).
2. Delete that meta tag from [`admin/index.html`](admin/index.html).
3. Merge the change to `main` and wait for the Pages workflow to succeed.
4. View the source of the live home page and confirm `noindex` is gone.

You can do this while the site is still on the `github.io` address. You do not have to wait for the custom domain.

## Replace the social TODOs

The link-in-bio page is `/links`. Facebook, Instagram, TikTok, X, and YouTube use `#` because those accounts do not exist yet. Each of those buttons says **TODO**.

In the editor, open **Link in bio** and replace each `#` with the full `https://` address when that account exists. The TODO mark goes away on the next publish. Leave `#` in place until then.

The Website button should stay `/` so it opens this site. The Email button uses the email field on that same screen.

## Founder story

The About page says **Placeholder** in a dashed box. Those sentences are not the founder’s biography. Replace that whole section with her own words before launch: who she is, why she started ALPHA WOMEN, and who she hopes will feel at home. Do not invent that story in the template.

## If the email address changes

The address is `hello@alphawomenhq.com` in two editable places:

- The **Contact** page body, as the mailto link
- The **Link in bio** email field, which also fills the footer

Change both so they match. This site has no phone number and no contact form. Keep it that way unless you add a real, separate way to receive messages. The signup box on the home page is not that form.

## Preview on your own computer

```bash
python3 -m pip install -r requirements.txt
python3 build.py
python3 -m http.server -d dist
```

Open <http://localhost:8000/>.

To check the project-site path, the one GitHub Pages uses today:

```bash
mkdir -p /tmp/alphawomen-preview
rm -rf /tmp/alphawomen-preview/alphawomenhq-site
cp -a dist /tmp/alphawomen-preview/alphawomenhq-site
python3 -m http.server -d /tmp/alphawomen-preview
```

Open <http://localhost:8000/alphawomenhq-site/> and <http://localhost:8000/alphawomenhq-site/links/>. Internal links should stay under `/alphawomenhq-site/`.

## Connect alphawomenhq.com later

Do not do this until the owner approves connecting the domain. Do not add a `CNAME` file before that. Do not type the domain into GitHub Pages settings before that. The build is written to stop if a `CNAME` file is present, so an early file cannot publish the domain by accident.

When the owner does approve it, a person who can edit code needs to:

1. Add a `CNAME` file in the repository root whose only line is `alphawomenhq.com`.
2. Update [`build.py`](build.py) so it allows that file, copies it into the published folder, and sets `PUBLIC_URL` to `https://alphawomenhq.com/`. The checks at the top of the build currently forbid both the file and that address. Those checks have to change in the same commit, or the site will not build.
3. In [`admin/config.yml`](admin/config.yml), change `site_url` and `display_url` to `https://alphawomenhq.com`. Leave `base_url` on the worker address from the login section. Do not set `base_url` to the domain.
4. In GitHub **Settings → Pages**, set the custom domain to `alphawomenhq.com` and turn on **Enforce HTTPS** when GitHub offers it.
5. At the domain registrar, point the domain at GitHub Pages:
   - `A` records for `@` at `185.199.108.153`, `185.199.109.153`, `185.199.110.153`, and `185.199.111.153`
   - a `CNAME` record for `www` pointing at `earneddd214.github.io`
6. Wait for the Pages workflow to succeed, then open `https://alphawomenhq.com/` and `https://alphawomenhq.com/admin/`.

Relative links already work at the domain root, so the page paths do not need a rewrite. The not-found page looks at the address and uses `/alphawomenhq-site/` only when the site is still on the project URL. On the domain, it uses the root.

The repository name is part of that project path. If the repository is renamed, update `PROJECT_MARKER` in [`build.py`](build.py) so the not-found page still finds its stylesheet.
