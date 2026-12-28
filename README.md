# SunEscape Canada

A static, zero-build-step website for Canadians to find cheap last-minute flights from **Toronto Pearson (`YYZ`)**, **Winnipeg (`YWG`)**, and **Vancouver (`YVR`)** to safe, warm, dry beach destinations — with direct booking links to **Google Flights** (CAD).

## Automatic Weekly Updates (GitHub Actions)
This project includes a built-in weekly updater:
- **Script:** `scripts/update_deals.py` (pure Python standard library, zero `pip` installs)
- **Schedule:** `.github/workflows/weekly-update.yml` runs **every Monday at 8:00 AM ET (`13:00 UTC`)** — and you can click **Run workflow** manually anytime in GitHub's **Actions** tab.
- **What updates automatically:**
  1. **Official Government of Canada travel advisories** fetched live from `https://data.international.gc.ca/travel-voyage/index-alpha-eng.json` — destinations are automatically moved in or out of the safe list if their advisory level changes.
  2. **Cached 16-day weather forecasts** from Open-Meteo (and the browser also refreshes live weather on every visit).
  3. **Live weekly Google Flights prices in CAD (optional):** To pull live round-trip fares from Google Flights every week, add a repository secret named **`SERPAPI_KEY`** under **Settings → Secrets and variables → Actions**. Without a key, the site keeps clean benchmark CAD estimates and labels them clearly.
- Every run updates `data/deals.json` and commits it back to your repository, which automatically triggers **GitHub Pages**, **Netlify**, or **Cloudflare Pages** to redeploy!

## Features
- **Flexible by default:** Leave dates blank to automatically scan the best dry deals over the upcoming 1–2 weeks.
- **Rain exclusion:** Uses live 16-day forecasts from **Open-Meteo** and automatically excludes destinations with likely rain for that week (adjustable max rain slider, default `≤30%`, plus excludes weeks with `≥2` wet days `≥60%`).
- **Safety filter:** Only shows destinations rated *"Take normal security precautions"* on [travel.gc.ca](https://travel.gc.ca/travelling/advisories). Excluded popular destinations appear transparently in the expandable drawer with official links.
- **Exclude US destinations:** One-click toggle hides Florida & Hawaii routes.
- **Shareable links:** Click **Share** to copy a URL with your exact airport, date, temperature, rain, and US-exclusion filters to send to friends.

## Free Hosting Options

### Option 1: GitHub Pages (Best for Automatic Weekly Updates)
1. Push this folder (including `.github/`, `scripts/`, `data/`, `assets/`, and `index.html`) to a GitHub repository.
2. Go to **Settings → Pages → Build and deployment → Source: Deploy from a branch (`main` / `/ (root)`)**.
3. Go to **Settings → Actions → General → Workflow permissions** and make sure **Read and write permissions** is enabled so the weekly bot can commit updated `data/deals.json`.
4. *(Optional)* Add **`SERPAPI_KEY`** under **Settings → Secrets and variables → Actions** for live weekly Google Flights CAD pricing.

### Option 2: Netlify / Cloudflare Pages (Connected to GitHub)
1. Connect the GitHub repo above with:
   - **Build command:** *(leave blank)*
   - **Publish directory:** `.` (root)
2. Every Monday when GitHub Actions updates `data/deals.json`, Netlify / Cloudflare Pages automatically rebuilds and publishes the fresh deals.

### Option 3: Netlify Drop (Fastest, manual updates)
Drag and drop the `sunescape/` folder (or `sunescape-site.zip`) onto [app.netlify.com/drop](https://app.netlify.com/drop). Live weather still updates automatically on every visit.
