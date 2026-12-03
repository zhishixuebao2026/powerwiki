from playwright.sync_api import sync_playwright
OUT='/workspace/验收截图/audit-1204/U8-before'
with sync_playwright() as p:
    b=p.chromium.launch(headless=True, executable_path="/usr/bin/chromium", args=["--no-sandbox"])
    for w,name in [(1440,'1440'),(390,'390')]:
        pg=b.new_page(viewport={"width":w,"height":900})
        pg.goto("http://localhost:3000/characters.html", wait_until="domcontentloaded")
        pg.wait_for_timeout(1500)
        # 滚动确保卡片图加载
        pg.evaluate("window.scrollTo(0,600)"); pg.wait_for_timeout(800)
        pg.screenshot(path=f"{OUT}/characters-{name}.png")
        pg.close()
    b.close()
