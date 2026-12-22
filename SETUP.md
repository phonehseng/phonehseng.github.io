# Your personal website

The home page is `index.html`, its look is `site.css`, and `chip.js` moves the chip as you scroll. The frames it shows are in `chip/wide` (computers) and `chip/tall` (phones). To see changes before publishing, run `python -m http.server` in this folder and open `http://localhost:8000`. Opening the file by double-clicking shows the words but not the chip, because browsers do not let a page opened that way load the frames.

**Change the words**

All text is plain HTML in `index.html`. Each `<section class="beat">` is one stop of the film, and `data-from` and `data-to` say which frames play while it is on screen.

**Update your résumé**

Edit `resume-source.html`, print it to `Phone-Hseng-Resume.pdf`, then run `python render/resume.py` to remake the picture that `resume.html` shows.

**Render the chip again**

`render/chip.py` builds and films the whole scene in Blender 5, so there is no model file to keep. A full set takes roughly half an hour on a fast graphics card.

```
blender -b -P render/chip.py -- --out C:/chip-frames/wide --samples 160
blender -b -P render/chip.py -- --out C:/chip-frames/tall --portrait --samples 128
python render/encode.py C:/chip-frames/wide chip/wide 1920 60
python render/encode.py C:/chip-frames/tall chip/tall 780 58
```

Frames that already exist are skipped, so use a new folder after changing the scene. Then raise `VERSION` in `chip.js`, so returning visitors get the new frames.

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

The chip is an original model, drawn by `render/chip.py`. The typeface is [Geist](https://github.com/vercel/geist-font), SIL Open Font License, loaded from Google Fonts. The name on the lid is set in Segoe UI. `clear-home-hd.webp` is a recording of Clear Home from when it was online. `letters-demo.mp4` and `atlas-demo.webp` come from the demo recordings in those projects' repositories. `og-image.jpg` is a frame of the film, shown when someone shares the link.
