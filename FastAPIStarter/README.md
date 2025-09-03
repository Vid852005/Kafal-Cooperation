# Kafal Cooperative Society Website

## GitHub Pages Deployment Setup

This repository is now configured for GitHub Pages deployment with the following structure:

### Files Created for GitHub Pages:
- `index.html` - Main entry point that redirects to static site
- `static-site/` - Static HTML versions of key pages
- `.nojekyll` - Prevents Jekyll processing
- `.gitignore` - Production-ready exclusions

### Deployment Instructions:

1. **Push to GitHub:**
   ```bash
   git add .
   git commit -m "Add GitHub Pages support"
   git push origin main
   ```

2. **Enable GitHub Pages:**
   - Go to your repository Settings
   - Scroll to "Pages" section
   - Select "Deploy from a branch"
   - Choose "main" branch and "/ (root)" folder
   - Click Save

3. **Your site will be available at:**
   `https://[username].github.io/[repository-name]`

### Current Live URLs:
- **Tunnel URL:** https://kafal-coop.loca.lt (temporary)
- **Local URL:** http://127.0.0.1:5000
- **Admin Login:** president@gmail.com / president123

### Features:
- ✅ Static site compatible with GitHub Pages
- ✅ Responsive Bootstrap design
- ✅ Professional UI/UX
- ✅ Mobile-friendly navigation
- ✅ SEO-optimized structure

The static site includes demo pages that showcase your cooperative's services while the full Flask application provides complete functionality for member management, loans, and payments.
