from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b=p.chromium.launch(headless=True, executable_path="/usr/bin/chromium", args=["--no-sandbox"])
    pg=b.new_page(viewport={"width":1440,"height":900})
    pg.goto("http://localhost:3000/materials.html", wait_until="domcontentloaded")
    pg.wait_for_timeout(500)
    pg.emulate_media(media="print")
    d=pg.evaluate("""() => {const e=document.getElementById('pw-edition-dock'); return e?getComputedStyle(e).display:'NO_DOCK'}""")
    print("打印媒体下切换器display:", d)
    b.close()
