# Your personal website

The home page is `index.html`, its look is `site.css`, and `chip.js` opens and closes the chip at the top. The frames it shows are in `chip/wide` (computers) and `chip/tall` (phones). To see changes before publishing, run `python -m http.server` in this folder and open `http://localhost:8000`. Opening the file by double-clicking shows the words but not the chip, because browsers do not let a page opened that way load the frames.

**Change the words**

All text is plain HTML in `index.html`.

**After changing styles, scripts or pictures**

Run `python render/stamp.py`. It puts a version on each file's address, so returning visitors do not get the new page with old saved styles. To have git refuse a commit when this was forgotten, run `git config core.hooksPath .githooks` once in each new copy of this folder.

**Update your résumé**

Edit `resume-source.html`, print it to `Phone-Hseng-Resume.pdf`, then run `python render/resume.py` to remake the picture that `resume.html` shows.

**Render the chip again**

`render/chip.py` builds and films the whole scene in Blender 5, so there is no model file to keep. The page uses frames 0 to 202, and frame 520 for the picture at the bottom. Rendering them takes roughly half an hour on a fast graphics card.

```
blender -b -P render/chip.py -- --out C:/chip-frames/wide --range 0 202 --scale 200 --samples 96
blender -b -P render/chip.py -- --out C:/chip-frames/tall --portrait --range 0 202 --scale 150 --samples 96
blender -b -P render/chip.py -- --out C:/chip-frames/die --frames 520 --scale 200 --samples 128
python render/encode.py C:/chip-frames/wide chip/wide 2240 40
python render/encode.py C:/chip-frames/tall chip/tall 1170 50
python render/encode.py C:/chip-frames/wide/0050.png chip/still-wide.webp 3840 80
python render/encode.py C:/chip-frames/tall/0050.png chip/still-tall.webp 1350 80
python render/encode.py C:/chip-frames/die/0520.png die.webp 3840 95
ffmpeg -i die.webp -vf "crop=2160:2160,scale=1600:1600" -quality 80 chip/die.webp
```

Frames that already exist are skipped, so use a new folder after changing the scene. Then raise `VERSION` in `chip.js`, so returning visitors get the new frames.

**Update the compiler on the page**

The home page runs a copy of [pycc](https://github.com/phonehseng/pycc) in the visitor's browser. After changing pycc, make a new copy from its folder:

```
git archive --format=zip -o C:/phonehseng.github.io/compiler/pycc.zip HEAD pycc LICENSE
```

**Put your website on phonehseng.com**

Your HTML file needs a host: a service that makes the files available online. GitHub Pages fits this plain HTML website and is available for public repositories on GitHub Free. Your domain's DNS settings then point visitors to that host. You can keep the domain where you purchased it. [GitHub Pages setup](https://docs.github.com/en/pages/getting-started-with-github-pages/creating-a-github-pages-site)

1. **Upload the website.** Create a public GitHub repository named `phonehseng.github.io`. Upload everything in this folder, including `.nojekyll`. Keep `index.html` at the top level; upload the contents, not an enclosing folder or ZIP. Include an empty `.nojekyll` file to serve the static files without Jekyll processing. [Create a Pages site](https://docs.github.com/en/pages/getting-started-with-github-pages/creating-a-github-pages-site)

2. **Turn on hosting.** In the repository, open **Settings → Pages**. Under **Build and deployment**, choose **Deploy from a branch**, then **main** and **/(root)**, and click **Save**. Changes committed to that branch update the site. Check the published address shown on this page. [Configure publishing](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)

3. **Verify you own the domain.** Open your personal GitHub **Settings → Pages → Add a domain**. Enter `phonehseng.com`. GitHub supplies a TXT record with a unique value; add that exact record in your domain's DNS dashboard. Return to GitHub and click **Verify** once available. Keep this TXT record afterward. [Verify a domain](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/verifying-your-custom-domain-for-github-pages)

4. **Connect the domain in GitHub first.** Return to the website repository's **Settings → Pages**. In **Custom domain**, enter `phonehseng.com` and save. GitHub creates a `CNAME` file for this branch-based setup; keep it when updating the website. Its only line should be `phonehseng.com`. You do not need to create it yourself. Do this before changing the website's DNS records. [Connect a custom domain](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/managing-a-custom-domain-for-your-github-pages-site)

5. **Update the website DNS records.** In your domain's DNS dashboard, add the following records. `@` means the bare domain `phonehseng.com`; some providers use a blank field or the full domain instead. Keep the default TTL. The `www` target has no `https://`, slash, or repository name. [GitHub DNS records](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/managing-a-custom-domain-for-your-github-pages-site)

| Type | Name / Host | Value / Target |
| --- | --- | --- |
| A | @ | 185.199.108.153 |
| A | @ | 185.199.109.153 |
| A | @ | 185.199.110.153 |
| A | @ | 185.199.111.153 |
| CNAME | www | phonehseng.github.io |

Replace conflicting parking or old hosting records for `@` and `www`. Keep unrelated records, especially email records: MX, SPF, DKIM, and DMARC. Do not erase the entire DNS zone. Existing apex AAAA records for an old host must also be removed or changed to GitHub's IPv6 values, since mismatched records can prevent HTTPS from working. [HTTPS DNS troubleshooting](https://docs.github.com/en/pages/getting-started-with-github-pages/securing-your-github-pages-site-with-https)

6. **Enable HTTPS.** Allow up to 24 hours for DNS changes and certificate availability. Then return to repository **Settings → Pages** and select **Enforce HTTPS** when enabled. Visit both `https://phonehseng.com` and `https://www.phonehseng.com`; with both records configured, `www` should redirect to the bare domain. [HTTPS setup](https://docs.github.com/en/pages/getting-started-with-github-pages/securing-your-github-pages-site-with-https) · [Custom-domain redirects](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/about-custom-domains-and-github-pages)

To update the site later, upload the changed HTML and any new media or replacement résumé to the same repository. New versions can take up to ten minutes to appear. [Publishing updates](https://docs.github.com/en/pages/getting-started-with-github-pages/creating-a-github-pages-site)

Hosting instructions checked against GitHub's documentation on September 14, 2026. The files are ready for you to publish; no website has been published and no domain settings have been changed.

**Credits**

The chip is an original model, drawn by `render/chip.py`. Headings are set in [Archivo](https://github.com/Omnibus-Type/Archivo) and everything else in [Geist](https://github.com/vercel/geist-font), both SIL Open Font License, loaded from Google Fonts. The name on the lid is set in Segoe UI. The clips in `previews/` show the real projects: Clear Home's map from when it was online, the Letters demo, a training run in the learning lab sped up, and screenshots of Atlas. The DisplayFlip one is a drawing that uses the program's own message and button pictures. The compiler runs on [Pyodide](https://pyodide.org), loaded from jsDelivr when someone presses Run. `og-image.jpg` is a frame of the film, shown when someone shares the link.
