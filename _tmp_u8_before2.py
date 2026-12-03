from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b=p.chromium.launch(headless=True, executable_path="/usr/bin/chromium", args=["--no-sandbox"])
    pg=b.new_page(viewport={"width":1440,"height":900})
    pg.goto("http://localhost:3000/index.html", wait_until="domcontentloaded")
    pg.wait_for_timeout(1500)
    el=pg.query_selector('.home-dossiers')
    if el: el.screenshot(path="/workspace/验收截图/audit-1204/U8-before/home-cards-1440.png")
    b.close()
