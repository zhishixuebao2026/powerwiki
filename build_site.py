#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
衡天⊙ PowerWiki Static Site Builder v9.1
Updated for 《衡天⊙ 多维战力量级体系（第六版）》 & Full-Text Character Dossiers
"""

from __future__ import annotations

import html
import json
import posixpath
import re
import struct
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
DOCS_DIR = DATA_DIR / "docs"
TIER_OUT_DIR = ROOT / "tier"
CHAR_OUT_DIR = ROOT / "character"
JS_OUT_DIR = ROOT / "static" / "js"

RULES_MD_PATH = DOCS_DIR / "衡天量级体系【第六版·最新】.md"
MATERIALS_MD_PATH = DOCS_DIR / "材质与破坏能量数据库（新）.md"
EDITIONS_PATH = DATA_DIR / "editions.json"
SKINS_OUT_DIR = ROOT / "skins"
_EDITIONS_CACHE: Optional[Dict[str, Any]] = None


# 皮肤状态栏明暗映射，共 36 套。判定方法：渲染每套皮肤，取状态栏正下方
# (195, 22) 处像素背后首个非透明背景色，按 0.2126R+0.7152G+0.0722B 求亮度，
# ≥128 判浅 -> default，<128 判深 -> black。用「整页亮度中位数」会被正文里的
# 深色卡片/图片拉偏（xiayouzhe-sujuan 就是这样被漏判过一次），故不再使用。
# 只决定 iOS 主屏状态栏的文字/底色，与顶栏几何无关：顶栏避让一律由源页面
# 自带的 env(safe-area-inset-top) 自适应处理（配合 viewport-fit=cover）。
# 已知边界：31/36 套源自带 data-theme 双主题并跟随系统深色模式，深色模式下
# 页面底色会变近黑；iOS 状态栏样式在 PWA 启动时锁定、运行时改 meta 不可靠，
# 因此本表保证的是默认（系统浅色）模式下的正确性。复判脚本见 tools/audit_site.py。
# 本表固化在源码中，重建不依赖任何 /tmp 临时文件。
SKIN_STATUS_BAR_MODE: Dict[str, str] = {
    "bronze-coffin": "default",
    "divinity-gilt": "default",
    "divinity-seal": "default",
    "divinity-starember": "default",
    "futan-abyss": "default",
    "guchensha-molong": "default",
    "jiangwuye-eclipsring": "black",
    "jiangwuye-starvortex": "black",
    "linfei-crystal": "default",
    "linfei-inkseal": "default",
    "material-shatter": "default",
    # 2026-11-22 新增 2 套材质页（衡尺标本志/轨观碎星），首屏均亮色
    "material-specimen": "default",
    "material-orbital": "default",
    "moonfile": "default",
    "observatory": "black",
    "ruphas-crimson": "black",
    "tianren-register": "black",
    "xiayouzhe-sujuan": "default",
    "xuanheng": "default",
    "xuanji": "black",
    "yog-bronze-key": "default",
    "yog-teal-vortex": "default",
    "zhigaowangzuo-rilun": "black",
    "zhigaowangzuo-yihuan": "black",
    "zhuban": "black",
    "xuezhishaonv-sujian": "default",
    "nvwa-xuanqiong": "black",
    "nvwa-boshan": "black",
    "zhangyan-zifu": "default",
    "xuqing-qingchuan": "default",
    "sunwukong-lingxiao": "default",
    "shangdi-jinian": "default",
    "pangu-hunyuan": "black",
    "xuezhishaonv-xingyi": "black",
    "guchensha-yunzhan": "default",
    "juxingzhihui-lingchun": "black",
    "sunwukong-lingtai": "black",
    "mozhe-mijing": "default",
    "mozhe-xingluo": "black",
    "mozhe-qingke": "black",
    "starkiller-chixiao": "black",
    "starkiller-liexing": "black",
    "xingshen-heng": "black",
    "xingshen-zhixing": "black",
    "baiguang-gufeng": "black",
    "baiguang-huanji": "black",
    "shiva-yeke": "black",
    # 2026-11-20 新增 8 套（三世铜棺/盘古/御兔/罗峰/魔术王），首屏均亮色米纸顶栏
    "tongguan-danshu": "default",
    "yutu-shuanghao": "default",
    "pangu-tianguang": "default",
    "luofeng-xingcha": "default",
    "pangu-honglu": "default",
    # 2026-11-21 新增 3 套（苏昼 2 / 三世铜棺 1），首屏均亮色米纸顶栏
    "suzhou-hanke": "default",
    "tongguan-yunchi": "default",
    "suzhou-zhoutian": "default",
    # 2026-12-08 新增 7 套（128.zip：宙斯/毗湿奴/陆压/毘卢遮那佛×2/无限宝石/莫哲），首屏均亮色
    "zeus": "default",
    "vishnu": "default",
    "luya": "default",
    "pilu": "default",
    "pilu-glm": "default",
    "wuxian-infinity": "default",
    "mozhe-garden": "default",
    # 2026-12-08 新增 7 套（1288.zip + 天师包）：izanagi/rules-v6 深色首屏，其余亮色
    "odin": "default",
    "izanagi": "black",
    "izanagi-gemini": "default",
    "yuanshi": "default",
    "tianshi": "default",
    "zeus-fable": "default",
    "rules-v6": "black",
    # 2026-12-10 天师第二套皮肤「衡天」（K3.1PROMAX_gemini-4-neon_OPUS5.5 天师定级页面）：亮色米黄首屏
    "tianshi-hengtian": "default",
}


def editions_manifest() -> Dict[str, Any]:
    """Page-skin registry (data/editions.json). One entry == one whole-page design."""
    global _EDITIONS_CACHE
    if _EDITIONS_CACHE is None:
        try:
            payload = json.loads(EDITIONS_PATH.read_text(encoding="utf-8"))
        except FileNotFoundError:
            payload = {"default": "default", "editions": [{"id": "default", "name": "默认", "pages": {"home": "index.html"}}]}
        eds = [e for e in payload.get("editions", []) if e.get("id") and e.get("pages")]
        if not eds:
            eds = [{"id": "default", "name": "默认", "pages": {"home": "index.html"}}]
        default_id = payload.get("default") or eds[0]["id"]
        if default_id not in {e["id"] for e in eds}:
            default_id = eds[0]["id"]
        _EDITIONS_CACHE = {"default": default_id, "editions": eds}
    return _EDITIONS_CACHE


def _rel_from(page_dir: str, target: str) -> str:
    """Relative URL from a page directory ('' or 'tier') to a repo-root-relative target."""
    start = page_dir.strip("/") or "."
    return posixpath.relpath(target, start)


# 升格为某栏目默认页的皮肤：该栏目的切换器里，「默认」卡片用皮肤自己的名字，
# 否则点进去是大圣凌霄、卡片却写"建筑感栅格"，名不副实。
DEFAULT_ALIAS = {
    "character-yutu": (
        "月牍",
        "月面卷宗，无淡入频闪的整页版式（御兔默认页）。",
        "static/img/editions/moonfile.jpg",
    ),
    "character-sunwukong": (
        "大圣凌霄",
        "齐天大圣山巅红日、金箍棒与仙鹤，宣纸水墨亮色版。",
        "static/img/editions/sunwukong-lingxiao.jpg",
    ),
    "character-zhigaowangzuo": (
        "浑天环",
        "金线浑天仪环，猩红核心，观测台刻度。",
        "static/img/editions/zhigaowangzuo-yihuan.jpg",
    ),
    # 材质/规则升格页：升格皮肤已从登记表移除、切换器里没有它自己的卡，
    # 所以 default 卡不能删（删了就没「当前」标识），而是改名成升格皮肤真名。
    "materials": (
        "碎极",
        "材质碎极整页，粒子碎裂质感（默认材质页）。",
        "static/img/editions/material-shatter.jpg",
    ),
    "rules": (
        "候星",
        "候星观测台整页，刻度星图（默认规则页）。",
        "static/img/editions/observatory.jpg",
    ),
}

# 升格为整页默认的角色：character/<slug>.html 由 build_*_default_from_* 直接从
# 皮肤整页写出，标准角色页（带 .fade-on-load 频闪立绘）绝不落盘。
# 2026-11-27 玉兔「有时进会闪屏的旧默认」根因就是构建走「先写标准页、再覆盖」
# 两步链路；覆盖一旦没跑全（源缺失、构建中断、CDN/SW 命中旧产物），旧默认就暴露。
# 从源头不生成标准页 + build 末尾硬断言，双保险根治。
PROMOTED_CHARACTER_SLUGS = {
    "yutu", "xuqing", "shangdi", "sunwukong", "zhigaowangzuo",
    # 2026-11-28 用户指定：以下 5 套皮肤整页升格为对应角色默认页。
    "pangu", "starkiller", "nvwa", "shiva", "juxingzhihui",
    # 2026-11-29 用户指定第二批 17 套升格默认页。
    "xiayouzhe", "futan", "guchensha", "luofeng", "tongguan", "zhangyan",
    "jiangwuye", "linfei", "lufasi", "xuezhishaonv", "yog", "baiguang",
    "suzhou", "xingshen", "mozhe", "tianren", "divinity",
    # 2026-12-08 用户上传 128.zip：4 个新角色的整页定级页升格为默认角色界面。
    "zeus", "vishnu", "luya", "pilu",
    # 2026-12-08 用户上传 1288.zip + 天师包：4 个新角色整页升格为默认角色界面。
    "odin", "izanagi", "yuanshi", "tianshi",
}

# 第二批升格（5 个）的「皮肤 id → 角色 slug → 产物基底」映射。
# 与第一批（React 整页全内联）不同：这些皮肤的图片 / 字体 / assets 仍留在
# skins/<id>/ 产物目录里（尤其 shiva 的 assets/reader.js、art/*.jpg 是外链）。
# 所以默认页不重新实现整页，而是**以 build_skin_editions 已生成的产物页为
# 基底**，只注入一个 <base href="../skins/<id>/"> 让所有相对路径（../../static
# 站内资源、./assets / ./art 皮肤资源、../<其它皮肤> 切换器链接）仍按产物目录
# 解析——画面、交互、切换器零改动，杜绝「升格把顶栏/图片改坏」。
PROMOTED_PRODUCT_DEFAULTS = [
    # (slug, edition id) —— 第一批（2026-11-28）
    ("pangu", "pangu-hunyuan"),
    ("starkiller", "starkiller-chixiao"),
    ("nvwa", "nvwa-boshan"),
    ("shiva", "shiva-yeke"),
    ("juxingzhihui", "juxingzhihui-lingchun"),
    # 第二批（2026-11-29）：用户点名 17 套
    ("xiayouzhe", "xiayouzhe-sujuan"),
    ("futan", "futan-abyss"),
    ("guchensha", "guchensha-molong"),
    ("luofeng", "luofeng-xingcha"),
    ("tongguan", "tongguan-yunchi"),
    ("zhangyan", "zhangyan-zifu"),
    ("jiangwuye", "jiangwuye-starvortex"),
    ("linfei", "linfei-crystal"),
    ("lufasi", "ruphas-crimson"),
    ("xuezhishaonv", "xuezhishaonv-sujian"),
    ("yog", "yog-teal-vortex"),
    ("baiguang", "baiguang-gufeng"),
    ("suzhou", "suzhou-zhoutian"),
    ("xingshen", "xingshen-heng"),
    ("mozhe", "mozhe-mijing"),
    ("tianren", "tianren-register"),
    ("divinity", "divinity-seal"),
    # 2026-12-08 新增 4 角色（128.zip）。毘卢遮那佛两套：pilu 做默认、pilu-glm 做皮肤。
    ("zeus", "zeus"),
    ("vishnu", "vishnu"),
    ("luya", "luya"),
    ("pilu", "pilu"),
    # 2026-12-08 新增 4 角色（1288.zip + 天师包）。伊邪那岐两套：izanagi 做默认、izanagi-gemini 做皮肤。
    ("odin", "odin"),
    ("izanagi", "izanagi"),
    ("yuanshi", "yuanshi"),
    ("tianshi", "tianshi"),
]


_CHAR_NAME_CACHE: dict[str, str] = {}


def character_display_name(slug: str) -> str:
    """角色显示名（切换器上「返回×××角色页」要用），只在首次调用时读一次 JSON。"""
    if not _CHAR_NAME_CACHE:
        try:
            payload = json.loads((DATA_DIR / "characters.json").read_text(encoding="utf-8"))
            chars = payload.get("characters", payload) if isinstance(payload, dict) else payload
            for c in chars:
                if c.get("slug"):
                    _CHAR_NAME_CACHE[c["slug"]] = c.get("name") or c["slug"]
        except Exception:
            pass
    return _CHAR_NAME_CACHE.get(slug, "")


def dock_back_target(page_dir: str, section: str, current: str, default_id: str) -> tuple[str, str, str, list]:
    """切换器左侧那颗按钮：回**角色档案 / 本栏目正式页**，不再一律退回首页。

    角色栏目（含某一角色的各类皮肤版式，以及「大圣凌霄」这种升格成默认页的
    整页）一律回 `characters.html`「角色档案」列表（2026-11-25 用户第二次纠正：
    从皮肤退出来是想回档案列表接着挑下一个角色看，不是回这一个角色的详情页，
    也不是回首页）。角色详情页降为面板底部的次级入口，想接着读同一个角色也
    只多一次点击。规则 / 材质皮肤同理回本栏目正式页；`默认` 版式本身没有上一
    级（首页、规则页、材质页那几张主站页），才退回首页。

    返回 (href, 说明文案, 图标名, 次级入口列表[(href, 文案)])。
    """
    home = (_rel_from(page_dir, "index.html"), "返回主站首页", "home", [])
    if section.startswith("character-"):
        slug = section[len("character-"):]
        name = character_display_name(slug)
        alt = []
        if current != default_id:
            alt.append((_rel_from(page_dir, f"character/{slug}.html"),
                        f"回{name}页面" if name else "回角色页面"))
        return (_rel_from(page_dir, "characters.html"), "返回角色档案", "back", alt)
    if current == default_id:
        return home
    if section == "rules":
        return (_rel_from(page_dir, "rules.html"), "返回规则页", "back", [])
    if section == "materials":
        return (_rel_from(page_dir, "materials.html"), "返回材质页", "back", [])
    return home


def edition_launcher_html(page_dir: str, section: str, current_id: Optional[str] = None,
                          current_label: Optional[tuple] = None) -> str:
    """只在「当前栏目真有对应页面」的皮肤之间提供切换；不足两套就不挂切换器。

    current_label=(名称, 说明, 缩略图)：当前页若是升格默认页，卡片上显示的是
    升格皮肤自己的名字，而不是「默认」那条通用说明。
    """
    manifest = editions_manifest()
    current = current_id or manifest["default"]

    # 已升格为角色默认页的皮肤不再作为"可切换皮肤"列出（「月牍」→ 御兔默认页、
    # 「青川卷帙」→ 许青默认页、「创世纪年」→ 上帝默认页、「大圣凌霄」→ 孙悟空
    # 默认页）。都已从 editions.json 移除，这里留作防御，避免以后手工回填登记表
    # 时又把默认页自己列成一张皮肤卡片。
    promoted_defaults = {"moonfile", "xuqing-qingchuan", "shangdi-jinian", "sunwukong-lingxiao", "zhigaowangzuo-yihuan", "material-shatter", "observatory"}
    # 2026-11-29 用户："切到别的皮肤，默认的又回到切换器了" + "当前的应该自动置顶"。
    # 第二/三批升格角色的升格皮肤仍留在登记表、切换器里已有它自己的卡；而 default 卡
    # 指向的正是这同一套皮肤的默认页（character/<slug>.html），内容重复、是旧默认残留。
    # 站在皮肤页视角这张卡会重新冒出来（上次只给默认页做了删卡后处理，皮肤页走另一条
    # 生成路径没覆盖，才反复复发）。从源头不生成它，默认页/皮肤页一次覆盖。
    # 第一批（DEFAULT_ALIAS 有条目）升格皮肤已从登记移除、default 卡改名顶上（月牍/
    # 大圣凌霄/碎极/候星…）是唯一回默认入口，保留不删。
    strip_default = (
        section not in DEFAULT_ALIAS
        and section.startswith("character-")
        and section[len("character-"):] in PROMOTED_CHARACTER_SLUGS
    )
    applicable = []
    for ed in manifest["editions"]:
        if ed.get("id") in promoted_defaults:
            continue
        pages = ed.get("pages") or {}
        target = pages.get(section)
        if not target:
            continue  # 这套皮肤没有这一栏，不列出来，避免把用户带到别的页面
        if strip_default and ed["id"] == manifest["default"]:
            continue
        applicable.append((ed, target))

    if len(applicable) < 2:
        if strip_default and applicable:
            # 删掉 default 后只剩 1 套皮肤：不挂切换开关，但务必保留 home-btn
            # 「← 返回角色档案」——它是皮肤页回主站的唯一路，不能随切换器一起消失。
            back_href, back_label, back_icon, _ = dock_back_target(
                page_dir, section, current, manifest["default"]
            )
            return (
                '<div class="pw-edition-dock" id="pw-edition-dock">'
                f'<a class="pw-edition-home-btn" href="{esc(back_href)}" title="{esc(back_label)}" '
                f'aria-label="{esc(back_label)}">{SVGS[back_icon]}</a>'
                '</div>'
            )
        return ""

    # 2026-11-29 用户："切换器里面目前用的不是应该自动置顶吗，怎么还有在下面的"。
    # 稳定排序把当前卡挪到第一位，其余保持登记表顺序；对所有页面（默认页/皮肤页/
    # 材质/规则）统一生效，避免当前项被 default 卡或其它卡挤到中间。
    applicable.sort(key=lambda pair: 0 if pair[0]["id"] == current else 1)

    cards = []
    for ed, target in applicable:
        href = _rel_from(page_dir, target)
        is_current = ed["id"] == current
        ed_name = ed.get("name") or ed["id"]
        ed_note = ed.get("note") or ""
        thumb = ed.get("thumb")
        # 升格默认页在某栏目里的"真名"：该栏目的 default 卡片不该再写通用说明，
        # 否则切换器里「默认 / 建筑感栅格」点进去却是别的设计，名不副实。
        if ed["id"] == manifest["default"] and section in DEFAULT_ALIAS:
            ed_name, ed_note, thumb = DEFAULT_ALIAS[section]
        if is_current and current_label:
            ed_name, ed_note, thumb = current_label
        thumb_html = (
            f'<span class="pw-edition-thumb"><img src="{esc(_rel_from(page_dir, thumb))}" alt="" loading="lazy" decoding="async"></span>'
            if thumb
            else '<span class="pw-edition-thumb"></span>'
        )
        card_cls = "pw-edition-card is-current" if is_current else "pw-edition-card"
        aria = ' aria-current="page"' if is_current else ""
        now_badge = '<span class="pw-edition-now">当前</span>' if is_current else ""
        cards.append(
            f'<a class="{card_cls}" data-edition-id="{esc(ed["id"])}" href="{esc(href)}"{aria}>'
            + thumb_html
            + '<span class="pw-edition-meta">'
            + f'<span class="pw-edition-name">{esc(ed_name)}{now_badge}</span>'
            + (f'<span class="pw-edition-tag">{esc(ed.get("tag"))}</span>' if ed.get("tag") else "")
            + f'<span class="pw-edition-note">{esc(ed_note)}</span>'
            + "</span></a>"
        )

    # 站在皮肤版式（或升格默认页）上时，永远留一条回主站的路；「回角色档案 /
    # 回规则页 / 回材质页」摆在首位，本角色详情页与主站首页降为次级小字。
    home_href = _rel_from(page_dir, "index.html")
    back_href, back_label, back_icon, back_alts = dock_back_target(page_dir, section, current, manifest["default"])
    if back_href != home_href:
        alts_html = "".join(
            f'<a class="pw-edition-foot-home" href="{esc(h)}">{esc(t)}</a>' for h, t in back_alts
        )
        back_home = (
            f'<a class="pw-edition-home" href="{esc(back_href)}" title="{esc(back_label)}">'
            f'<span aria-hidden="true">←</span> {esc(back_label)}</a>'
            + alts_html
            + f'<a class="pw-edition-foot-home" href="{esc(home_href)}">返回主站首页</a>'
        )
    else:
        back_home = (
            f'<a class="pw-edition-home" href="{esc(home_href)}">'
            '<span aria-hidden="true">←</span> 返回主站首页</a>'
        )

    # 底部说明顺带指路：左箭头到底去哪，省得每次都要先点一下才知道。
    foot_note = (
        f"左箭头{back_label.replace('返回', '回')}；只列出与本页对应的皮肤。"
        if back_href != home_href
        else "只列出与本页对应的皮肤；换页后入口随页面走。"
    )

    count = len(applicable)
    return (
        '<div class="pw-edition-dock" id="pw-edition-dock">'
        f'<a class="pw-edition-home-btn" href="{esc(back_href)}" title="{esc(back_label)}" '
        f'aria-label="{esc(back_label)}">{SVGS[back_icon]}</a>'
        '<button type="button" class="pw-edition-toggle" id="pw-edition-toggle" aria-expanded="false" aria-controls="pw-edition-panel" title="切换页面皮肤">'
        '<span class="pw-edition-glyph" aria-hidden="true">⊙</span><span class="pw-edition-label">皮肤</span></button>'
        f'<div class="pw-edition-panel" id="pw-edition-panel" data-current-edition="{esc(current)}" hidden>'
        '<div class="pw-edition-head"><span class="pw-edition-title">本页皮肤</span>'
        f'<span class="pw-edition-sub">同一内容 · {count} 套皮肤</span></div>'
        f'<div class="pw-edition-list">{"".join(cards)}</div>'
        f'<div class="pw-edition-foot">{back_home}'
        f'<span class="pw-edition-foot-note">{esc(foot_note)}</span></div>'
        "</div></div>"
    )


def strip_default_card_from_dock(doc: str) -> str:
    """升格默认页后处理：删掉切换器里冗余的「默认」卡（data-edition-id="default"）。

    为什么第二批/第三批会有这张卡：这两批的升格皮肤**仍留在 editions.json**，切换器里
    已经有它自己的 is-current 卡（如 pangu-hunyuan）。而基底产物页是站在"皮肤页"视角
    生成的，切换器里额外带了一张指向默认页自己的「默认 / 建筑感栅格」卡——升格成默认
    页后，这张卡点了还是回到当前页，纯属旧默认残留（用户 2026-11-29："默认你压根没删"）。
    第一批（御兔/大圣凌霄/浑天环）因升格皮肤已从登记移除、切换器里没有自己的卡，用
    DEFAULT_ALIAS 把这张卡改名顶上；这批有独立卡，所以直接删除，避免两张同内容卡。

    处理：删卡 + 把「同一内容 · N 套皮肤」计数减 1；若删后只剩 1 张卡（该角色仅此一套
    皮肤、无其它可切），把 toggle 与 panel 一并移除，只留 home-btn（返回角色档案入口），
    避免出现"点开只有一张卡"的空切换器。editions.js 对 btn/panel 缺失有容错（boot 早退）。
    """
    # 1) 删掉 default 卡整段（class 可能带 is-current，用 [^"]* 兜住）
    doc, n = re.subn(
        r'<a class="pw-edition-card[^"]*"\s+data-edition-id="default"[^>]*>.*?</a>',
        "", doc, count=1, flags=re.S,
    )
    if not n:
        return doc  # 幂等：已删过 / 本就没有

    # 2) 版式计数减 1
    def _dec(m):
        return f'同一内容 · {max(1, int(m.group(1)) - 1)} 套皮肤'
    doc = re.sub(r'同一内容 · (\d+) 套皮肤', _dec, doc, count=1)

    # 3) 若只剩 1 张卡，移除切换开关与面板（保留 home-btn 返回入口）
    remain = len(re.findall(r'<a class="pw-edition-card', doc))
    if remain <= 1:
        doc = re.sub(
            r'<button type="button" class="pw-edition-toggle".*?</button>',
            "", doc, count=1, flags=re.S,
        )
        # panel 是 dock 内最后一个子块：从 <div class="pw-edition-panel" 到其闭合。
        # 用集中于 id 的锚点做平衡扫描，避免非贪婪正则误截。
        start = doc.find('<div class="pw-edition-panel"')
        if start != -1:
            depth = 0
            i = start
            while i < len(doc):
                if doc.startswith('<div', i):
                    depth += 1
                elif doc.startswith('</div>', i):
                    depth -= 1
                    if depth == 0:
                        doc = doc[:start] + doc[i + 6:]
                        break
                i += 1
    return doc


SKIN_FONT_STACKS = {
    # 皮肤自带的子集字体在 ZIP 里没有随包发出，缺文件时整页会退成方框。
    # 构建时把四个字体族改指站内自托管的思源黑体 / 思源宋体 / Space Grotesk。
    "HT Sans": '"Noto Sans SC Variable","Noto Sans SC","PingFang SC","Microsoft YaHei",sans-serif',
    "HT Serif": '"Noto Serif SC Variable","Noto Serif SC","Songti SC",serif',
    "HT Brush": '"Noto Serif SC Variable","Noto Serif SC","Songti SC",serif',
    "HT Mono": '"Space Grotesk Variable","Noto Sans SC Variable",ui-monospace,monospace',
}

# 站内自托管字体族名（index.css 里 @font-face 的 font-family）。
_SITE_SERIF = '"Noto Serif SC Variable","Noto Serif SC","Songti SC",serif'
_SITE_SANS = '"Noto Sans SC Variable","Noto Sans SC","PingFang SC","Microsoft YaHei",sans-serif'
# 部分整页皮肤把字体栈放在 :root 的 --serif/--sans/--display/--garamond 变量里，
# 且字体二进制未随包发出（静态 @font-face 或运行时 style 注入都会 404）。
# 直接把这些变量定义整体改指站内字体，坏 @font-face 随后被删除。
_SKIN_ROOT_FONT_VARS = [
    # (变量名, 站内字体栈)  —— 长名在前，逐个替换
    ("--garamond", _SITE_SERIF),
    ("--display", _SITE_SERIF),
    ("--serif", _SITE_SERIF),
    ("--sans", _SITE_SANS),
]

SKIN_FONT_SHEETS = [
    "static/fonts/noto-sans-sc/index.css",
    "static/fonts/noto-serif-sc/index.css",
    "static/fonts/space-grotesk/index.css",
]

# 皮肤页补齐字体：
# 1) 所有皮肤页都需要的站点变量字体表（editions.css 的字体栈第一位用它，
#    过去只有 font_rewrite 皮肤注入，其余皮肤每页约 34 个元素悄悄回退）。
_SITE_FONT_SHEET = "static/fonts/noto-sans-sc/index.css"
# 皮肤页至少要这两张变量字体表（黑体 + 宋体）。分片按 unicode-range 按需下载，
# 未被页面用到的分片不会请求，所以整表引入的代价只有几十 KB 的 CSS 文本。
_SITE_FONT_SHEET_PAIR = [
    "static/fonts/noto-sans-sc/index.css",
    "static/fonts/noto-serif-sc/index.css",
]
# 2) 页面已声明字体族但从未声明 @font-face 的皮肤，按需注入本地补齐表。
SKIN_FIX_FONT_IDS = {
    "zhigaowangzuo-yihuan",    # JetBrains Mono
    "xiayouzhe-sujuan",        # Cormorant Garamond / LXGW WenKai
}
SKIN_EXTRA_STYLE_SHEETS = {
    # 衡天三层字体：本次补齐了 fonts.css 声明的 5 个 woff2 并补 ← ⇒ 等符号字形，
    # 但源页没有 <link> 这张表，构建期补上（不改动原定级正文与规则内容）。
    "zhuban": ["skins/zhuban/fonts/fonts.css"],
}


def strip_dead_font_urls(doc: str, page_dir: str) -> str:
    """删掉 src 里指向不存在字体文件的备用 url（如内联 base64 后的死链）。

    这些 url 排在真实字体之后，浏览器永远不会请求，视觉零影响，
    但会在 HTML 里留下无效路径，排查 404 时造成干扰。
    """
    def repl(m: re.Match) -> str:
        u = next((g for g in m.groups() if g), "").split("?", 1)[0].split("#", 1)[0]
        if not u or u.startswith("data:") or u.startswith("http"):
            return m.group(0)
        p = ROOT / u.lstrip("/") if u.startswith("/") else ROOT / page_dir / u
        return "" if not p.exists() else m.group(0)
    # url('x.woff2') / url("x.woff2") / url(x.woff2) 三种写法都要覆盖
    return re.sub(
        r",\s*url\(\s*(?:'([^'\n]+?\.woff2)'|\"([^\"\n]+?\.woff2)\"|([^)'\"\n]+?\.woff2))\s*\)"
        r"(?:\s*format\(\s*['\"][^)'\"]+['\"]\s*\))?",
        repl,
        doc,
        flags=re.I,
    )


def patch_skin_fonts(doc: str) -> str:
    """Rewrite a skin's font families to the site's self-hosted fonts."""
    # 1. 去掉指向不存在的字体二进制的 @font-face（两种写法都覆盖）：
    #    - 静态 CSS：@font-face{...url(./assets/fonts/heng-*.woff2)...}
    #    - 运行时 JS：z0.map(...) 生成、document.head 注入的 @font-face 模板串
    doc = re.sub(r"@font-face\{[^{}]*?\.\/assets\/fonts\/[^{}]*?\}", "", doc)
    #    1b. 运行时字体注入：把整段 `...style); Ns.textContent=M0; document.head.appendChild(Ns)`
    #        里的注入内容置空——保留 DOM 逻辑不变，只是不再注册指向缺失文件的 @font-face。
    #        用非贪婪匹配锁定 textContent= 赋值那一句。
    #    用 lambda 返回纯 ""（不用替换串里的 \" ——那会把反斜杠写进打包 JS，整包崩溃）
    doc = re.sub(
        r"(\.textContent=)([A-Za-z_$][\w$]*)(\s*;\s*document\.head\.appendChild)",
        lambda m: m.group(1) + '""' + m.group(3),
        doc,
    )
    # 2. :root 里的字体变量（--serif/--sans/--display/--garamond）改指站内字体栈。
    #    只匹配变量定义整段：`--xxx:...;`，分号前允许任意引号/逗号/括号内容。
    for var, stack in _SKIN_ROOT_FONT_VARS:
        doc = re.sub(
            r"(--" + re.escape(var.lstrip("-")) + r":)[^;}]*",
            lambda m, s=stack: m.group(1) + s,
            doc,
        )
    # 3. HT Sans / HT Serif / HT Brush / HT Mono -> 站内字体栈（旧皮肤：裸族名出现在 font-family: 后）
    #    先换长的名字，避免 "HT Sans" 先于 "HT Sans SC" 之类被误伤
    for name in sorted(SKIN_FONT_STACKS, key=len, reverse=True):
        stack = SKIN_FONT_STACKS[name]
        doc = re.sub(
            r"(?<=font-family:)" + re.escape(name) + r"(?=\s*[,;}\"'])",
            stack,
            doc,
        )
    return doc


# ── 重复目录去重（构建期真删，非 CSS 隐藏）────────────────────────────────
# 部分整页皮肤（弗坦系列等）自带「顶部导航 + 底部可展开目录」两套目录：
# 顶部是 fixed top-0 导航栏，底部是 React 运行时渲染的独立组件，其
# return 形如：
#   return e.jsxs("div",{className:"fixed inset-x-0 bottom-0 z-40 lg:hidden",
#                        children:[ … "data-dock-toggle":!0 … ]})
# 这个底部 dock 在移动端显示（lg:hidden），与顶部导航构成上下两个目录，重复。
#
# 构建期做两步「真删」，React 运行时连这个组件都不会挂载：
#   ① 把 dock 组件的整个 return 表达式替换成 `return null`（不再生成 DOM）；
#   ② 把该组件唯一的 e.jsx(...) 挂载点替换成 `null`（组件不挂载，其内部
#      useEffect 注册的滚动监听、每次滚动的 setState 也不会再执行）。
#   组件定义与函数体其余字节一字不动、hooks 顺序不变 —— JS 语法风险为零。
#   顶部导航、构建器注入的「⊙ 皮肤」切换器、页面正文全部保留。
#
# 判定只认结构指纹，绝不认皮肤 id：
#   ① 命中 className 含 `fixed … bottom-0 … lg:hidden`（移动端底部 dock）；
#   ② 该 return 表达式内含 `data-dock-toggle`（确认是目录 dock，不是别的底栏）；
#   ③ 括号严格配平、替换边界精确到匹配的 `)`；
#   ④ 挂载点只在「组件定义唯一 + 调用点唯一」时才摘，否则跳过（fail-safe）。
# 任何皮肤（现有 + 未来新增）只要带这个结构就自动去重；不带的原样不动。
# 单个候选不成立时「跳过并继续找下一个」，不提前 break —— 避免文档里先出现
# 同款非目录底栏时漏掉后面真正的 dock。配平失败一律跳过并告警，绝不产出坏 bundle。
_DOCK_CLASS_RE = re.compile(r'className:"fixed[^"]*bottom-0[^"]*lg:hidden[^"]*"')


def _match_return_paren(doc: str, op: int, win: int = 80000) -> int:
    """从 '(' 位置 op 起，只在 code 状态数圆括号（跳过字符串/模板/注释），
    返回与之匹配的 ')' 下标；失配返回 -1。"""
    depth = 0
    k = op
    end = op + win
    st = "code"
    n = len(doc)
    while k < n and k < end:
        c = doc[k]
        nx = doc[k + 1] if k + 1 < n else ""
        if st == "code":
            if c == '"' or c == "'":
                st = c
            elif c == "`":
                st = "tpl"
            elif c == "/" and nx == "/":
                st = "lc"
            elif c == "/" and nx == "*":
                st = "bc"
            elif c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    return k
        elif st in ('"', "'"):
            if c == "\\":
                k += 1
            elif c == st:
                st = "code"
        elif st == "tpl":
            if c == "\\":
                k += 1
            elif c == "`":
                st = "code"
        elif st == "lc":
            if c == "\n":
                st = "code"
        elif st == "bc":
            if c == "*" and nx == "/":
                st = "code"
                k += 1
        k += 1
    return -1


def _dock_component_name(doc: str, ret: int):
    """从 dock 组件的 return 位置向前找出所属函数名。仅当函数定义唯一、
    JSX 调用点也唯一时才返回名字，否则返回 None（fail-safe，不摘挂载点）。"""
    fs = doc.rfind("function ", 0, ret)
    if fs < 0:
        return None
    m = re.match(r"function\s+(\$?\w+)\s*\(", doc[fs:fs + 60])
    if not m:
        return None
    name = m.group(1)
    if len(re.findall(r"function\s+" + re.escape(name) + r"\s*\(", doc)) != 1:
        return None
    if len(re.findall(r"e\.jsx\(" + re.escape(name) + r"\s*,", doc)) != 1:
        return None
    return name


def _strip_dock_callsite(doc: str, comp: str) -> tuple:
    """把 dock 组件唯一的 e.jsx(comp,{...}) 挂载点换成 null，使组件根本不挂载。
    任何一步不成立都原样返回；这一步失败不影响前一步（DOM 仍已真删）。"""
    m = re.search(r"e\.jsx\(" + re.escape(comp) + r"\s*,", doc)
    if not m:
        return doc, 0
    op = doc.find("(", m.start())
    if op < 0:
        return doc, 0
    close = _match_return_paren(doc, op)
    if close < 0:
        return doc, 0
    return doc[:m.start()] + "null" + doc[close + 1:], 1


def strip_duplicate_dock(doc: str) -> tuple:
    """按结构指纹摘除重复的移动端底部目录 dock（构建期真删）。
    返回 (新 doc, 摘除 dock 数, 摘除挂载点数)。不认皮肤 id；
    任何一步不成立就跳过该候选并继续找下一个，绝不产出坏 bundle。"""
    edits = []
    pos = 0
    for _ in range(20):  # 安全阀：防止异常输入下死循环
        m = _DOCK_CLASS_RE.search(doc, pos)
        if not m:
            break
        pos = m.end()
        # 向前找最近的 return e.jsx( / e.jsxs( —— dock 组件的 return 起点
        ret = doc.rfind("return e.jsx", 0, m.start())
        if ret < 0 or m.start() - ret > 200:
            continue  # 不是紧邻 return 的 dock；跳过，继续找下一个候选
        op = doc.find("(", ret)
        if op < 0 or op > m.start():
            continue
        close = _match_return_paren(doc, op)
        if close < 0:
            print("[WARN] strip_duplicate_dock: 括号配平失败，跳过（不破坏 bundle）")
            continue
        expr = doc[ret:close + 1]
        if "data-dock-toggle" not in expr:
            continue  # 是别的底栏而非目录 dock；跳过，继续找下一个候选
        edits.append((ret + len("return "), close + 1, _dock_component_name(doc, ret)))
    if not edits:
        return doc, 0, 0
    # 从后往前替换，前面的偏移不受影响
    for start, end, _ in sorted(edits, key=lambda e: e[0], reverse=True):
        doc = doc[:start] + "null" + doc[end:]
    calls = 0
    for _, _, comp in edits:
        if comp:
            doc, n = _strip_dock_callsite(doc, comp)
            calls += n
    return doc, len(edits), calls


def build_skin_editions() -> int:
    """Take each skins/_source/*.html, inject the launcher, write skins/<id>/<section>.html."""
    # 顶栏沿用源页面自带的沉浸式安全区适配：viewport-fit=cover + env(safe-area-inset-top)
    # 让顶栏背景从 y=0 铺满、内容在状态栏下方；状态栏配色按皮肤明暗注入 black/default，
    # 保证文字可读。不注入任何让位脚本、不加遮挡层、不硬编码高度、不重绘顶栏颜色。
    # 详见 CHANGELOG 2026-11-12 的 pw-v41 条目。
    built = 0
    # 少数皮肤页内嵌「下载原始 Markdown」按钮，源页硬编码 href="./original.md"。
    # 构建时把对应角色的定级档案复制过去，避免中键/右键另存为时 404（左键已被 JS 拦成复制全文）。
    _char_doc_cache: dict | None = None

    def _char_docs() -> dict:
        nonlocal _char_doc_cache
        if _char_doc_cache is None:
            payload = json.loads((DATA_DIR / "characters.json").read_text(encoding="utf-8"))
            chars = payload.get("characters", payload) if isinstance(payload, dict) else payload
            _char_doc_cache = {c.get("slug"): c.get("doc_path") for c in chars if c.get("slug")}
        return _char_doc_cache

    for ed in editions_manifest()["editions"]:
        source = ed.get("source")
        if not source:
            continue
        src_path = ROOT / source
        if not src_path.exists():
            print(f"[WARN] edition source missing: {source}")
            continue
        section = ed.get("section") or "home"
        out_dir = SKINS_OUT_DIR / ed["id"]
        out_dir.mkdir(parents=True, exist_ok=True)
        page_dir = f"skins/{ed['id']}"
        patch = ed.get("patch")
        patch_tag = (
            f'<script src="{_rel_from(page_dir, patch)}" defer></script>\n' if patch else ""
        )
        extra_sheets = list(SKIN_EXTRA_STYLE_SHEETS.get(ed["id"], []))
        if ed["id"] in SKIN_FIX_FONT_IDS:
            extra_sheets.append("static/css/skin-font-fix.css")
        # font_rewrite 皮肤原本就注入三张站内字体表；其余皮肤至少补黑体+宋体两张变量表。
        # 宋体表必须一起给：多套皮肤的字体栈里写着 "Noto Serif SC Variable"，
        # 但过去只注入了黑体表，该族名没有 @font-face，缺字照样回退到系统宋体。
        sheets = SKIN_FONT_SHEETS if ed.get("font_rewrite") else _SITE_FONT_SHEET_PAIR
        font_tags = "".join(
            f'<link rel="stylesheet" href="{_rel_from(page_dir, sheet)}">\n'
            for sheet in sheets + extra_sheets
        )
        thumb_img = ed.get("thumb")
        # 静默离线：皮肤页也是站内页面，manifest / 图标 / 安全区样式一样要带上
        app_tags = (
            f'<link rel="manifest" href="{_rel_from(page_dir, "manifest.webmanifest")}">\n'
            f'<link rel="apple-touch-icon" sizes="180x180" href="{_rel_from(page_dir, "static/img/icons/apple-touch-icon.png")}">\n'
            f'<link rel="icon" type="image/png" sizes="32x32" href="{_rel_from(page_dir, "static/img/icons/favicon-32.png")}">\n'
            f'<meta name="apple-mobile-web-app-capable" content="yes">\n'
            f'<meta name="mobile-web-app-capable" content="yes">\n'
            f'<meta name="apple-mobile-web-app-title" content="衡天 Wiki">\n'
            f'<link rel="stylesheet" href="{_rel_from(page_dir, "static/css/app.css")}">\n'
        )
        doc = src_path.read_text(encoding="utf-8", errors="replace")
        # 重复目录去重：按结构指纹把移动端底部 dock 组件的 return 换成 null
        # （真删，非 CSS 隐藏）。只认结构不认皮肤 id，未来新增皮肤自动生效。
        doc, n_dock, n_calls = strip_duplicate_dock(doc)
        if n_dock:
            print(f"[dock] {ed['id']}: 真删底部目录 {n_dock} 处、挂载点 {n_calls} 处（结构指纹命中）")
        # 源页面 36/36 自带 <style data-pw-safearea> / id="pw-skin-safearea" /
        # data-pw-safe-area / 裸 <style> 四种变体的沉浸式安全区补丁，全部原样保留。
        # pw-v36 曾用一行 re.sub 删掉 data-pw-safearea 块并交由注入脚本接管，
        # 但注入脚本在 pw-v39 已删除，形成「删了补丁又没人补」的空档（26 套产物页
        # 完全没有顶部避让）。此处不再删除任何源页面样式。
        # 36 套源页面全部自带 env(safe-area-inset-top) 沉浸式顶栏避让：
        # height: calc(原高 + env(...)) + padding-top: env(...)。这是上传时的原设计，
        # 必须原样保留 —— 内容延伸到状态栏后时顶栏背景从 y=0 铺满、内容自动下移；
        # 桌面/普通浏览器 env() 为 0，几何零影响。pw-v39 曾把 env() 硬替换成 0px
        # 并删掉 viewport-fit=cover，导致「所有」皮肤顶栏一起失去避让（状态栏压内容、
        # 顶部出现空隙）。此处撤销该改动，源页面不改。
        # 34 套源页面自带 viewport-fit=cover，缺的两套补上，保证真机 env() 有真值。
        def _ensure_cover(m):
            tag = m.group(0)
            if re.search(r'viewport-fit\s*=\s*cover', tag, re.I):
                return tag
            return re.sub(r'(content=["\'][^"\']*)(["\'])',
                          r'\1, viewport-fit=cover\2', tag, count=1)

        doc, n_cover = re.subn(r'<meta[^>]*name=["\']viewport["\'][^>]*>',
                               _ensure_cover, doc, count=1, flags=re.I)
        if n_cover == 0:
            doc = re.sub(r'(<head\b[^>]*>)',
                         lambda m: m.group(1)
                         + '\n  <meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">',
                         doc, count=1, flags=re.I)
        # 状态栏 meta 统一收口到 <head>：源页面 36 套全部不带该 meta，而 32 套
        # minimal 皮肤根本不注入 app_tags，所以必须在 doc 层按皮肤明暗注入一份。
        # 先清掉源页面可能自带的旧值，再插到 <head> 开头，保证每页恰好一份。
        sbs = SKIN_STATUS_BAR_MODE.get(ed["id"], "default")
        doc = re.sub(r'<meta[^>]+name=["\']apple-mobile-web-app-status-bar-style["\'][^>]*>\s*',
                     '', doc, flags=re.I)
        doc = re.sub(r'(<head\b[^>]*>)',
                     lambda m: m.group(1) + '\n  <meta name="apple-mobile-web-app-status-bar-style" content="' + sbs + '">',
                     doc, count=1, flags=re.I)
        # minimal 皮肤大多没自带 icon，浏览器会回退请求站点根 /favicon.ico（线上 404）。
        # 自带 icon 的皮肤（如「绛翼」）保留自己的，不覆盖。
        has_icon = bool(re.search(r'<link[^>]+rel=["\']icon', doc))
        icon_tag = "" if has_icon else (
            f'<link rel="icon" type="image/png" sizes="32x32" href="{_rel_from(page_dir, "static/img/icons/favicon-32.png")}">\n'
        )
        # 字体表去重：源页面已自带同一张表的 <link>（观象台等整页产物会写死），
        # 再注入一份就是重复标签。按 href 精确比对，只跳过真正存在的那些行。
        if font_tags:
            kept = []
            for line in font_tags.splitlines(keepends=True):
                m = re.search(r'href="([^"]+)"', line)
                if m and f'href="{m.group(1)}"' in doc:
                    continue
                kept.append(line)
            font_tags = "".join(kept)
        if ed.get("inject") == "minimal":
            # React / 第三方整页应用皮肤：只注入切换器浮层（editions.css + editions.js + launcher），
            # 不注入主站 app.css / chrome.js / pwa.js / manifest，否则会污染应用自身的内联样式与 DOM。
            # font_rewrite 的皮肤需要站内字体表（@font-face 定义），否则改指后的族名无字体可用；
            # font_tags 仅在 font_rewrite 为真时非空，对其他 minimal 皮肤零影响。
            inject = (
                font_tags
                + f'<link rel="stylesheet" href="{_rel_from(page_dir, "static/css/editions.css")}">\n'
                + f'{edition_launcher_html(page_dir, section, ed["id"])}\n'
                + f'<script src="{_rel_from(page_dir, "static/js/editions.js")}" defer></script>\n'
            )
        else:
            inject = (
                font_tags
                + app_tags
                + f'<link rel="stylesheet" href="{_rel_from(page_dir, "static/css/editions.css")}">\n'
                + f'<link rel="stylesheet" href="{_rel_from(page_dir, "static/css/polish.css")}">\n'
                + f'{edition_launcher_html(page_dir, section, ed["id"])}\n'
                + f'<script src="{_rel_from(page_dir, "static/js/editions.js")}" defer></script>\n'
                + f'<script src="{_rel_from(page_dir, "static/js/chrome.js")}" defer></script>\n'
                + f'<script src="{_rel_from(page_dir, "static/js/pwa.js")}" defer></script>\n'
                + f'{patch_tag}'
            )
        if ed.get("font_rewrite"):
            doc = patch_skin_fonts(doc)
        # 清掉内联字体之后的无效备用 url（51 条，零视觉影响，纯噪音）
        doc = strip_dead_font_urls(doc, page_dir)
        # 标记这是皮肤页面，editions.css 用它做合成层校正（不改外观）
        doc = doc.replace("<html", '<html data-pw-edition="' + esc(ed["id"]) + '"', 1)
        # 顶栏清晰化：关掉皮肤自带的 backdrop-filter 毛玻璃，用皮肤自身色把底色变实。
        # 纯 CSS、按 data-pw-edition 精确作用域、不改几何、不新增元素、无运行时脚本。
        clearbar_tag = (
            f'<link rel="stylesheet" href="{_rel_from(page_dir, "static/css/clearbar.css")}">\n'
        )
        # 打包 JS 里也有 "</head>" 字面量（DOMParser 模板字符串），第一个匹配不是
        # 真实的 head 结束标签；与下方 favicon / </body> 注入保持一致，只认最后一个。
        cb_h, cb_sep, cb_t = doc.rpartition("</head>")
        doc = cb_h + clearbar_tag + cb_sep + cb_t if cb_sep else doc + clearbar_tag
        # 补 favicon 要落在 head 真正的末尾（打包 JS 里也有 "</head>" 字面量）
        if ed.get("inject") == "minimal" and icon_tag:
            h, s, t = doc.rpartition("</head>")
            doc = h + icon_tag + s + t if s else icon_tag + doc
        # 整页应用常把 "</body>" 当字符串写进打包后的 JS（DOMParser 之类），
        # 第一个匹配不是真实的结束标签；只认最后一个，别把注入塞进脚本里。
        head, sep, tail = doc.rpartition("</body>")
        doc = head + inject + sep + tail if sep else doc + inject
        (out_dir / f"{section}.html").write_text(doc, encoding="utf-8")
        # 补上 ./original.md 的下载目标（仅源页确实引用了它、且是角色页时）
        if "./original.md" in doc and section.startswith("character-"):
            doc_rel = _char_docs().get(section[len("character-"):])
            src_doc = ROOT / doc_rel if doc_rel else None
            if src_doc and src_doc.exists():
                (out_dir / "original.md").write_bytes(src_doc.read_bytes())
        built += 1
    return built


# 全站不提供安装入口：不生成任何「装成 App / 下载本地」按钮、气泡或引导面板。

SVGS = {
    "search": '<svg class="svg-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>',
    "menu": '<svg class="svg-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><line x1="4" x2="20" y1="7" y2="7"/><line x1="4" x2="20" y1="12" y2="12"/><line x1="4" x2="20" y1="17" y2="17"/></svg>',
    "close": '<svg class="svg-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M18 6 6 18"/><path d="m6 6 12 12"/></svg>',
    "sun": '<svg class="svg-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/></svg>',
    "moon": '<svg class="svg-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>',
    "arrow_left": '<svg class="svg-icon sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="m15 18-6-6 6-6"/></svg>',
    "back": '<svg class="svg-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M19.5 12h-15"/><path d="m11 18.5-6.5-6.5 6.5-6.5"/></svg>',
    "arrow_up": '<svg class="svg-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="m18 15-6-6-6 6"/></svg>',
    "arrow_up_right": '<svg class="svg-icon sm card-arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M7 17L17 7"/><path d="M7 7h10v10"/></svg>',
    "toc": '<svg class="svg-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><line x1="8" x2="21" y1="6" y2="6"/><line x1="8" x2="21" y1="12" y2="12"/><line x1="8" x2="21" y1="18" y2="18"/><line x1="3" x2="3.01" y1="6" y2="6"/><line x1="3" x2="3.01" y1="12" y2="12"/><line x1="3" x2="3.01" y1="18" y2="18"/></svg>',
    "home": '<svg class="svg-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.55" stroke-linecap="round" stroke-linejoin="round"><path d="m4 11.5 8-7.5 8 7.5"/><path d="M6.5 10v9h11v-9M10 19v-5h4v5"/></svg>',
    "materials": '<svg class="svg-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.55" stroke-linecap="round" stroke-linejoin="round"><path d="m12 3 8 4.5-8 4.5-8-4.5Z"/><path d="m4 12 8 4.5 8-4.5M4 16.5 12 21l8-4.5"/></svg>',
    "atlas": '<svg class="svg-icon portal-svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.45" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3.2"/><ellipse cx="12" cy="12" rx="10" ry="4.5" transform="rotate(-32 12 12)"/><path d="M5 5.8 18.8 18.4"/></svg>',
    "dossier": '<svg class="svg-icon portal-svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.45" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="8" r="3.2"/><path d="M5.5 20c.7-4.1 3-6.2 6.5-6.2s5.8 2.1 6.5 6.2M4 4h3M17 4h3"/></svg>',
    "library": '<svg class="svg-icon portal-svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.45" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 5.5A3.5 3.5 0 0 1 7 2h5v17H7a3.5 3.5 0 0 0-3.5 3.5ZM20.5 5.5A3.5 3.5 0 0 0 17 2h-5v17h5a3.5 3.5 0 0 1 3.5 3.5Z"/></svg>',
}

# 首帧底色必须与页面最终生效的 --bg-canvas 完全一致，否则样式表到达时
# 会整屏换一次颜色（表现为闪屏）。加载顺序：style.css → editorial.css →
# experience.css（角色页在最后覆盖）。改这些 CSS 的 canvas 时同步这里。
BOOT_BG_DEFAULT = ("#f1f2ed", "#101620")
BOOT_BG_CHARACTERS = {
    "character-yutu": ("#edf3f6", "#071320"),
    "character-futan": ("#eceee7", "#05100f"),
    "character-tongguan": ("#edeae1", "#0a100e"),
    "character-yog": ("#edeff4", "#0a1024"),
    "character-divinity": ("#f3f1ea", "#0d0b08"),
    "character-lufasi": ("#f2eef3", "#0c0710"),
    "character-tianren": ("#eaf2f0", "#050e0c"),
    "character-linfei": ("#eef1ec", "#060f0d"),
    "character-xiayouzhe": ("#edf2f8", "#050b14"),
    "character-jiangwuye": ("#f4efec", "#120707"),
    "character-guchensha": ("#f1edf5", "#0c0714"),
    "character-xuezhishaonv": ("#f0f3f9", "#060b1a"),
    "character-zhigaowangzuo": ("#f3efe7", "#0c0a08"),
    "character-wuxianbaoshi": ("#f3eff8", "#0b0713"),
}


def boot_bg_pair(shell_body_class: str) -> tuple[str, str]:
    for marker, pair in BOOT_BG_CHARACTERS.items():
        if marker in shell_body_class:
            return pair
    return BOOT_BG_DEFAULT

DIM_META = [
    ("破", "破坏能量", "单次作用直接瓦解、打爆目标结构的实测或推定能量阈值"),
    ("控", "能量操控", "对物质、能量或时空结构进行整体掌控的尺度与上限"),
    ("御", "防御承受", "正面承受对应量级能量冲击而不丧失核心结构的耐久锚点"),
    ("速", "机动反应", "战斗机动、巡航跨越或无延迟响应的物理/超限速度标定"),
    ("域", "作用范围", "规则干涉、精神场域或概念覆写的空间/层级覆盖边界"),
    ("算", "演算感知", "有限算力至图灵跃迁（0′ / 0⁽ω⁾）级的信息处理与预判能力"),
    ("性", "机制特性", "独立于纯能量数值之外的存续形态、材质构成与特殊机制"),
]


def esc(val: Any) -> str:
    return html.escape(str(val if val is not None else ""), quote=True)


def tier_art_stem(slug: str, group_id: str) -> str:
    """Use a tier-specific image when available, with the group art as a safe fallback."""
    unique_art = ROOT / "static" / "img" / "tiers" / f"{slug}.jpg"
    return slug if unique_art.is_file() else group_id


# Reading controls live in a right-hand rail so they never float over the article text.
READER_RAIL_HTML = """
            <aside class="reader-rail" role="group" aria-label="阅读显示设置">
              <span class="reader-rail-label mono" aria-hidden="true">字号</span>
              <div class="reader-rail-btns">
                <button type="button" class="tool-btn" id="doc-font-dec" aria-label="缩小正文字号" title="缩小正文字号">A−</button>
                <button type="button" class="tool-btn" id="doc-font-inc" aria-label="放大正文字号" title="放大正文字号">A+</button>
                <button type="button" class="tool-btn" id="doc-wide-toggle" aria-label="切换宽屏表格阅读模式" aria-pressed="false" title="切换宽屏表格阅读模式">宽屏</button>
              </div>
              <span class="reader-rail-readout mono" id="doc-font-readout">15.5px</span>
            </aside>"""


TIER_ART_TUNING_PATH = DATA_DIR / "tier-art-tuning.json"


def tier_art_tuning(slug: str) -> str:
    """Per-image crop focus + ink compensation for the 98 tier backgrounds.

    Deep-space renders are nearly black while the street-level renders are pale,
    so a single opacity makes half of them invisible and the other half noisy.
    Missing data degrades silently to the CSS defaults.
    """
    if not TIER_ART_TUNING_PATH.is_file():
        return ""
    cache = getattr(tier_art_tuning, "_cache", None)
    if cache is None:
        try:
            cache = json.loads(TIER_ART_TUNING_PATH.read_text()).get("images", {})
        except (ValueError, OSError):
            cache = {}
        setattr(tier_art_tuning, "_cache", cache)
    cfg = cache.get(slug)
    if not isinstance(cfg, dict):
        return ""
    parts = []
    x, y = cfg.get("x"), cfg.get("y")
    if isinstance(x, (int, float)) and isinstance(y, (int, float)):
        parts.append("--tier-art-position:%d%% %d%%" % (int(x), int(y)))
    for key, name in (("light", "--tier-art-alpha-light"), ("dark", "--tier-art-alpha-dark")):
        val = cfg.get(key)
        if isinstance(val, (int, float)):
            parts.append("%s:%.3f" % (name, float(val)))
    light, dark = cfg.get("light"), cfg.get("dark")
    if isinstance(light, (int, float)):
        parts.append("--tier-art-ink:%.3f" % min(max(float(light) * 2.9, 0.20), 0.42))
    if isinstance(dark, (int, float)):
        parts.append("--tier-art-ink-dark:%.3f" % min(max(float(dark) * 0.9 + 0.05, 0.18), 0.34))
    return ";".join(parts) if parts else ""


def format_evidence_html(val: str) -> str:
    s = esc(val)
    s = s.replace("〔实〕", '<span class="ev-badge ev-confirmed">〔实〕</span>')
    s = s.replace("〔下〕", '<span class="ev-badge ev-lower">〔下〕</span>')
    s = s.replace("〔推〕", '<span class="ev-badge ev-inferred">〔推〕</span>')
    s = s.replace("〔隐〕", '<span class="ev-badge ev-hidden">〔隐〕</span>')
    s = s.replace("〔缺〕", '<span class="ev-badge ev-missing">〔缺〕</span>')
    return s


# ==============================================================================
# Custom Zero-Dependency Verbatim Markdown Parser (Preserves Subscripts & Tables)
# ==============================================================================
def get_image_dimensions(img_path: Path) -> Optional[Tuple[int, int]]:
    if not img_path.is_file():
        return None
    try:
        data = img_path.read_bytes()
    except OSError:
        return None
    # PNG
    if len(data) >= 24 and data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR":
        w, h = struct.unpack(">II", data[16:24])
        return (int(w), int(h)) if w > 0 and h > 0 else None
    # WebP
    if len(data) >= 30 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        chunk = data[12:16]
        if chunk == b"VP8 " and len(data) >= 30:
            w, h = struct.unpack("<HH", data[26:30])
            return (w & 0x3FFF, h & 0x3FFF)
        if chunk == b"VP8L" and len(data) >= 25:
            bits = struct.unpack("<I", data[21:25])[0]
            w = (bits & 0x3FFF) + 1
            h = ((bits >> 14) & 0x3FFF) + 1
            return (int(w), int(h))
        if chunk == b"VP8X" and len(data) >= 30:
            w = int.from_bytes(data[24:27], "little") + 1
            h = int.from_bytes(data[27:30], "little") + 1
            return (int(w), int(h))
    # JPEG
    if len(data) >= 4 and data[:2] == b"\xff\xd8":
        idx = 2
        n = len(data)
        sof_markers = {
            0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
            0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF,
        }
        while idx + 4 < n:
            if data[idx] != 0xFF:
                idx += 1
                continue
            while idx < n and data[idx] == 0xFF:
                idx += 1
            if idx >= n:
                break
            marker = data[idx]
            idx += 1
            if marker in (0xD8, 0xD9) or (0xD0 <= marker <= 0xD7):
                continue
            if idx + 2 > n:
                break
            seg_len = struct.unpack(">H", data[idx : idx + 2])[0]
            if seg_len < 2 or idx + seg_len > n:
                break
            if marker in sof_markers and idx + 7 <= n:
                h, w = struct.unpack(">HH", data[idx + 3 : idx + 7])
                return (int(w), int(h)) if w > 0 and h > 0 else None
            idx += seg_len
    return None


def classify_image_shape(w: int, h: int) -> str:
    if w <= 0 or h <= 0:
        return "portrait"
    ratio = w / float(h)
    if ratio > 1.22:
        return "landscape"
    if ratio < 0.85:
        return "portrait"
    return "square"


def strip_character_doc_front_banner(md_text: str) -> str:
    lines = md_text.splitlines()
    idx = 0
    n = len(lines)
    while idx < n and not lines[idx].strip():
        idx += 1
    if idx < n and re.match(r"^#\s+.+$", lines[idx].strip()):
        idx += 1
        while idx < n and not lines[idx].strip():
            idx += 1
        if idx < n and lines[idx].strip().startswith(">") and "定级" in lines[idx]:
            while idx < n and lines[idx].strip().startswith(">"):
                idx += 1
            while idx < n and not lines[idx].strip():
                idx += 1
        return "\n".join(lines[idx:])
    return md_text


def clean_index_text(text: str) -> str:
    """Turn raw Markdown collected by the renderer into readable search copy."""
    text = re.sub(r"!\[([^\]]*)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"__(.+?)__", r"\1", text)
    text = re.sub(r"(?<!\*)\*([^*\n]+?)\*(?!\*)", r"\1", text)
    text = re.sub(r"\\([\\`*_{}\[\]()#+\-.!|])", r"\1", text)
    text = text.replace("|", " · ")
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"(?:·\s*){2,}", "· ", text)
    return text.strip(" ·\t\n")


class VerbatimMarkdownRenderer:
    def __init__(
        self,
        image_map: Dict[str, str] | None = None,
        base_dir: Path | None = None,
    ) -> None:
        self.toc: List[Dict[str, Any]] = []
        self._slug_counts: Dict[str, int] = {}
        self.sections_for_index: List[Dict[str, str]] = []
        self.image_map: Dict[str, str] = dict(image_map or {})
        self.base_dir: Path = base_dir or ROOT

    def _make_id(self, text: str) -> str:
        clean = re.sub(r"[`*_~]", "", text).strip()
        slug = re.sub(r"[^\w\u4e00-\u9fff\-]+", "-", clean).strip("-").lower()
        if not slug:
            slug = "sec"
        slug = f"sec-{slug}"
        count = self._slug_counts.get(slug, 0)
        self._slug_counts[slug] = count + 1
        return slug if count == 0 else f"{slug}-{count + 1}"

    def render_inline(self, text: str) -> str:
        placeholders: List[str] = []

        def save_span(html_fragment: str) -> str:
            idx = len(placeholders)
            placeholders.append(html_fragment)
            return f"\x00SPAN{idx}\x00"

        def repl_code(m: re.Match[str]) -> str:
            inner = html.escape(m.group(1), quote=False)
            return save_span(f"<code>{inner}</code>")

        text = re.sub(r"`([^`]+)`", repl_code, text)

        def repl_escape(m: re.Match[str]) -> str:
            ch = html.escape(m.group(1), quote=False)
            return save_span(ch)

        text = re.sub(r"\\([\\`*_{}\[\]()#+\-.!|])", repl_escape, text)

        def repl_img(m: re.Match[str]) -> str:
            alt_txt = html.escape(m.group(1), quote=True)
            raw_url = m.group(2).strip()
            resolved_url = html.escape(self.image_map.get(raw_url, raw_url), quote=True)
            return save_span(f'<img class="md-inline-img" src="{resolved_url}" alt="{alt_txt}" loading="lazy">')

        text = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", repl_img, text)

        def repl_link(m: re.Match[str]) -> str:
            label = html.escape(m.group(1), quote=False)
            url = html.escape(m.group(2), quote=True)
            return save_span(f'<a href="{url}" target="_blank" rel="noopener">{label}</a>')

        text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", repl_link, text)

        escaped = html.escape(text, quote=False)
        escaped = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)
        escaped = re.sub(r"(?<!\*)\*([^*\n]+?)\*(?!\*)", r"<em>\1</em>", escaped)

        for badge, cls in [
            ("〔实〕", "ev-confirmed"),
            ("〔下〕", "ev-lower"),
            ("〔推〕", "ev-inferred"),
            ("〔隐〕", "ev-hidden"),
            ("〔缺〕", "ev-missing"),
        ]:
            escaped = escaped.replace(badge, f'<span class="ev-badge {cls}">{badge}</span>')

        for idx, frag in enumerate(placeholders):
            escaped = escaped.replace(f"\x00SPAN{idx}\x00", frag)

        return escaped

    @staticmethod
    def _split_table_row(line: str) -> List[str]:
        s = line.strip()
        if s.startswith("|"):
            s = s[1:]
        if s.endswith("|") and not s.endswith(r"\|"):
            s = s[:-1]
        cells = re.split(r"(?<!\\)\|", s)
        return [c.strip().replace(r"\|", "|") for c in cells]

    @staticmethod
    def _is_table_sep(line: str) -> bool:
        s = line.strip()
        if "|" not in s:
            return False
        cells = VerbatimMarkdownRenderer._split_table_row(s)
        if not cells:
            return False
        return all(bool(re.match(r"^:?-{2,}:?$", c.strip())) for c in cells if c.strip() != "")

    def _render_blocks(self, lines: List[str], record_toc: bool) -> str:
        n = len(lines)
        i = 0
        out: List[str] = []

        cur_sec_id = "sec-top"
        cur_sec_title = "正文导言"
        cur_sec_buf: List[str] = []

        def flush_section_index() -> None:
            nonlocal cur_sec_buf
            if not record_toc:
                return
            joined = clean_index_text(" ".join(cur_sec_buf))
            if joined:
                self.sections_for_index.append(
                    {"id": cur_sec_id, "title": cur_sec_title, "text": joined}
                )
            cur_sec_buf = []

        while i < n:
            line = lines[i]
            stripped = line.strip()

            if not stripped:
                i += 1
                continue

            if stripped.startswith("```"):
                lang = stripped[3:].strip()
                i += 1
                code_lines: List[str] = []
                while i < n and not lines[i].strip().startswith("```"):
                    code_lines.append(lines[i])
                    if record_toc:
                        cur_sec_buf.append(lines[i])
                    i += 1
                if i < n:
                    i += 1
                code_html = html.escape("\n".join(code_lines), quote=False)
                lang_attr = f' data-lang="{esc(lang)}"' if lang else ""
                out.append(f"<pre{lang_attr}><code>{code_html}</code></pre>")
                continue

            m_head = re.match(r"^(#{1,4})\s+(.+?)\s*$", stripped)
            if m_head:
                level = len(m_head.group(1))
                raw_title = m_head.group(2)
                plain_title = re.sub(r"[`*_]", "", raw_title).replace(r"\*", "*").strip()
                if record_toc:
                    flush_section_index()
                    hid = self._make_id(plain_title)
                    cur_sec_id = hid
                    cur_sec_title = plain_title
                    cur_sec_buf.append(plain_title)
                    if level in (1, 2, 3):
                        self.toc.append({"level": level, "id": hid, "title": plain_title})
                    inline_html = self.render_inline(raw_title)
                    out.append(
                        f'<h{level} id="{hid}">{inline_html}'
                        f'<a class="heading-anchor" href="#{hid}" data-target-id="{hid}" title="复制本节锚点链接">#</a>'
                        f"</h{level}>"
                    )
                else:
                    out.append(f"<h{level}>{self.render_inline(raw_title)}</h{level}>")
                i += 1
                continue

            if re.match(r"^-{3,}\s*$", stripped) or re.match(r"^\*{3,}\s*$", stripped):
                out.append("<hr>")
                i += 1
                continue

            m_img = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)\s*$", stripped)
            if m_img:
                alt_raw = m_img.group(1).strip()
                src_raw = m_img.group(2).strip()
                resolved_src = self.image_map.get(src_raw, src_raw)
                if record_toc and alt_raw:
                    cur_sec_buf.append(alt_raw)
                dim_attr = ""
                if not re.match(r"^(https?:)?//", resolved_src):
                    local_img = (self.base_dir / resolved_src).resolve()
                    dims = get_image_dimensions(local_img)
                    if dims:
                        dim_attr = f' width="{dims[0]}" height="{dims[1]}"'
                cap_html = (
                    f'<figcaption class="md-figcaption">{self.render_inline(alt_raw)}</figcaption>'
                    if alt_raw
                    else ""
                )
                out.append(
                    f'<figure class="md-figure">'
                    f'<div class="md-figure-frame">'
                    f'<a class="md-figure-link" href="{esc(resolved_src)}" target="_blank" rel="noopener" title="点击查看原尺寸图片">'
                    f'<img class="md-img" src="{esc(resolved_src)}" alt="{esc(alt_raw)}"{dim_attr} loading="lazy">'
                    f"</a>"
                    f"</div>"
                    f"{cap_html}"
                    f"</figure>"
                )
                i += 1
                continue

            if "|" in stripped and (i + 1 < n) and self._is_table_sep(lines[i + 1]):
                headers = self._split_table_row(lines[i])
                align_raw = self._split_table_row(lines[i + 1])
                aligns: List[str] = []
                for a in align_raw:
                    a = a.strip()
                    if a.startswith(":") and a.endswith(":"):
                        aligns.append("center")
                    elif a.endswith(":"):
                        aligns.append("right")
                    else:
                        aligns.append("left")
                i += 2
                rows: List[List[str]] = []
                while i < n and lines[i].strip() and "|" in lines[i]:
                    if re.match(r"^(#{1,4})\s+", lines[i].strip()):
                        break
                    rows.append(self._split_table_row(lines[i]))
                    if record_toc:
                        cur_sec_buf.append(lines[i])
                    i += 1

                th_html = "".join(
                    f'<th style="text-align:{aligns[idx] if idx < len(aligns) else "left"}">{self.render_inline(h)}</th>'
                    for idx, h in enumerate(headers)
                )
                tr_list: List[str] = []
                for r in rows:
                    if len(r) < len(headers):
                        r = r + [""] * (len(headers) - len(r))
                    elif len(r) > len(headers):
                        r = r[: len(headers) - 1] + [" | ".join(r[len(headers) - 1 :])]
                    tds = "".join(
                        f'<td style="text-align:{aligns[idx] if idx < len(aligns) else "left"}">{self.render_inline(cell)}</td>'
                        for idx, cell in enumerate(r)
                    )
                    tr_list.append(f"<tr>{tds}</tr>")
                out.append(
                    f'<div class="md-table-wrap"><table><thead><tr>{th_html}</tr></thead>'
                    f"<tbody>{''.join(tr_list)}</tbody></table></div>"
                )
                continue

            if stripped.startswith(">"):
                bq_inner_lines: List[str] = []
                while i < n and lines[i].strip().startswith(">"):
                    raw_bq = re.sub(r"^\s*>\s?", "", lines[i])
                    bq_inner_lines.append(raw_bq)
                    if record_toc:
                        cur_sec_buf.append(raw_bq)
                    i += 1
                inner_html = self._render_blocks(bq_inner_lines, record_toc=False)
                out.append(f"<blockquote>{inner_html}</blockquote>")
                continue

            m_ul = re.match(r"^(\s*)[-*+]\s+(.+)$", line)
            m_ol = re.match(r"^(\s*)(\d+)\.\s+(.+)$", line)
            if m_ul or m_ol:
                is_ordered = bool(m_ol)
                tag = "ol" if is_ordered else "ul"
                items_html: List[str] = []
                while i < n:
                    l_cur = lines[i]
                    if not l_cur.strip():
                        break
                    mu = re.match(r"^(\s*)[-*+]\s+(.+)$", l_cur)
                    mo = re.match(r"^(\s*)(\d+)\.\s+(.+)$", l_cur)
                    if is_ordered and mo and len(mo.group(1)) == 0:
                        item_chunks = [self.render_inline(mo.group(3))]
                        if record_toc:
                            cur_sec_buf.append(mo.group(3))
                        i += 1
                    elif (not is_ordered) and mu and len(mu.group(1)) == 0:
                        item_chunks = [self.render_inline(mu.group(2))]
                        if record_toc:
                            cur_sec_buf.append(mu.group(2))
                        i += 1
                    else:
                        break

                    sub_items: List[str] = []
                    while i < n and lines[i].strip():
                        l_sub = lines[i]
                        msu = re.match(r"^(\s{2,})[-*+]\s+(.+)$", l_sub)
                        mso = re.match(r"^(\s{2,})(\d+)\.\s+(.+)$", l_sub)
                        if msu:
                            sub_items.append(f"<li>{self.render_inline(msu.group(2))}</li>")
                            if record_toc:
                                cur_sec_buf.append(msu.group(2))
                            i += 1
                        elif mso:
                            sub_items.append(f"<li>{self.render_inline(mso.group(3))}</li>")
                            if record_toc:
                                cur_sec_buf.append(mso.group(3))
                            i += 1
                        elif l_sub.startswith("  ") and not re.match(r"^\s*[-*+\d]", l_sub):
                            item_chunks.append("<br>" + self.render_inline(l_sub.strip()))
                            if record_toc:
                                cur_sec_buf.append(l_sub.strip())
                            i += 1
                        else:
                            break
                    if sub_items:
                        item_chunks.append(f"<ul>{''.join(sub_items)}</ul>")
                    items_html.append(f"<li>{''.join(item_chunks)}</li>")

                out.append(f"<{tag}>{''.join(items_html)}</{tag}>")
                continue

            para_lines: List[str] = []
            while i < n:
                l_p = lines[i]
                s_p = l_p.strip()
                if not s_p:
                    break
                if (
                    s_p.startswith("```")
                    or s_p.startswith(">")
                    or re.match(r"^(#{1,4})\s+", s_p)
                    or re.match(r"^-{3,}\s*$", s_p)
                    or re.match(r"^!\[([^\]]*)\]\(([^)]+)\)\s*$", s_p)
                    or re.match(r"^(\s*)[-*+]\s+", l_p)
                    or re.match(r"^(\s*)(\d+)\.\s+", l_p)
                    or ("|" in s_p and (i + 1 < n) and self._is_table_sep(lines[i + 1]))
                ):
                    break
                para_lines.append(self.render_inline(s_p))
                if record_toc:
                    cur_sec_buf.append(s_p)
                i += 1
            if para_lines:
                out.append(f"<p>{'<br>'.join(para_lines)}</p>")

        if record_toc:
            flush_section_index()
        return "\n".join(out)

    def render(self, md_text: str) -> str:
        return self._render_blocks(md_text.splitlines(), record_toc=True)


# ==============================================================================
# Shared Layout Shell
# ==============================================================================
def render_shell(
    *,
    title: str,
    page_id: str,
    active_nav: str,
    body_html: str,
    root_prefix: str = "./",
    has_toc_button: bool = False,
    body_class: str = "",
    skin_section: Optional[str] = None,
    extra_head_links: str = "",
) -> str:
    r = root_prefix

    def nav_link(key: str, href: str, label: str, extra_cls: str = "", icon: str = "") -> str:
        base = f"nav-link {extra_cls}".strip()
        cls = f"{base} active" if active_nav == key else base
        icon_html = f'<span class="nav-icon">{SVGS[icon]}</span>' if icon else ""
        return f'<a class="{cls}" href="{r}{href}">{icon_html}<span>{label}</span></a>'

    def drawer_card(key: str, href: str, label: str, sub: str) -> str:
        cls = "drawer-card-link active" if active_nav == key else "drawer-card-link"
        return (
            f'<a class="{cls}" href="{r}{href}">'
            f'<span class="drawer-card-title"><span>{label}</span>{SVGS["arrow_up_right"]}</span>'
            f'<span class="drawer-card-sub">{sub}</span>'
            f"</a>"
        )

    def drawer_doc(key: str, href: str, label: str) -> str:
        cls = "drawer-doc-link active" if active_nav == key else "drawer-doc-link"
        return f'<a class="{cls}" href="{r}{href}"><span>{label}</span><span>→</span></a>'

    toc_dock_html = (
        f'<button type="button" class="dock-btn dock-toc-trigger" id="dock-toc-btn" title="展开章节目录" aria-label="展开章节目录">'
        f'{SVGS["toc"]}</button>'
        if has_toc_button
        else ""
    )

    shell_body_class = f"site-{active_nav} {body_class}".strip()
    boot_light, boot_dark = boot_bg_pair(shell_body_class)
    reading_progress_html = (
        '\n  <div class="reading-progress" aria-hidden="true"><span id="reading-progress-bar"></span></div>'
        if has_toc_button
        else ""
    )

    # r 只表达"回根目录要走几层"，用等深的占位目录即可算出正确的相对链接
    _page_dir = "/".join(["x"] * r.count("../"))
    # 皮肤可以登记到某个具体页面上（例如某个角色的整页皮肤），
    # 这时用 skin_section 覆盖栏目名，栏目本身仍旧只有 active_nav。
    edition_launcher = edition_launcher_html(_page_dir, skin_section or active_nav)
    # 404 KB 的索引包只有量级探索器、角色探索器、检索页首屏真的需要；
    # 其余页面改为第一次打开检索时才加载（app.js 的 ensureSearchData）。
    if page_id in ("tiers", "characters", "search"):
        search_index_tag = f'<script src="{r}static/js/search-index.js"></script>'
    else:
        search_index_tag = f'<script>window.__PW_INDEX_SRC__ = "{r}static/js/search-index.js";</script>'

    page = f"""<!DOCTYPE html>
<html lang="zh-CN" data-theme="light" data-root="{r}" data-page-id="{esc(page_id)}" data-boot-bg-light="{boot_light}" data-boot-bg-dark="{boot_dark}">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
  <meta name="theme-color" id="theme-color-meta" content="{boot_light}">
  <meta name="color-scheme" content="light dark">
  <link rel="manifest" href="{r}manifest.webmanifest">
  <link rel="apple-touch-icon" sizes="180x180" href="{r}static/img/icons/apple-touch-icon.png">
  <link rel="icon" type="image/png" sizes="32x32" href="{r}static/img/icons/favicon-32.png">
  <link rel="icon" type="image/png" sizes="192x192" href="{r}static/img/icons/icon-192.png">
  <meta name="apple-mobile-web-app-capable" content="yes">
  <meta name="mobile-web-app-capable" content="yes">
  <meta name="apple-mobile-web-app-status-bar-style" content="default">
  <meta name="apple-mobile-web-app-title" content="衡天 Wiki">
  <meta name="application-name" content="衡天 Wiki">
  <title>{esc(title)} · 衡天⊙ PowerWiki</title>
  <meta name="description" content="衡天⊙ PowerWiki — 基于《衡天⊙ 多维战力量级体系（第六版）》与《材质与破坏能量数据库（第二版）》构建的多维战力与量级百科。">
  <!-- 首帧底色：这段内联 CSS 在 <head> 里、所有外链样式表之前生效，浏览器在字体与
       样式表全部到达前就用它画整个画布，杜绝冷启动白屏。颜色由生成器按页面写入，
       必须等于该页 CSS 最终生效的 --bg-canvas；用 :where() 让优先级为 0，
       外部 CSS 到达后即可无缝接管，不会干扰任何最终样式。切主题只改 data-theme，
       属性选择器自动换色，JS 不再写 inline 底色。 -->
  <style>
    :where(html), :where(html) > :where(body) {{ background-color: {boot_light}; }}
    :where(html[data-theme="dark"]), :where(html[data-theme="dark"]) > :where(body) {{ background-color: {boot_dark}; }}
  </style>
  <script>
    (function() {{
      var root = document.documentElement;
      var t = null;
      try {{ t = localStorage.getItem('pw_theme_v2'); }} catch (e) {{}}
      if (t !== 'light' && t !== 'dark') {{
        try {{
          var dark = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
          t = dark ? 'dark' : 'light';
          localStorage.setItem('pw_theme_v2', t);
        }} catch (e) {{ t = 'light'; }}
      }}
      root.setAttribute('data-theme', t);
      root.classList.add('js');
      /* 首帧底色已由 <head> 内联 <style> 按 data-theme 画好，这里只同步状态栏颜色。
         不再写 root.style.backgroundColor —— 底色统一由 CSS 属性选择器随
         data-theme 变化，避免 JS 与 CSS 两处颜色不同步造成的整屏换色。 */
      var canvas = root.getAttribute(t === 'dark' ? 'data-boot-bg-dark' : 'data-boot-bg-light')
        || (t === 'dark' ? '#101620' : '#f1f2ed');
      var mc = document.getElementById('theme-color-meta');
      if (mc) mc.setAttribute('content', canvas);
    }})();
  </script>
  <link rel="preload" href="{r}static/fonts/space-grotesk/files/space-grotesk-latin-wght-normal.woff2" as="font" type="font/woff2" crossorigin>
  {extra_head_links}  <!-- 字体 CSS 只含 @font-face、不含任何布局规则，改成非阻塞加载：两个中文
       子集各约 99 KB，原本与站点 CSS 一起阻塞首次绘制，是冷启动白屏主因。
       font-display:swap 已保证文字始终先用系统字体可见、字体到位后平滑替换，
       不会出现无样式内容闪现；noscript 环境仍按普通样式表加载。 -->
  <link rel="stylesheet" href="{r}static/fonts/noto-sans-sc/index.css" media="print" onload="this.media='all'">
  <link rel="stylesheet" href="{r}static/fonts/space-grotesk/index.css">
  <link rel="stylesheet" href="{r}static/fonts/noto-serif-sc/index.css" media="print" onload="this.media='all'">
  <noscript>
    <link rel="stylesheet" href="{r}static/fonts/noto-sans-sc/index.css">
    <link rel="stylesheet" href="{r}static/fonts/noto-serif-sc/index.css">
  </noscript>
  <link rel="stylesheet" href="{r}static/css/style.css">
  <link rel="stylesheet" href="{r}static/css/editorial.css">
  <link rel="stylesheet" href="{r}static/css/experience.css">
  <link rel="stylesheet" href="{r}static/css/editions.css">
  <link rel="stylesheet" href="{r}static/css/polish.css">
  <link rel="stylesheet" href="{r}static/css/app.css">
</head>
<body class="{esc(shell_body_class)}">
  <header class="site-header">
    <div class="container header-inner">
      <div class="header-left">
        <button type="button" class="icon-btn mobile-menu-btn" id="mobile-menu-btn" aria-label="打开导航菜单" aria-expanded="false" aria-controls="site-drawer">
          {SVGS["menu"]}
        </button>
        <a class="brand-link" href="{r}index.html">
          <span class="brand-mark">⊙</span>
          <span class="brand-copy"><span class="brand-name">衡天 PowerWiki</span><span class="brand-subtitle">MULTIDIMENSIONAL ARCHIVE</span></span>
        </a>
      </div>

      <nav class="main-nav" id="main-nav" aria-label="主导航">
        {nav_link("home", "index.html", "首页", icon="home")}
        {nav_link("tiers", "tiers.html", "量级", "nav-cat", "atlas")}
        {nav_link("characters", "characters.html", "角色", "nav-cat", "dossier")}
        {nav_link("rules", "rules.html", "规则", "nav-doc", "library")}
        {nav_link("materials", "materials.html", "材质", "nav-doc", "materials")}
      </nav>

      <div class="header-right">
        <button type="button" class="search-btn" id="global-search-trigger" title="全站即时检索 (Ctrl+K 或 /)">
          {SVGS["search"]}
          <span class="search-btn-label">检索…</span>
          <kbd class="kbd-hint">Ctrl K</kbd>
        </button>
        <button type="button" class="icon-btn" id="theme-toggle-btn" aria-label="切换明暗主题" aria-pressed="false">
          <span class="pw-theme-icon pw-icon-sun">{SVGS["sun"]}</span>
          <span class="pw-theme-icon pw-icon-moon">{SVGS["moon"]}</span>
        </button>
      </div>
    </div>
  </header>{reading_progress_html}

  <div class="drawer-backdrop" id="drawer-backdrop"></div>
  <aside class="site-drawer" id="site-drawer" role="dialog" aria-modal="true" aria-label="全站导航抽屉" aria-hidden="true">
    <div class="site-drawer-head">
      <a class="brand-link" href="{r}index.html">
        <span class="brand-mark">⊙</span>
        <span class="brand-copy"><span class="brand-name">衡天 PowerWiki</span><span class="brand-subtitle">MULTIDIMENSIONAL ARCHIVE</span></span>
      </a>
      <button type="button" class="icon-btn" id="site-drawer-close" aria-label="关闭导航菜单">
        {SVGS["close"]}
      </button>
    </div>
    <div class="site-drawer-body">
      <div class="drawer-group">
        <div class="drawer-group-label">查阅</div>
        {drawer_card("tiers", "tiers.html", "量级天梯", "98 档 · 从昆虫到论天")}
        {drawer_card("characters", "characters.html", "角色档案", "定级结论与完整证据原文")}
      </div>
      <div class="drawer-group">
        <div class="drawer-group-label">规则与资料</div>
        {drawer_doc("rules", "rules.html", "衡天体系 · 第六版")}
        {drawer_doc("materials", "materials.html", "材质与能量 · 第二版")}
      </div>
      <div class="drawer-group">
        <div class="drawer-group-label">快捷导航</div>
        {drawer_doc("home", "index.html", "返回首页总览") if active_nav != "home" else ""}
        {drawer_doc("search", "search.html", "全站即时检索")}
      </div>
    </div>
  </aside>
  <script>
    (function() {{
      var btn = document.getElementById('mobile-menu-btn');
      var drawer = document.getElementById('site-drawer');
      var closeBtn = document.getElementById('site-drawer-close');
      var backdrop = document.getElementById('drawer-backdrop');
      if (!btn || !drawer) return;
      function sync() {{
        if (window.__PW_SYNC_LOCK__) {{ window.__PW_SYNC_LOCK__(); return; }}
        var open = drawer.classList.contains('open');
        drawer.setAttribute('aria-hidden', open ? 'false' : 'true');
        btn.setAttribute('aria-expanded', open ? 'true' : 'false');
        if (backdrop) backdrop.classList.toggle('open', open);
        document.body.classList.toggle('is-scroll-locked', open);
      }}
      function closeAll() {{
        if (window.__PW_CLOSE_ALL__) {{ window.__PW_CLOSE_ALL__(); return; }}
        drawer.classList.remove('open');
        sync();
      }}
      btn.dataset.navBound = '1';
      btn.addEventListener('click', function(e) {{
        e.preventDefault();
        var modals = document.querySelectorAll('.modal-backdrop.open');
        for (var i = 0; i < modals.length; i++) modals[i].classList.remove('open');
        var sb = document.getElementById('doc-sidebar');
        if (sb) sb.classList.remove('drawer-open');
        drawer.classList.toggle('open');
        sync();
        if (drawer.classList.contains('open')) {{
          var first = drawer.querySelector('a, button');
          if (first) setTimeout(function() {{ if (drawer.classList.contains('open')) first.focus(); }}, 60);
        }}
      }});
      if (closeBtn) {{ closeBtn.dataset.bound = '1'; closeBtn.addEventListener('click', closeAll); }}
      if (backdrop) {{ backdrop.dataset.bound = '1'; backdrop.addEventListener('click', closeAll); }}
      drawer.dataset.linksBound = '1';
      var links = drawer.querySelectorAll('a');
      for (var j = 0; j < links.length; j++) {{
        links[j].addEventListener('click', function() {{ drawer.classList.remove('open'); sync(); }});
      }}
      window.addEventListener('pageshow', function() {{ drawer.classList.remove('open'); sync(); }});
    }})();
  </script>

  <main>
    {body_html}
  </main>

  <div class="floating-dock" aria-label="快捷工具">
    {toc_dock_html}
    <button type="button" class="dock-btn is-hidden" id="dock-top-btn" title="回到页面顶部" aria-label="回到页面顶部">
      {SVGS["arrow_up"]}
    </button>
  </div>

  <div class="modal-backdrop" id="search-modal" role="dialog" aria-modal="true" aria-label="全站搜索">
    <div class="modal-panel">
      <div class="search-modal-head">
        <span class="search-modal-icon">{SVGS["search"]}</span>
        <input type="search" class="search-modal-input" id="search-modal-input" placeholder="输入量级代字（如 宇◆、恒○）、标注图、材质或规则关键词…" autocomplete="off">
        <button type="button" class="btn btn-ghost btn-sm" id="search-modal-close">ESC</button>
      </div>
      <div class="search-modal-tabs">
        <button type="button" class="chip-btn active" data-search-tab="all">全部结果</button>
        <button type="button" class="chip-btn" data-search-tab="tier">量级天梯 (98)</button>
        <button type="button" class="chip-btn" data-search-tab="char">角色档案</button>
        <button type="button" class="chip-btn" data-search-tab="rules">衡天第六版全文</button>
        <button type="button" class="chip-btn" data-search-tab="materials">材质能量库全文</button>
      </div>
      <div class="search-modal-body" id="search-modal-results"></div>
      <div class="search-modal-foot">
        <span><kbd class="kbd-hint">↑</kbd> <kbd class="kbd-hint">↓</kbd> 选择 · <kbd class="kbd-hint">Enter</kbd> 打开</span>
        <a href="{r}search.html">进入独立搜索页 →</a>
      </div>
    </div>
  </div>

  <footer class="site-footer">
    <div class="container footer-inner">
      <div class="footer-brand">
        <span class="brand-mark">⊙</span>
        <span>衡天 PowerWiki · 第六版基准</span>
      </div>
      <div class="footer-links">
        <a href="{r}tiers.html">量级天梯</a>
        <a href="{r}characters.html">角色档案</a>
        <a href="{r}rules.html">衡天体系全文</a>
        <a href="{r}materials.html">材质能量库</a>
      </div>
    </div>
  </footer>

  {search_index_tag}
  <script src="{r}static/js/theme.js"></script>
  <script src="{r}static/js/app.js"></script>
  <script src="{r}static/js/pwa.js"></script>
  {edition_launcher}
  <script src="{r}static/js/chrome.js"></script>
  <script src="{r}static/js/editions.js"></script>
</body>
</html>
"""
    return "\n".join(line.rstrip() for line in page.splitlines()) + "\n"


def resolve_rel_asset(rel_path: str, prefix: str) -> str:
    if not rel_path:
        return ""
    if re.match(r"^(https?:)?//", rel_path) or rel_path.startswith("/"):
        return rel_path
    return f"{prefix}{rel_path.lstrip('./')}"


def render_char_card_html(c: Dict[str, Any], tier_by_slug: Dict[str, Dict[str, Any]], href_prefix: str) -> str:
    t = tier_by_slug.get(c.get("tier_slug", ""))
    t_code = t["code"] if t else "待定"
    t_name = t["name"] if t else "待定"
    t_order = f"#{t['order']:02d}" if t and not t.get("unranked") else "待定"
    card_src = c.get("image_url", "")
    if card_src:
        # 角色卡用 800px 宽的小图，详情页页头仍用原图
        card_src = re.sub(r"[^/]+$", "card-800.webp", card_src)
    img_src = resolve_rel_asset(card_src, href_prefix)
    origin_text = esc(c.get("series") or "未知出处")
    updated = esc(c.get("doc_date") or "已归档")
    tier_line = f'<div class="char-tier-line"><span>{esc(t_name)}</span><span class="mono">{t_order}</span></div>'
    summary = f'<p class="char-summary">{esc(c.get("card_summary") or c.get("summary") or "")}</p>'
    foot = f'<div class="char-foot"><span>{updated} 更新</span><span class="card-link-hint">阅读档案 {SVGS["arrow_up_right"]}</span></div>'

    if img_src:
        shape = c.get("image_shape") or "portrait"
        if shape not in {"landscape", "square", "portrait"}:
            shape = "portrait"
        size_attrs = ' width="800" height="450"'
        return f"""
    <a class="char-card has-media media-top char-card-{esc(c['slug'])}" data-character="{esc(c['slug'])}" href="{href_prefix}character/{esc(c['slug'])}.html">
      <div class="char-card-media is-{shape}" data-art-label="{esc(c.get('pinyin') or c['slug']).upper()}">
        <span class="char-card-ambience" aria-hidden="true" style="background-image:url('{esc(img_src)}')"></span>
        <img class="char-card-img" src="{esc(img_src)}" alt="{esc(c['name'])}"{size_attrs} loading="lazy">
      </div>
      <div class="char-card-body">
        <div class="char-head">
          <div class="char-meta"><h3 class="char-name">{esc(c['name'])}</h3><div class="char-origin">{origin_text}</div></div>
          <span class="tier-badge gold mono">⊙ {esc(t_code)}</span>
        </div>
        {tier_line}{summary}{foot}
      </div>
    </a>"""

    return f"""
    <a class="char-card char-card-{esc(c['slug'])}" data-character="{esc(c['slug'])}" href="{href_prefix}character/{esc(c['slug'])}.html">
      <div class="char-head">
        <div class="char-identity"><div class="char-monogram">{esc(c["name"][:1])}</div><div class="char-meta"><h3 class="char-name">{esc(c['name'])}</h3><div class="char-origin">{origin_text}</div></div></div>
        <span class="tier-badge gold mono">⊙ {esc(t_code)}</span>
      </div>
      {tier_line}{summary}{foot}
    </a>"""

def build_home_page(
    tiers: List[Dict[str, Any]],
    all_chars: List[Dict[str, Any]],
    rules_lines: int,
    materials_lines: int,
    rules_toc_count: int,
) -> str:
    tier_by_slug = {t["slug"]: t for t in tiers}
    featured_section = ""
    if all_chars:
        # 首页精选按主档量级从小到大排列后均匀抽 8 位（第 0/4/8/12/16/20/24/28 位），
        # 覆盖从低量级到论天的整个跨度，而不是总取量级最低的 8 位（方案 A）。
        # 先排除量级待定（unranked）角色，否则它会因 order=999 排到末尾、
        # 挤掉本应是量级最高的那一位，导致最后一位不是最高量级。
        featured_candidates = [
            c for c in all_chars
            if not tier_by_slug.get(c.get("tier_slug", ""), {}).get("unranked", False)
        ]
        featured_pool = sorted(
            featured_candidates,
            key=lambda c: (
                tier_by_slug.get(c.get("tier_slug", ""), {}).get("order", 999),
                c.get("pinyin") or c.get("name") or "",
            ),
        )
        n = len(featured_pool)
        pick_at = [round(i * (n - 1) / 7) for i in range(8)]
        featured_ordered = [featured_pool[i] for i in sorted(set(pick_at))]
        if len(featured_ordered) < 8:  # 数量不足 29 时兜底取前 8
            featured_ordered = featured_pool[:8]
        featured_cards = [render_char_card_html(c, tier_by_slug, "") for c in featured_ordered]
        featured_section = f"""
      <section class="section-block home-dossiers">
        <div class="section-header">
          <div>
            <span class="section-kicker">Character dossiers</span>
            <h2 class="section-title">角色档案</h2>
          </div>
          <a class="text-link" href="characters.html">查看全部 {len(all_chars)} 位 →</a>
        </div>
        <div class="char-grid">{"".join(featured_cards)}</div>
        <a class="home-dossiers-more" href="characters.html">查看全部 {len(all_chars)} 位角色 →</a>
      </section>"""

    # 首页量级带：7 段，宽度按各区间档数比例，点段跳到量级天梯对应区间。
    # 段名与颜色用意象短名，seg 值与 app.js 的 validSegs 对齐。
    scale_defs = [
        ("terrestrial", "个体—地表", "micro"),
        ("stellar", "行星—恒星", "stellar"),
        ("transition", "过渡", "transition"),
        ("cosmic", "恒星系—宇宙", "cosmic"),
        ("fgh", "广义无限", "fgh"),
        ("beyond", "论外—论天", "beyond"),
        ("unranked", "待定", "unranked"),
    ]
    seg_count = {}
    for t in tiers:
        d = t.get("domain", "unranked")
        seg_count[d] = seg_count.get(d, 0) + 1
    home_scale_segments = "".join(
        f'<a class="home-scale-seg scale-{color}" href="tiers.html?seg={seg}" '
        f'style="flex-grow:{seg_count.get(seg, 1)}" '
        f'title="{label} · {seg_count.get(seg, 0)} 档，点击进入">'
        f'<span class="home-scale-label">{label}</span>'
        f'<span class="home-scale-count mono">{seg_count.get(seg, 0)}</span></a>'
        for seg, label, color in scale_defs
    )

    body = f"""
    <div class="container home-stack">
      <section class="hero-banner" aria-labelledby="home-title">
        <div class="hero-backdrop" aria-hidden="true">
          <img class="hero-backdrop-img hero-art-dark" src="static/img/cosmic-atlas-hero.jpg" width="1584" height="672" alt="">
          <img class="hero-backdrop-img hero-art-light" src="static/img/cosmic-atlas-hero-light.jpg" width="1584" height="672" alt="">
        </div>
        <div class="hero-body">
          <h1 class="hero-heading" id="home-title">从昆虫到无限，<br><span>查清每一个量级。</span></h1>
          <p class="hero-desc">从物理能量到无限基数，用同一套标尺查阅量级、角色证据与规则原文。</p>
          <div class="hero-cta-row">
            <a class="btn btn-primary" href="tiers.html">浏览量级天梯 {SVGS["arrow_up_right"]}</a>
            <a class="btn btn-secondary" href="rules.html">阅读第六版规则</a>
          </div>
        </div>
      </section>

      <div class="home-stats" aria-label="站点概览">
        <a class="home-stat" href="tiers.html"><strong class="mono">{len(tiers)}</strong><span>量级档位</span></a>
        <a class="home-stat" href="characters.html"><strong class="mono">{len(all_chars)}</strong><span>角色档案</span></a>
        <a class="home-stat" href="rules.html"><strong class="mono">V6</strong><span>当前规则版本</span></a>
      </div>

      <nav class="home-scale-band" aria-label="全链量级区间，点击进入量级天梯对应区间">
        <span class="home-scale-caption">从昆虫到无限 · 全链量级尺</span>
        <div class="home-scale-track">
          {home_scale_segments}
        </div>
      </nav>

      <section class="section-block" aria-labelledby="start-title">
        <div class="section-header">
          <div>
            <span class="section-kicker">Start here</span>
            <h2 class="section-title" id="start-title">从这里开始</h2>
          </div>
        </div>
        <div class="portal-grid">
          <a class="portal-card" href="tiers.html">
            <div class="portal-top"><span class="portal-heading"><span class="portal-glyph">{SVGS["atlas"]}</span><span class="portal-num mono">01 / ATLAS</span></span><span class="portal-icon">{SVGS["arrow_up_right"]}</span></div>
            <div><h3 class="portal-title">量级天梯</h3><p class="portal-text">按序位、跨度或能量检索，从昆虫级连续查阅至论天最上。</p></div>
            <span class="portal-link">进入 {len(tiers)} 个档位 →</span>
          </a>
          <a class="portal-card" href="characters.html">
            <div class="portal-top"><span class="portal-heading"><span class="portal-glyph">{SVGS["dossier"]}</span><span class="portal-num mono">02 / DOSSIERS</span></span><span class="portal-icon">{SVGS["arrow_up_right"]}</span></div>
            <div><h3 class="portal-title">角色档案</h3><p class="portal-text">先看定级结论，再按章节核对完整证据、计算与存疑说明。</p></div>
            <span class="portal-link">查阅 {len(all_chars)} 份档案 →</span>
          </a>
          <div class="portal-card portal-library">
            <div class="portal-top"><span class="portal-heading"><span class="portal-glyph">{SVGS["library"]}</span><span class="portal-num mono">03 / LIBRARY</span></span></div>
            <div><h3 class="portal-title">规则与资料</h3><p class="portal-text">保留完整原文与章节目录，方便逐条核对。</p></div>
            <div class="library-links">
              <a href="rules.html"><span>衡天量级体系</span><span class="mono">第六版 →</span></a>
              <a href="materials.html"><span>材质与破坏能量</span><span class="mono">第二版 →</span></a>
            </div>
          </div>
        </div>
      </section>

      {featured_section}
    </div>
    """
    return render_shell(title="首页", page_id="home", active_nav="home", body_html=body, root_prefix="./")

def build_tiers_page(
    tiers: List[Dict[str, Any]],
    groups: List[Dict[str, Any]],
    all_chars: List[Dict[str, Any]],
) -> str:
    group_map = {g["id"]: g for g in groups}
    char_count_by_tier: Dict[str, int] = {}
    for c in all_chars:
        slug = c.get("tier_slug")
        if slug:
            char_count_by_tier[slug] = char_count_by_tier.get(slug, 0) + 1

    ranked = sorted((t for t in tiers if not t.get("unranked")), key=lambda t: t["order"])
    all_ordered = ranked + [t for t in tiers if t.get("unranked")]
    tier_art_urls = {
        t["slug"]: f"static/img/tiers/{tier_art_stem(t['slug'], t['group_id'])}.jpg"
        for t in all_ordered
    }
    # 卡片用的是 560px 宽的 webp（98 张 15.5 MB → 1.5 MB）；原图留给详情页页头与灯箱。
    tier_card_art_urls = {}
    for slug, url in tier_art_urls.items():
        webp = url.rsplit(".", 1)[0].replace("static/img/tiers/", "static/img/tiers/card/") + ".webp"
        tier_card_art_urls[slug] = webp if (ROOT / webp).is_file() else url
    tier_art_manifest = json.dumps(tier_card_art_urls, ensure_ascii=False).replace("</", "<\\/")
    tier_tuning_manifest = json.dumps(
        {t["slug"]: tier_art_tuning(t["slug"]) for t in all_ordered}, ensure_ascii=False
    ).replace("</", "<\\/")
    ordered_gids: List[str] = []
    for t in all_ordered:
        if t["group_id"] not in ordered_gids:
            ordered_gids.append(t["group_id"])

    ssr_sections: List[str] = []
    for gid in ordered_gids:
        group = group_map.get(gid, {"title": gid})
        items = [t for t in all_ordered if t["group_id"] == gid]
        cards: List[str] = []
        for t in items:
            order = "待定" if t.get("unranked") else f"#{t['order']:02d}"
            count = char_count_by_tier.get(t["slug"], 0)
            art_url = tier_card_art_urls[t["slug"]]
            art_tuning = tier_art_tuning(t["slug"])
            char_pill = f'<span class="tier-char-count">{count} 角色</span>' if count else ""
            cards.append(f"""
                <a class="tier-card" data-domain="{esc(t['domain'])}" href="tier/{esc(t['slug'])}.html">
                  <span class="tier-card-art" aria-hidden="true" style="{art_tuning}"><img src="{esc(art_url)}" alt="" loading="lazy" decoding="async"></span>
                  <div class="tier-card-top">
                    <span class="tier-badge mono">⊙ {esc(t['code'])}</span>
                    <span class="tier-top-right">{char_pill}<span class="tier-seq mono">{order}</span></span>
                  </div>
                  <div class="tier-name-row"><h3 class="tier-name">{esc(t['name'])}</h3></div>
                  <div class="tier-energy mono">{esc(t['energy'])}</div>
                  <p class="tier-scale">{esc(t['scale'])}</p>
                </a>""")
        ssr_sections.append(f"""
            <section class="group-section" id="group-{esc(gid)}">
              <div class="group-header"><h2 class="group-title">{esc(group['title'])}</h2><span class="group-sub">{len(items)} 档</span></div>
              <div class="tier-grid">{''.join(cards)}</div>
            </section>""")

    counts: Dict[str, int] = {}
    for t in tiers:
        domain = t.get("domain", "unranked")
        counts[domain] = counts.get(domain, 0) + 1

    body = f"""
    <div class="container">
      <section class="category-hub" aria-labelledby="tiers-title">
        <div class="category-hub-body">
          <div class="hub-kicker-row">
            <span class="hub-kicker-badge mono">TIER ATLAS · 第六版</span>
            <span class="count-badge mono" id="tier-result-count">{len(tiers)} / {len(tiers)} 档</span>
          </div>
          <div><h1 class="page-title" id="tiers-title">量级天梯</h1><p class="page-desc">从 #01 昆虫级到 #97 论天最上，按能量与数学结构递增；另有 1 档待定，不编号。</p></div>
        </div>
      </section>

      <div class="control-panel">
        <div class="control-row">
          <div class="seg-group" role="group" aria-label="视图模式">
            <button type="button" class="seg-btn active" data-tier-view="card">卡片</button>
            <button type="button" class="seg-btn" data-tier-view="flat">天梯</button>
            <button type="button" class="seg-btn" data-tier-view="table">总表</button>
          </div>
          <div class="search-field">
            <input type="search" class="search-input" id="tier-filter-input" placeholder="搜索代字、名称、能量或参照物…" autocomplete="off">
            <button type="button" class="clear-input-btn" id="tier-filter-clear">清空</button>
          </div>
        </div>
        <div class="control-row divider-top">
          <div class="chip-rail" role="group" aria-label="量级区间筛选">
            <button type="button" class="chip-btn active" data-tier-seg="all">全部 {len(tiers)}</button>
            <button type="button" class="chip-btn" data-tier-seg="terrestrial">个体—地表 {counts.get('terrestrial', 0)}</button>
            <button type="button" class="chip-btn" data-tier-seg="stellar">行星—恒星 {counts.get('stellar', 0)}</button>
            <button type="button" class="chip-btn" data-tier-seg="transition">过渡 {counts.get('transition', 0)}</button>
            <button type="button" class="chip-btn" data-tier-seg="cosmic">恒星系—宇宙 {counts.get('cosmic', 0)}</button>
            <button type="button" class="chip-btn" data-tier-seg="fgh">广义无限 {counts.get('fgh', 0)}</button>
            <button type="button" class="chip-btn" data-tier-seg="beyond">论外—论天 {counts.get('beyond', 0)}</button>
            <button type="button" class="chip-btn" data-tier-seg="unranked">待定 {counts.get('unranked', 0)}</button>
          </div>
        </div>
      </div>
      <div class="content-section" id="tiers-explorer-mount">{''.join(ssr_sections)}</div>
      <script>window.PW_TIER_ART_URLS = {tier_art_manifest};window.PW_TIER_ART_TUNING = {tier_tuning_manifest};</script>
    </div>
    """
    return render_shell(title="量级天梯", page_id="tiers", active_nav="tiers", body_html=body, root_prefix="./")

def build_tier_detail_pages(
    tiers: List[Dict[str, Any]],
    groups: List[Dict[str, Any]],
    all_chars: List[Dict[str, Any]],
    rules_title_to_id: Dict[str, str],
) -> None:
    TIER_OUT_DIR.mkdir(parents=True, exist_ok=True)
    for old in TIER_OUT_DIR.glob("*.html"):
        old.unlink()

    group_map = {g["id"]: g for g in groups}
    tier_by_slug = {t["slug"]: t for t in tiers}
    ranked = sorted([t for t in tiers if not t.get("unranked")], key=lambda x: x["order"])

    for t in tiers:
        g = group_map.get(t["group_id"], {"title": t["group_id"], "subtitle": ""})
        tier_art_src = f"../static/img/tiers/{esc(tier_art_stem(t['slug'], t['group_id']))}.jpg"
        tier_tuning = tier_art_tuning(t["slug"])
        is_unranked = bool(t.get("unranked"))

        prev_t = None
        next_t = None
        neighbors: List[Dict[str, Any]] = []
        if not is_unranked:
            idx = next(i for i, item in enumerate(ranked) if item["slug"] == t["slug"])
            if idx > 0:
                prev_t = ranked[idx - 1]
            if idx + 1 < len(ranked):
                next_t = ranked[idx + 1]
            neighbors = ranked[max(0, idx - 2) : min(len(ranked), idx + 3)]

        rule_sec_title = t.get("rule_section", "")
        rule_anchor = rules_title_to_id.get(rule_sec_title, "")
        rule_href = f"../rules.html#{rule_anchor}" if rule_anchor else "../rules.html"

        chars_in_tier = [c for c in all_chars if c.get("tier_slug") == t["slug"]]
        if chars_in_tier:
            char_list_html = (
                '<div class="char-grid">'
                + "".join(render_char_card_html(c, tier_by_slug, "../") for c in chars_in_tier)
                + "</div>"
            )
        else:
            char_list_html = f"""
            <div class="empty-notice">
              <span>当前档位暂无已收录角色档案。</span>
              <a class="btn btn-secondary btn-sm" href="../characters.html">前往角色档案 →</a>
            </div>
            """

        neighbor_section = ""
        if neighbors:
            rows = "".join(
                f'<a class="neighbor-row {"current" if nb["slug"] == t["slug"] else ""}" href="{esc(nb["slug"])}.html">'
                f'<span class="mono">#{nb["order"]:02d} · ⊙ {esc(nb["code"])}</span>'
                f'<span>{esc(nb["name"])}</span>'
                f'<span class="mono">{esc(nb["energy"])}</span>'
                f"</a>"
                for nb in neighbors
            )
            neighbor_section = f"""
            <section class="section-block">
              <div class="section-header">
                <h2 class="section-title">相邻天梯刻度（从小到大连续上下文）</h2>
              </div>
              <div class="neighbor-stack">{rows}</div>
            </section>
            """

        prev_html = (
            f"""<a class="pager-card" href="{esc(prev_t['slug'])}.html">
                  <span class="pager-dir">← 上一档（更低量级）</span>
                  <span class="pager-title">#{prev_t['order']:02d} · ⊙ {esc(prev_t['code'])} {esc(prev_t['name'])}</span>
                  <span class="pager-sub mono">{esc(prev_t['energy'])}</span>
                </a>"""
            if prev_t
            else """<div class="pager-card disabled">
                      <span class="pager-dir">← 起点档位</span>
                      <span class="pager-title">已是最低量级（#01 昆虫级）</span>
                    </div>"""
        )

        next_html = (
            f"""<a class="pager-card next" href="{esc(next_t['slug'])}.html">
                  <span class="pager-dir">下一档（更高量级） →</span>
                  <span class="pager-title">#{next_t['order']:02d} · ⊙ {esc(next_t['code'])} {esc(next_t['name'])}</span>
                  <span class="pager-sub mono">{esc(next_t['energy'])}</span>
                </a>"""
            if next_t
            else """<div class="pager-card next disabled">
                      <span class="pager-dir">顶点档位 →</span>
                      <span class="pager-title">已是最高量级（#97 论天最上）</span>
                    </div>"""
        )

        order_badge = "待定档" if is_unranked else f"序位 #{t['order']:02d} / 97"

        body = f"""
        <div class="container detail-stack tier-detail-stack" id="group-{esc(t['group_id'])}" style="{tier_tuning}">
          <div class="subpage-bar">
            <button type="button" class="back-btn js-smart-back" data-fallback="tiers.html" data-fallback-name="量级天梯">
              {SVGS["arrow_left"]} <span class="js-back-label">返回量级天梯</span>
            </button>
            <nav class="breadcrumbs" aria-label="面包屑">
              <a href="../index.html">首页</a>
              <span>/</span>
              <a href="../tiers.html">量级天梯</a>
              <span>/</span>
              <span>⊙ {esc(t['code'])} {esc(t['name'])}</span>
            </nav>
          </div>

          <section class="dossier-header tier-dossier">
            <div class="page-header-art" aria-hidden="true">
              <img class="page-header-img" src="{tier_art_src}" alt="">
            </div>
            <div class="dossier-body">
              <div class="dossier-top">
                <div>
                  <div class="char-tags">
                    <span class="tier-badge gold mono">⊙ {esc(t['code'])}</span>
                    <span class="count-badge mono">{order_badge}</span>
                    <span class="tag-pill tier-group-pill"><span class="tier-group-mark" aria-hidden="true"></span>{esc(g.get('short_title') or g['title'])}</span>
                  </div>
                  <h1 class="page-title">{esc(t['family']) + '系' if t['family'].split('（')[0] == t['name'] else esc(t['name']) + ' · ' + esc(t['family']) + '系'}</h1>
                  <p class="page-desc">{esc(t.get('notes', ''))}</p>
                </div>
                <a class="btn btn-secondary btn-sm" href="{rule_href}">
                  查阅《衡天第六版》对应章节 {SVGS["arrow_up_right"]}
                </a>
              </div>

            </div>
          </section>

          <section class="spec-grid">
            <div class="spec-card">
              <div class="spec-label">能量阈值 / 数学定义</div>
              <div class="spec-val accent mono">{esc(t['energy'])}</div>
            </div>
            <div class="spec-card">
              <div class="spec-label">覆盖尺度与典型参照物</div>
              <div class="spec-val">{esc(t['scale'])}</div>
            </div>
            <div class="spec-card">
              <div class="spec-label">物理 / 数学计算模型</div>
              <div class="spec-val">{esc(t['model'])}</div>
            </div>
          </section>

          <section class="section-block">
            <div class="section-header">
              <h2 class="section-title">本档位角色（{len(chars_in_tier)}）</h2>
            </div>
            {char_list_html}
          </section>

          <div class="pager-grid">
            {prev_html}
            {next_html}
          </div>
        </div>
        """

        page_html = render_shell(
            title=f"⊙{t['code']} {t['name']}",
            page_id=f"tier-{t['slug']}",
            active_nav="tiers",
            body_html=body,
            root_prefix="../",
        )
        (TIER_OUT_DIR / f"{t['slug']}.html").write_text(page_html, encoding="utf-8")


def build_characters_page(all_chars: List[Dict[str, Any]], tiers: List[Dict[str, Any]]) -> str:
    tier_by_slug = {t["slug"]: t for t in tiers}
    sorted_chars = sorted(all_chars, key=lambda c: (tier_by_slug.get(c.get("tier_slug", ""), {}).get("order", 999), c.get("pinyin") or c.get("name") or ""))
    compact = len(all_chars) <= 8
    cards = "".join(render_char_card_html(c, tier_by_slug, "") for c in sorted_chars)

    if sorted_chars:
        ssr_mount_inner = f'<div class="char-grid compact-roster-grid">{cards}</div>' if compact else f"""
        <section class="group-section" id="char-scale-list">
          <div class="group-header"><h2 class="group-title">按量级递增</h2><span class="group-sub">{len(sorted_chars)} 位角色</span></div>
          <div class="char-grid">{cards}</div>
        </section>"""
    else:
        ssr_mount_inner = """
        <div class="empty-state-box"><h3 class="empty-state-title">暂无角色档案</h3><p class="empty-state-sub">新档案收录后会显示在这里。</p></div>"""

    series_options = ""
    if not compact:
        all_series = sorted({c["series"] for c in all_chars if c.get("series")})
        series_options = f'<select class="select-control" id="char-series-select" aria-label="按作品筛选"><option value="all">全部作品（{len(all_series)}）</option>' + "".join(f'<option value="{esc(s)}">{esc(s)}</option>' for s in all_series) + "</select>"

    domain_controls = "" if compact else """
        <div class="control-row divider-top"><div class="chip-rail" role="group" aria-label="角色所属量级区间">
          <button type="button" class="chip-btn active" data-char-domain="all">全部区间</button>
          <button type="button" class="chip-btn" data-char-domain="terrestrial">个体—地表</button>
          <button type="button" class="chip-btn" data-char-domain="stellar">行星—恒星</button>
          <button type="button" class="chip-btn" data-char-domain="transition">过渡</button>
          <button type="button" class="chip-btn" data-char-domain="cosmic">恒星系—宇宙</button>
          <button type="button" class="chip-btn" data-char-domain="fgh">广义无限</button>
          <button type="button" class="chip-btn" data-char-domain="beyond">论外—论天</button>
        </div></div>"""
    alpha_bar = "" if compact else '<div class="alpha-bar" id="char-alpha-bar" aria-label="首字母快速定位"><div class="alpha-letters" id="char-alpha-letters"></div></div>'

    body = f"""
    <div class="container">
      <section class="category-hub" aria-labelledby="characters-title">
        <div class="category-hub-body">
          <div class="hub-kicker-row"><span class="hub-kicker-badge mono">CHARACTER DOSSIERS</span><span class="count-badge mono" id="char-result-count">{len(all_chars)} / {len(all_chars)} 位</span></div>
          <div><h1 class="page-title" id="characters-title">角色档案</h1><p class="page-desc">先看结论，再进入完整档案核对证据、计算与存疑说明。</p></div>
        </div>
      </section>
      <div class="control-panel">
        <div class="control-row">
          <div class="control-cluster">
            <div class="seg-group" role="group" aria-label="角色排序方式"><button type="button" class="seg-btn active" data-char-sort="asc">量级 ↑</button><button type="button" class="seg-btn" data-char-sort="alpha">A–Z</button></div>
            {series_options}
          </div>
          <div class="search-field"><input type="search" class="search-input" id="char-filter-input" placeholder="搜索角色、作品或量级…" autocomplete="off"></div>
        </div>
        {domain_controls}
      </div>
      {alpha_bar}
      <div class="content-section" id="chars-explorer-mount">{ssr_mount_inner}</div>
    </div>
    """
    return render_shell(title="角色档案", page_id="characters", active_nav="characters", body_html=body, root_prefix="./")

def build_character_detail_pages(
    all_chars: List[Dict[str, Any]],
    tiers: List[Dict[str, Any]],
    groups: List[Dict[str, Any]],
    rules_title_to_id: Dict[str, str],
) -> List[Dict[str, str]]:
    if CHAR_OUT_DIR.exists():
        for old in CHAR_OUT_DIR.glob("*.html"):
            old.unlink()

    if not all_chars:
        if CHAR_OUT_DIR.exists() and not any(CHAR_OUT_DIR.iterdir()):
            CHAR_OUT_DIR.rmdir()
        return []

    CHAR_OUT_DIR.mkdir(parents=True, exist_ok=True)
    tier_by_slug = {t["slug"]: t for t in tiers}
    group_map = {g["id"]: g for g in groups}
    char_doc_index_entries: List[Dict[str, str]] = []

    ordered_chars = sorted(
        all_chars,
        key=lambda c: (
            tier_by_slug.get(c.get("tier_slug", ""), {}).get("order", 999),
            c.get("pinyin") or c.get("name") or "",
        ),
    )

    for idx, c in enumerate(ordered_chars):
        t = tier_by_slug.get(c.get("tier_slug", ""), tier_by_slug.get("pending", tiers[-1]))
        g = group_map.get(t["group_id"], {"title": t["group_id"], "subtitle": ""})
        prev_c = ordered_chars[idx - 1] if idx > 0 else None
        next_c = ordered_chars[idx + 1] if idx + 1 < len(ordered_chars) else None

        initial = esc((c.get("initial") or "#").upper())
        t_order_str = "待定档" if t.get("unranked") else f"#{t['order']:02d}"

        rule_sec_title = t.get("rule_section", "")
        rule_anchor = rules_title_to_id.get(rule_sec_title, "")
        rule_href = f"../rules.html#{rule_anchor}" if rule_anchor else "../rules.html"

        mod_chips_html = "".join(f'<span class="tag-pill">{esc(m)}</span>' for m in (c.get("modifiers") or []))
        full_writing = c.get("full_writing") or (
            f"综合量级：⊙{t['code']}——{t['name']}（{t['scale']}，能量/结构基准 {t['energy']}）。"
        )
        group_badge_label = g.get("short_title") or g["title"]

        submeta_parts: List[str] = []
        if c.get("realm"):
            submeta_parts.append(f"形态：{esc(c['realm'])}")
        if c.get("alias"):
            submeta_parts.append(f"别称：{esc(c['alias'])}")
        if c.get("doc_date"):
            submeta_parts.append(f"定级日期：{esc(c['doc_date'])}")
        if not submeta_parts:
            submeta_parts.append(f"出处：{esc(c.get('series') or '未标注')}")
        submeta_html = "<span>·</span>".join(f"<span>{p}</span>" for p in submeta_parts)

        floor_val_html = format_evidence_html(c.get("floor_tier") or t["energy"])
        ceiling_val_html = format_evidence_html(c.get("ceiling_note") or t["scale"])
        basis_val_html = format_evidence_html(
            c.get("core_basis") or c.get("credibility") or f"依据《衡天⊙ 第六版》{t['name']}标准评定"
        )
        floor_label = "保底量级" if c.get("floor_tier") else "主档能量带"
        ceiling_label = "上限边界与反证" if c.get("ceiling_note") else "主档覆盖尺度"

        visual = c.get("visual") or {}
        detail_lede = c.get("detail_lede") or c.get("summary") or ""
        header_art_src = resolve_rel_asset(visual.get("art_url") or "static/img/character-chronicle.jpg", "../")
        header_class = f"dossier-header character-dossier theme-{esc(c['slug'])}" if visual else "dossier-header"
        dossier_masthead_html = ""
        if visual:
            dossier_masthead_html = f"""
            <div class="dossier-masthead">
              <span class="dossier-kicker mono">{esc(visual.get('kicker') or 'CHARACTER OBSERVATION')}</span>
              <span class="dossier-register mono">{esc(visual.get('register') or c['slug'].upper())}</span>
            </div>"""
        fact_items_html = "".join(
            f"""<div class="dossier-fact"><span class="fact-label">{esc(item.get('label') or '')}</span><strong class="fact-value">{esc(item.get('value') or '')}</strong><span class="fact-note">{format_evidence_html(item.get('note') or '')}</span></div>"""
            for item in (visual.get("facts") or [])
        )
        dossier_fact_rail_html = f'<div class="dossier-fact-rail">{fact_items_html}</div>' if fact_items_html else ""
        portrait_index_html = f'<span class="portrait-index mono">{esc(visual.get("art_badge"))}</span>' if visual.get("art_badge") else ""

        portrait_src = resolve_rel_asset(c.get("portrait_url") or c.get("image_url") or "", "../")
        if portrait_src:
            portrait_caption = esc(c.get("portrait_caption") or "")
            p_shape = c.get("portrait_shape") or c.get("image_shape") or "portrait"
            body_layout_cls = "has-landscape" if p_shape == "landscape" else "has-portrait"
            pw = c.get("portrait_w") or c.get("image_w")
            ph = c.get("portrait_h") or c.get("image_h")
            p_dim_attrs = f' width="{int(pw)}" height="{int(ph)}"' if pw and ph else ""
            dossier_body_html = f"""
            <div class="dossier-body {body_layout_cls}">
              <div class="dossier-main-col">
                <div class="char-tags">
                  <span class="tag-pill accent">{esc(group_badge_label)}</span>
                  <span class="tag-pill">{esc(c.get('series') or '未标注出处')}</span>
                  {mod_chips_html}
                </div>

                <div>
                  <h1 class="page-title">{esc(c['name'])}</h1>
                  <div class="dossier-submeta">{submeta_html}</div>
                </div>

                <p class="page-desc">{esc(detail_lede)}</p>

                <div class="dossier-kpi-grid">
                  <div class="dossier-kpi-card">
                    <div class="kpi-label">综合主档定级</div>
                    <div class="kpi-value">
                      <a class="kpi-tier-link mono" href="../tier/{esc(t['slug'])}.html" title="查看所属主档规格页">
                        <span>⊙ {esc(t['code'])} · {esc(t['name'])}（{t_order_str}）</span>
                        {SVGS["arrow_up_right"]}
                      </a>
                    </div>
                  </div>
                  <div class="dossier-kpi-card">
                    <div class="kpi-label">{floor_label}</div>
                    <div class="kpi-value">{floor_val_html}</div>
                  </div>
                </div>

                <div class="dossier-actions-row"><a class="text-link" href="{rule_href}">对照衡天规则原文 →</a></div>

                <div class="full-writing-box">
                  <div class="box-kicker">正式完整书写摘要</div>
                  <div>{format_evidence_html(full_writing)}</div>
                  {f'<div class="box-rankline"><span class="box-rank-kicker mono">位格</span><span>{format_evidence_html(c["rank_writing"])}</span></div>' if c.get("rank_writing") else ""}
                  {f'<div class="box-subnote">证据链核验摘要：{format_evidence_html(c["credibility"])}</div>' if c.get("credibility") else ""}
                </div>
              </div>

              <aside class="char-portrait-stage" aria-label="{esc(c['name'])}">
                <div class="char-portrait-canvas">
                  {portrait_index_html}
                  <img class="char-portrait-img fade-on-load" src="{esc(portrait_src)}" alt="{esc(c['name'])}"{p_dim_attrs}>
                </div>
                {f'<div class="char-portrait-caption">{portrait_caption}</div>' if portrait_caption else ""}
              </aside>
            </div>"""
        else:
            dossier_body_html = f"""
            <div class="dossier-body">
              <div class="dossier-top">
                <div class="dossier-title-block">
                  <div class="char-monogram lg">{esc(c["name"][:1])}</div>
                  <div>
                    <h1 class="page-title">{esc(c['name'])}</h1>
                    <div class="dossier-submeta">{submeta_html}</div>
                  </div>
                </div>

                <div class="dossier-seal-col">
                  <a class="tier-seal-link mono" href="../tier/{esc(t['slug'])}.html" title="查看所属主档规格页">
                    <span>⊙ {esc(t['code'])}</span>
                    <span>{esc(t['name'])}</span>
                    <span>{t_order_str}</span>
                    {SVGS["arrow_up_right"]}
                  </a>
                  <div class="char-tags">
                    <span class="tag-pill accent">{esc(group_badge_label)}</span>
                    {mod_chips_html}
                  </div>
                </div>
              </div>

              <p class="page-desc">{esc(detail_lede)}</p>

              <div class="full-writing-box">
                <div class="box-kicker">正式完整书写摘要</div>
                <div>{format_evidence_html(full_writing)}</div>
                {f'<div class="box-rankline"><span class="box-rank-kicker mono">位格</span><span>{format_evidence_html(c["rank_writing"])}</span></div>' if c.get("rank_writing") else ""}
                {f'<div class="box-subnote">证据链核验摘要：{format_evidence_html(c["credibility"])}</div>' if c.get("credibility") else ""}
              </div>
            </div>"""

        has_full_doc = False
        center_content_html = ""
        doc_rel_path = c.get("doc_path")
        if doc_rel_path and (ROOT / doc_rel_path).exists():
            has_full_doc = True
            raw_doc_md = (ROOT / doc_rel_path).read_text(encoding="utf-8")
            body_doc_md = strip_character_doc_front_banner(raw_doc_md)
            # 定级原文里的「【插图位置 · 图N】文件名.png」是随包给的制作标注，
            # 用来指明证据图的插入位置，不是条目的正文。存档 md 逐字保留不动，
            # 只在渲染时跳过这些标记行；图片本身由 image_map 按原位置正常显示。
            body_doc_md = re.sub(
                r"^\s*\*\*【插图位置\s*·\s*图\d+】.*\*\*\s*$\n?",
                "", body_doc_md, flags=re.M,
            )
            doc_renderer = VerbatimMarkdownRenderer(image_map=c.get("image_map"), base_dir=CHAR_OUT_DIR)
            rendered_doc_html = doc_renderer.render(body_doc_md)
            toc_links_html = "".join(
                f'<a class="toc-item toc-lvl-{item["level"]}" href="#{esc(item["id"])}">{esc(item["title"])}</a>'
                for item in doc_renderer.toc
            )
            for sec in doc_renderer.sections_for_index:
                clean_txt = re.sub(r"\s+", " ", sec["text"]).strip()
                char_doc_index_entries.append(
                    {
                        "type": "char",
                        "code": f"{c.get('initial', '')} ⊙{t['code']}",
                        "title": f"{c['name']} · {sec['title']}",
                        "badge": f"角色档案 · ⊙{t['code']}",
                        "pinyin": c.get("pinyin", ""),
                        "text": clean_txt,
                        "url": f"character/{c['slug']}.html#{sec['id']}",
                    }
                )

            doc_basis_label = esc(c.get("doc_basis") or "依据《衡天⊙ 多维战力量级体系（第六版）》")
            center_content_html = f"""
          <div class="doc-layout">
            <aside class="doc-sidebar" id="doc-sidebar" aria-label="定级档案目录">
              <div class="toc-head">
                <div class="toc-head-row">
                  <span>档案章节目录</span>
                  <span class="mono toc-count">{len(doc_renderer.toc)} 节</span>
                  <button type="button" class="toc-close" id="toc-drawer-close" aria-label="关闭章节目录">
                    <svg class="svg-icon sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M18 6 6 18"/><path d="m6 6 12 12"/></svg>
                  </button>
                </div>
                <input type="search" class="toc-filter" id="toc-filter-input" placeholder="筛选章节…" autocomplete="off">
              </div>
              <nav class="toc-list" id="toc-nav">
                {toc_links_html}
              </nav>
              <div class="toc-foot">
                <button type="button" class="toc-foot-btn" id="toc-open-nav-btn">全站导航</button>
                <a class="toc-foot-btn" href="../search.html">全站检索</a>
              </div>
            </aside>

            <article class="doc-panel">
              <div class="doc-toolbar">
                <div class="doc-source-info">
                  <span>定级档案全文</span>
                  <span>·</span>
                  <span>{doc_basis_label}</span>
                </div>
              </div>

              <div class="markdown-body">
                {rendered_doc_html}
              </div>
            </article>
            {READER_RAIL_HTML}
          </div>"""
        else:
            dims = c.get("dims") or {}
            dim_cards_html: List[str] = []
            for dim_key, dim_title, dim_desc in DIM_META:
                raw_val = dims.get(dim_key, "〔缺〕")
                wide_cls = "wide" if dim_key == "性" else ""
                dim_cards_html.append(
                    f"""
                    <div class="dim-detail-card {wide_cls}">
                      <div class="dim-detail-head">
                        <span class="dim-symbol mono">{esc(dim_key)}</span>
                        <div>
                          <div class="dim-title">{esc(dim_title)}</div>
                          <div class="dim-desc">{esc(dim_desc)}</div>
                        </div>
                      </div>
                      <div class="dim-value">{format_evidence_html(raw_val)}</div>
                    </div>"""
                )
            center_content_html = f"""
          <section class="section-block">
            <div class="section-header">
              <div>
                <span class="section-kicker">Seven-Dimension Assessment</span>
                <h2 class="section-title">七维战力分项评定</h2>
              </div>
            </div>
            <div class="dim-matrix-grid">
              {"".join(dim_cards_html)}
            </div>
          </section>"""

        prev_html = (
            f"""<a class="pager-card" href="{esc(prev_c['slug'])}.html">
                  <span class="pager-dir">← 上一位角色（更低量级）</span>
                  <span class="pager-title">{esc(prev_c['name'])}</span>
                  <span class="pager-sub mono">⊙ {esc(tier_by_slug.get(prev_c.get('tier_slug',''), {}).get('code', '待定'))} · 首字母 {esc((prev_c.get('initial') or '#').upper())}</span>
                </a>"""
            if prev_c
            else """<div class="pager-card disabled">
                      <span class="pager-dir">← 序列起点</span>
                      <span class="pager-title">已是当前库内最低量级角色</span>
                    </div>"""
        )

        next_html = (
            f"""<a class="pager-card next" href="{esc(next_c['slug'])}.html">
                  <span class="pager-dir">下一位角色（更高量级） →</span>
                  <span class="pager-title">{esc(next_c['name'])}</span>
                  <span class="pager-sub mono">⊙ {esc(tier_by_slug.get(next_c.get('tier_slug',''), {}).get('code', '待定'))} · 首字母 {esc((next_c.get('initial') or '#').upper())}</span>
                </a>"""
            if next_c
            else """<div class="pager-card next disabled">
                      <span class="pager-dir">序列顶点 →</span>
                      <span class="pager-title">已是当前库内最高量级角色</span>
                    </div>"""
        )

        tier_anchor_section = (
            ""
            if has_full_doc
            else f"""
          <section class="section-block">
            <div class="section-header">
              <div>
                <span class="section-kicker">Tier Anchor</span>
                <h2 class="section-title">所属主档物理 / 数学基准对照</h2>
              </div>
              <a class="btn btn-secondary btn-sm" href="../tier/{esc(t['slug'])}.html">
                进入 ⊙{esc(t['code'])} 量级页 {SVGS["arrow_up_right"]}
              </a>
            </div>
            <div class="spec-grid">
              <div class="spec-card">
                <div class="spec-label">主档代字与序位</div>
                <div class="spec-val accent mono">⊙ {esc(t['code'])} · {esc(t['name'])}（{t_order_str}）</div>
              </div>
              <div class="spec-card">
                <div class="spec-label">能量阈值 / 超限基数</div>
                <div class="spec-val mono">{esc(t['energy'])}</div>
              </div>
              <div class="spec-card">
                <div class="spec-label">覆盖尺度与典型参照</div>
                <div class="spec-val">{esc(t['scale'])}</div>
              </div>
              <div class="spec-card">
                <div class="spec-label">对应《衡天第六版》章节</div>
                <div class="spec-val">
                  <a class="table-primary-link" href="{rule_href}">{esc(rule_sec_title or '查阅第六版规范原文')} →</a>
                </div>
              </div>
            </div>
          </section>"""
        )

        char_fx_html = char_identity_fx_html(c["slug"])
        infographic_html = render_character_infographic(c)

        body = f"""
        <div class="container detail-stack character-detail character-{esc(c['slug'])}">
          <div class="subpage-bar">
            <button type="button" class="back-btn js-smart-back" data-fallback="characters.html" data-fallback-name="角色档案库">
              {SVGS["arrow_left"]} <span class="js-back-label">返回角色档案库</span>
            </button>
            <nav class="breadcrumbs" aria-label="面包屑">
              <a href="../index.html">首页</a>
              <span>/</span>
              <a href="../characters.html">角色档案</a>
              <span>/</span>
              <span>{esc(c['name'])}</span>
            </nav>
          </div>

          <section class="{header_class}">
            <div class="page-header-art" aria-hidden="true">
              <img class="page-header-img fade-on-load" src="{esc(header_art_src)}" alt="">
            </div>
            {dossier_masthead_html}
            {dossier_body_html}
            {dossier_fact_rail_html}
          </section>

          {char_fx_html}
          {infographic_html}
          {center_content_html}
          {tier_anchor_section}

          <div class="pager-grid">
            {prev_html}
            {next_html}
          </div>
        </div>
        """

        preload_links = ""
        if header_art_src:
            preload_links += f'  <link rel="preload" as="image" href="{esc(header_art_src)}">\n'
        if portrait_src:
            preload_links += f'  <link rel="preload" as="image" href="{esc(portrait_src)}">\n'
        page_html = render_shell(
            title=f"{c['name']} · 角色战力档案",
            extra_head_links=preload_links,
            page_id=f"char-{c['slug']}",
            active_nav="characters",
            body_html=body,
            root_prefix="../",
            has_toc_button=has_full_doc,
            body_class=f"character-site character-{c['slug']}",
            skin_section=f"character-{c['slug']}",
        )
        # 根治「旧默认闪屏」：升格角色的标准页（带 .fade-on-load）不再落盘。
        # 这些角色的 character/<slug>.html 由后面的 build_*_default_from_* 整页覆盖；
        # 从源头不写标准页，构建中途失败也不会留下会闪屏的旧默认页。
        if c['slug'] not in PROMOTED_CHARACTER_SLUGS:
            (CHAR_OUT_DIR / f"{c['slug']}.html").write_text(page_html, encoding="utf-8")

    return char_doc_index_entries


def build_fulltext_doc_page(
    *,
    page_id: str,
    active_nav: str,
    title: str,
    subtitle: str,
    source_filename: str,
    masthead_img: str,
    md_text: str,
    other_doc_link: Tuple[str, str],
) -> Tuple[str, List[Dict[str, str]], Dict[str, str]]:
    renderer = VerbatimMarkdownRenderer()
    rendered_html = renderer.render(md_text)
    line_count = len(md_text.splitlines())

    # 正文第一行往往是和页头重复的大标题。把它收进页头：id 搬到大标题上，
    # 目录第一条仍然能跳（跳到页头），正文不再重复出现同一句话。
    folio_id = ""
    first_h1 = re.match(r'\s*<h1 id="([^"]+)"[^>]*>.*?</h1>\s*', rendered_html, re.S)
    if first_h1:
        folio_id = first_h1.group(1)
        rendered_html = rendered_html[first_h1.end():]

    toc_links: List[str] = []
    title_to_id: Dict[str, str] = {}
    for item in renderer.toc:
        title_to_id[item["title"]] = item["id"]
        toc_links.append(f'<a class="toc-item toc-lvl-{item["level"]}" href="#{esc(item["id"])}">{esc(item["title"])}</a>')

    rules_tab_cls = "codex-tab active" if active_nav == "rules" else "codex-tab"
    mat_tab_cls = "codex-tab active" if active_nav == "materials" else "codex-tab"
    version_label = "第六版 · 2026.11.15 修订（8.4 超越者定档 · 1.3 推定链 · 1.4 境界推定 · 1.7.1 保底量级）" if active_nav == "rules" else "第二版 · 物理参考"

    body = f"""
    <div class="container">
      <header class="codex-header">
        <nav class="codex-tabs" aria-label="规则与资料切换">
          <a class="{rules_tab_cls}" href="rules.html">衡天体系 · 第六版</a>
          <a class="{mat_tab_cls}" href="materials.html">材质与能量 · 第二版</a>
        </nav>
        <div class="codex-folio">
          <div class="codex-folio-kicker"><span class="codex-folio-badge mono">{version_label}</span><span>完整原文 · {len(renderer.toc)} 节</span></div>
          <h1 class="codex-folio-title"{' id="' + esc(folio_id) + '"' if folio_id else ''}>{esc(title)}</h1>
          <p class="codex-folio-desc">{esc(subtitle)}</p>
        </div>
      </header>

      <div class="doc-layout">
        <aside class="doc-sidebar" id="doc-sidebar" aria-label="全文目录">
          <div class="toc-head"><div class="toc-head-row"><span>本文目录</span><span class="mono toc-count">{len(renderer.toc)}</span><button type="button" class="toc-close" id="toc-drawer-close" aria-label="关闭目录"><svg class="svg-icon sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M18 6 6 18"/><path d="m6 6 12 12"/></svg></button></div><input type="search" class="toc-filter" id="toc-filter-input" placeholder="筛选章节…" autocomplete="off"></div>
          <nav class="toc-list" id="toc-nav">{''.join(toc_links)}</nav>
          <div class="toc-foot">
            <button type="button" class="toc-foot-btn" id="toc-open-nav-btn">全站导航</button>
            <a class="toc-foot-btn" href="search.html">全站检索</a>
          </div>
        </aside>
        <article class="doc-panel">
          <div class="doc-toolbar">
            <div class="doc-source-info"><span>衡天档案</span></div>
          </div>
          <div class="markdown-body">{rendered_html}</div>
        </article>
        {READER_RAIL_HTML}
      </div>
    </div>
    """
    full_html = render_shell(title=title, page_id=page_id, active_nav=active_nav, body_html=body, root_prefix="./", has_toc_button=True)
    return full_html, renderer.sections_for_index, title_to_id

# ---------------------------------------------------------------------------
# 角色信息图（移动端免滚动阅读）与角色专属氛围层
# ---------------------------------------------------------------------------
_TIERS_CACHE: Optional[List[Dict[str, Any]]] = None


def _tiers_list() -> List[Dict[str, Any]]:
    """惰性加载量级表，供信息图计算刻度位置。"""
    global _TIERS_CACHE
    if _TIERS_CACHE is None:
        with open(ROOT / "data" / "tiers.json", encoding="utf-8") as fh:
            _TIERS_CACHE = (json.load(fh).get("tiers") or [])
    return _TIERS_CACHE


def _dim_chip_label(text: str) -> str:
    """从维度说明里提取一个紧凑标签：量级代字〔置信度〕 / 数值〔置信度〕 / 〔置信度〕。"""
    s = (text or "").strip()
    m = re.search(r"(?:[⊙◎◯○◇△☆★]\s*)?([\u4e00-\u9fff]{1,2})\s*([△☆○◇★])\s*〔([^〕]*)〕", s)
    if m:
        return f"{m.group(1)}{m.group(2)}〔{m.group(3)}〕"
    m3 = re.search(r"([0-9.]+～[0-9.]+)\s*(?:倍?光速|\bc)?\s*〔([^〕]*)〕", s)
    if m3:
        return f"{m3.group(1)}〔{m3.group(2)}〕"
    m2 = re.search(r"〔([^〕]*)〕", s)
    if m2:
        return f"〔{m2.group(1)}〕"
    return s[:8]


def _pct(order: int, max_order: int) -> int:
    if max_order <= 0:
        return 50
    return max(3, min(97, round(order / max_order * 100)))


def char_identity_fx_html(slug: str) -> str:
    """角色专属氛围层：御兔为漂浮液态光斑，弗坦由 CSS ::after 渲染。"""
    if slug == "yutu":
        return '<div class="char-identity-fx" aria-hidden="true"><span></span><span></span><span></span></div>'
    return '<div class="char-identity-fx" aria-hidden="true"></div>'


def render_character_infographic(entry: Dict[str, Any]) -> str:
    """把长文档里的关键结论压成一张免滚动的信息图：刻度 + 维度 + 关键数字。"""
    tiers = _tiers_list()
    tier = next((t for t in tiers if t.get("slug") == entry.get("tier_slug")), None)
    main_code = (tier or {}).get("code") or entry.get("floor_tier") or "—"
    max_order = max((t.get("order") or 0) for t in tiers) or 1
    order = (tier or {}).get("order") or 0
    pos = _pct(order, max_order)

    landmarks = ["城", "国", "恒", "宇", "超", "无", "论外"]
    labels_html = ""
    for lm in landmarks:
        hit = next((x for x in tiers if (x.get("code") or "").startswith(lm)), None)
        if hit and hit.get("order"):
            labels_html += f'<span style="left:{_pct(hit["order"], max_order)}%">{lm}</span>'

    dims = entry.get("dims") or {}
    dim_html = []
    for key in ("破", "控", "域", "御", "速", "算", "性"):
        label = _dim_chip_label(dims.get(key, "")) if dims.get(key) else "〔缺〕"
        miss = "is-missing" if label == "〔缺〕" else ""
        dim_html.append(f'<div class="char-dim {miss}"><b>{key}</b><span>{esc(label)}</span></div>')
    dims_html = "".join(dim_html)

    facts = (entry.get("visual") or {}).get("facts") or []
    facts_html = "".join(
        f'<div class="char-fact"><span class="char-fact-k">{esc(str(f.get("label", "")))}</span>'
        f'<span class="char-fact-v">{esc(str(f.get("value", "")))}</span></div>'
        for f in facts[:3]
    )

    modifiers = entry.get("modifiers") or []
    mod_html = f'<span class="char-info-note">{esc(" · ".join(modifiers[:4]))}</span>' if modifiers else ""

    return f"""
        <section class="char-info-panel" aria-label="量级信息图">
          <div class="char-info-kicker">量级刻度 / TIER SCALE</div>
          <div class="char-info-head">
            <span class="char-info-main">⊙ {esc(main_code)}<span class="char-info-code">〔主档〕</span></span>
            {mod_html}
          </div>
          <div class="char-scale">
            <div class="char-scale-track">
              <span class="char-scale-fill" style="--pos:{pos}%"></span>
              <i class="char-scale-mark" style="--pos:{pos}%"></i>
            </div>
            <div class="char-scale-labels">{labels_html}</div>
          </div>
          <div class="char-dims">{dims_html}</div>
          {f'<div class="char-facts">{facts_html}</div>' if facts_html else ""}
        </section>"""


def build_search_page() -> str:
    body = f"""
    <div class="container">
      <header class="page-header search-page-header">
        <div class="page-header-body">
          <div class="page-title-row">
            <div><span class="section-kicker">Search PowerWiki</span><h1 class="page-title">搜索全站</h1><p class="page-desc">检索量级、角色证据、第六版规则与材质数据。</p></div>
            <span class="count-badge mono" id="dedicated-search-count">准备就绪</span>
          </div>
        </div>
      </header>
      <div class="control-panel">
        <div class="search-field full"><input type="search" class="search-input lg" id="dedicated-search-input" placeholder="输入关键词；用空格组合多个条件…" autofocus></div>
        <div class="control-row"><div class="chip-rail" aria-label="搜索范围">
          <button type="button" class="chip-btn active" data-page-search-type="all">全部</button>
          <button type="button" class="chip-btn" data-page-search-type="tier">量级</button>
          <button type="button" class="chip-btn" data-page-search-type="char">角色</button>
          <button type="button" class="chip-btn" data-page-search-type="rules">第六版规则</button>
          <button type="button" class="chip-btn" data-page-search-type="materials">材质数据</button>
        </div></div>
      </div>
      <div class="content-section" id="dedicated-search-results"></div>
    </div>
    """
    return render_shell(title="全站搜索", page_id="search", active_nav="search", body_html=body, root_prefix="./")


def build_404_page() -> str:
    """站内 404 页：GitHub Pages 对任何深度错误地址都返回它，
    所以所有 CSS/JS/链接必须用 /powerwiki/ 开头的绝对路径，不能用相对路径。"""
    base = "/powerwiki/"
    links = [
        (base + "index.html", "返回首页", "查量级、看角色、读原文"),
        (base + "tiers.html", "量级天梯", "98 档量级总表"),
        (base + "characters.html", "角色档案", "定级结论与证据原文"),
        (base + "search.html", "全站检索", "按关键词查找站内内容"),
    ]
    cards = "".join(
        f'<a class="portal-card" href="{href}"><span class="portal-title">{label}</span>'
        f'<span class="portal-sub">{sub}</span></a>'
        for href, label, sub in links
    )
    body = f"""
    <div class="container">
      <header class="page-header">
        <div class="page-header-body">
          <div class="page-title-row">
            <div><span class="section-kicker">404 · Not Found</span>
              <h1 class="page-title">这个页面不存在</h1>
              <p class="page-desc">地址可能已变更或没有这个页面。可以从下面几个入口继续。</p></div>
          </div>
        </div>
      </header>
      <div class="portal-grid">{cards}</div>
    </div>
    """
    return render_shell(
        title="页面不存在", page_id="404", active_nav="",
        body_html=body, root_prefix=base,
    )


def build_search_index_bundle(
    *,
    tiers_payload: Dict[str, Any],
    all_chars: List[Dict[str, Any]],
    char_doc_sections: List[Dict[str, str]],
    rules_sections: List[Dict[str, str]],
    materials_sections: List[Dict[str, str]],
) -> str:
    index_entries: List[Dict[str, str]] = []
    tiers = tiers_payload["tiers"]
    tier_by_slug = {t["slug"]: t for t in tiers}

    for t in tiers:
        order_tag = "待定" if t.get("unranked") else f"#{t['order']:02d}"
        index_entries.append(
            {
                "type": "tier",
                "code": f"⊙{t['code']} {t['code']}",
                "title": f"⊙{t['code']} · {t['name']}（{order_tag}）",
                "badge": f"量级 {order_tag}",
                "pinyin": f"{t.get('code_pinyin', '')} {t.get('full_pinyin', '')}",
                "text": f"能量/数学刻度：{t['energy']} ｜ 覆盖尺度：{t['scale']} ｜ 模型：{t['model']} ｜ {t.get('notes', '')}",
                "url": f"tier/{t['slug']}.html",
            }
        )

    for c in all_chars:
        t = tier_by_slug.get(c.get("tier_slug", ""))
        t_code = t["code"] if t else "待定"
        t_name = t["name"] if t else "待定"
        dims_str = " ".join(f"{k}:{v}" for k, v in (c.get("dims") or {}).items())
        index_entries.append(
            {
                "type": "char",
                "code": f"{c.get('initial', '')} ⊙{t_code} {c.get('alias', '')}",
                "title": f"{c['name']}（{c.get('series', '未知出处')}）",
                "badge": f"角色 · ⊙{t_code} {t_name}",
                "pinyin": c.get("pinyin", ""),
                "text": f"{c.get('summary', '')} ｜ {c.get('full_writing', '')} ｜ {dims_str}",
                "url": f"character/{c['slug']}.html",
            }
        )

    index_entries.extend(char_doc_sections)

    for sec in rules_sections:
        clean_txt = re.sub(r"\s+", " ", sec["text"]).strip()
        index_entries.append(
            {
                "type": "rules",
                "code": "",
                "title": f"衡天第六版 · {sec['title']}",
                "badge": "衡天第六版",
                "pinyin": "",
                "text": clean_txt,
                "url": f"rules.html#{sec['id']}",
            }
        )

    for sec in materials_sections:
        clean_txt = re.sub(r"\s+", " ", sec["text"]).strip()
        index_entries.append(
            {
                "type": "materials",
                "code": "",
                "title": f"材质库 · {sec['title']}",
                "badge": "材质能量库",
                "pinyin": "",
                "text": clean_txt,
                "url": f"materials.html#{sec['id']}",
            }
        )

    client_data = {
        "groups": tiers_payload["groups"],
        "tiers": tiers_payload["tiers"],
        "allCharacters": all_chars,
    }

    return (
        "/* Auto-generated by build_site.py v9.1 — DO NOT EDIT MANUALLY */\n"
        f"window.__POWERWIKI_DATA__ = {json.dumps(client_data, ensure_ascii=False, separators=(',', ':'))};\n"
        f"window.__POWERWIKI_INDEX__ = {json.dumps(index_entries, ensure_ascii=False, separators=(',', ':'))};\n"
    )


def enrich_character_media_dimensions(all_chars: List[Dict[str, Any]]) -> None:
    for c in all_chars:
        img_rel = c.get("image_url") or ""
        if img_rel and not re.match(r"^(https?:)?//", img_rel):
            dims = get_image_dimensions((ROOT / img_rel.lstrip("./")).resolve())
            if dims:
                c["image_w"], c["image_h"] = dims[0], dims[1]
                c["image_shape"] = classify_image_shape(dims[0], dims[1])
        port_rel = c.get("portrait_url") or img_rel
        if port_rel and not re.match(r"^(https?:)?//", port_rel):
            p_dims = get_image_dimensions((ROOT / port_rel.lstrip("./")).resolve())
            if p_dims:
                c["portrait_w"], c["portrait_h"] = p_dims[0], p_dims[1]
                c["portrait_shape"] = classify_image_shape(p_dims[0], p_dims[1])


def build_yutu_default_from_moonfile() -> None:
    """御兔默认页 = 「月牍」整页设计（用户 2026-11-19 决定）。

    背景：默认页的字符立绘淡入（.fade-on-load）反复被反馈"频闪"，逐帧定位到
    opacity 0→0.36 的 300ms 爬升；而「月牍」是 React 整页、无此淡入，且自带
    明暗开关（读写 localStorage 的 yt-theme）。用户要求把月牍直接设为默认页、
    切换器里不再列皮肤、补一条主站导航、明暗与主站双向桥接。

    做法（不侵入 React 渲染树、不改定级数据）：
      - 读 skins/_source/moonfile.html 作为底（源自身资源全内联，无 ../../ 路径）。
      - head 注入：PWA 基础标签（manifest / 图标，用 ../ 相对）+ 明暗桥接脚本：
          * 首帧：yt-theme 未设时沿用主站 pw_theme_v2，保证跨页主题一致；
          * 月牍内切换（data-theme 变化）→ 写回 pw_theme_v2；
          * 其他页切主题（storage 事件）→ 同步进月牍 data-theme。
      - body 注入：自包含导航浮层（5 个主站栏目 + 检索入口），用月牍自身色变量
        （--bg/--ink/--line 等），明暗自动跟随；固定顶栏、不遮挡卷宗正文。
      - 切换器（edition dock）：2026-11-20 接入「霜毫擘窠」后，御兔 section 已有
        「默认(月牍) + 霜毫擘窠」两套，默认页必须能切到真皮肤，否则成单向门
        （违反 SOP #7/#13）。dock 由 edition_launcher_html 数据驱动生成，右下角
        圆点印章，不侵入 React 树、不遮挡正文、与顶部 nav 不冲突。
    写入 character/yutu.html，覆盖标准页；skins/_source/moonfile.html 作为默认页源保留。
    """
    src = ROOT / "skins/_source/moonfile.html"
    if not src.exists():
        raise RuntimeError("[FATAL] moonfile 源缺失：御兔默认页已从源头不写标准页，无法升格，构建中止")
        return
    doc = src.read_text(encoding="utf-8", errors="replace")

    # —— head：PWA 标签 + 明暗桥接 ——
    pwa_and_bridge = '''  <link rel="manifest" href="../manifest.webmanifest">
  <link rel="apple-touch-icon" sizes="180x180" href="../static/img/icons/apple-touch-icon.png">
  <link rel="icon" type="image/png" sizes="32x32" href="../static/img/icons/favicon-32.png">
  <script>
  (function () {
    var YT = 'yt-theme', PW = 'pw_theme_v2';
    function valid(t) { return t === 'light' || t === 'dark'; }
    // 首帧：月牍未单独设过主题时，沿用主站主题，跨页一致。
    try {
      if (!valid(localStorage.getItem(YT)) && valid(localStorage.getItem(PW))) {
        localStorage.setItem(YT, localStorage.getItem(PW));
      }
    } catch (e) {}
    // 月牍内切换主题（React 改 data-theme）→ 写回主站，其他页跟随。
    var root = document.documentElement;
    new MutationObserver(function () {
      var t = root.getAttribute('data-theme');
      if (valid(t)) { try { localStorage.setItem(PW, t); localStorage.setItem(YT, t); } catch (e) {} }
    }).observe(root, { attributes: true, attributeFilter: ['data-theme'] });
    // 其他标签页切主题 → 同步进月牍（storage 事件不含本页）。
    window.addEventListener('storage', function (e) {
      if (e.key === PW && valid(e.newValue)) {
        try { localStorage.setItem(YT, e.newValue); } catch (err) {}
        root.setAttribute('data-theme', e.newValue);
      }
    });
  })();
  </script>
'''
    # 桥接的"首帧同步 yt-theme"必须早于月牍自己的主题脚本（它在 head 前部读
    # yt-theme 并按系统偏好兜底），否则月牍先按系统写好 yt 再被我们跳过同步。
    # 故注入到 <head> 紧后面，而非 </head> 前。
    hm = re.search(r"<head[^>]*>", doc, re.I)
    if hm:
        doc = doc[: hm.end()] + "\n" + pwa_and_bridge + doc[hm.end() :]
    else:
        doc = pwa_and_bridge + doc

    # —— body：与主站一致的主导航（图标+文字）+ 主题切换按钮 ——
    # 用户反馈：旧版移动端只剩一个孤零零圆圈、纯文字无图标、且没有主题切换入口。
    # 这里重做成与主站 .main-nav 同一套视觉语言（SVG 图标 + 文字），并在右侧
    # 放一个真正的主题按钮：点击改 data-theme，同时双向写 pw_theme_v2/yt-theme。
    nav = '''  <nav class="pw-moon-nav" aria-label="主导航">
    <a class="pw-moon-brand" href="../index.html" title="衡天 PowerWiki 首页">
      <svg class="pw-moon-logo" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 3.2v2.4M12 18.4v2.4M3.2 12h2.4M18.4 12h2.4"/><circle cx="12" cy="12" r="2.6"/></svg>
      <span>衡天 PowerWiki</span>
    </a>
    <div class="pw-moon-links">
      <a href="../index.html"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="m4 11.5 8-7.5 8 7.5"/><path d="M6.5 10v9h11v-9"/></svg><span>首页</span></a>
      <a href="../tiers.html"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="2.8"/><ellipse cx="12" cy="12" rx="10" ry="4.6" transform="rotate(-32 12 12)"/></svg><span>量级</span></a>
      <a href="../characters.html" aria-current="page"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="8" r="3.2"/><path d="M5.5 20c.7-4.1 3-6.2 6.5-6.2s5.8 2.1 6.5 6.2"/></svg><span>角色</span></a>
      <a href="../rules.html"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H11v17H6.5A2.5 2.5 0 0 0 4 22.5Z"/><path d="M20 5.5A2.5 2.5 0 0 0 17.5 3H13v17h4.5a2.5 2.5 0 0 1 2.5 2.5Z"/></svg><span>规则</span></a>
      <a href="../materials.html"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="m12 3 8 4.5-8 4.5-8-4.5Z"/><path d="m4 12 8 4.5 8-4.5M4 16.5 12 21l8-4.5"/></svg><span>材质</span></a>
      <a href="../search.html"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="10.8" cy="10.8" r="6.3"/><path d="m15.5 15.5 4.2 4.2"/></svg><span>检索</span></a>
    </div>
    <button type="button" class="pw-moon-theme" id="pw-moon-theme" aria-label="切换明暗主题" title="切换明暗主题">
      <svg class="pmt-sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><circle cx="12" cy="12" r="4.2"/><path d="M12 2.6v2.2M12 19.2v2.2M2.6 12h2.2M19.2 12h2.2M5.3 5.3l1.6 1.6M17.1 17.1l1.6 1.6M18.7 5.3l-1.6 1.6M6.9 17.1l-1.6 1.6"/></svg>
      <svg class="pmt-moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M20 14.5A8.3 8.3 0 0 1 9.5 4a8.4 8.4 0 1 0 10.5 10.5Z"/></svg>
    </button>
  </nav>
  <style>
    .pw-moon-nav{position:fixed;inset:0 0 auto 0;z-index:9999;display:flex;align-items:center;gap:10px;
      padding:8px clamp(12px,3vw,32px);box-sizing:border-box;
      background:color-mix(in oklab,var(--bg) 86%,transparent);
      -webkit-backdrop-filter:blur(14px);backdrop-filter:blur(14px);
      border-bottom:1px solid var(--line2);font-family:inherit;}
    .pw-moon-brand{display:inline-flex;align-items:center;gap:7px;color:var(--ink);text-decoration:none;white-space:nowrap;font-weight:700;font-size:14px;letter-spacing:.02em;}
    .pw-moon-logo{width:20px;height:20px;color:var(--moon);flex:none;}
    .pw-moon-links{display:flex;align-items:center;gap:2px;margin-left:auto;overflow-x:auto;scrollbar-width:none;}
    .pw-moon-links::-webkit-scrollbar{display:none;}
    .pw-moon-links a{display:inline-flex;align-items:center;gap:5px;color:var(--ink2);text-decoration:none;font-size:13px;padding:6px 9px;border-radius:8px;white-space:nowrap;transition:background .18s,color .18s;}
    .pw-moon-links a svg{width:16px;height:16px;flex:none;}
    .pw-moon-links a:hover{background:var(--panel2);color:var(--ink);}
    .pw-moon-links a[aria-current="page"]{color:var(--ink);background:var(--panel2);font-weight:600;}
    .pw-moon-theme{flex:none;display:inline-grid;place-items:center;width:34px;height:34px;padding:0;border-radius:9px;border:1px solid var(--line2);background:var(--panel2);color:var(--ink);cursor:pointer;transition:background .18s;}
    .pw-moon-theme:hover{background:var(--line2);}
    .pw-moon-theme svg{width:18px;height:18px;}
    html[data-theme="light"] .pw-moon-theme .pmt-moon,
    html[data-theme="dark"] .pw-moon-theme .pmt-sun{display:none;}
    /* 月牍自带 fixed top-0 的 HEADER（印章/标题/目录/主题按钮）与本导航重叠，
       其半透明底会透出印章变成"半截方块"。主题切换已由本导航按钮转发给原生
       toggle，故整条 HEADER 隐藏；抽屉遮罩一并隐藏，避免盖住正文。 */
    body > div > .relative.min-h-screen > header.fixed,
    header.fixed.inset-x-0.top-0{display:none !important;}
    /* 手机端改为两行：第一行品牌 + 主题按钮，第二行 6 个栏目「图标 + 文字」
       等分铺满。旧版为省宽度隐藏了除当前页外全部文字（只剩「角色」二字 +
       5 个裸图标），用户反馈「导航栏显示不完整」，故不再隐藏任何 span。 */
    @media (max-width:640px){
      .pw-moon-nav{flex-wrap:wrap;align-content:center;row-gap:2px;gap:0 6px;
        padding:4px 8px;min-height:66px;}
      .pw-moon-brand{flex:1 1 auto;font-size:12px;}
      .pw-moon-logo{width:16px;height:16px;}
      .pw-moon-theme{order:2;width:28px;height:28px;margin-left:0;}
      .pw-moon-theme svg{width:16px;height:16px;}
      .pw-moon-links{order:3;flex:0 0 100%;margin-left:0;gap:0;overflow:visible;}
      .pw-moon-links a{flex:1 1 0;justify-content:center;min-width:0;
        padding:3px 0;font-size:11px;gap:2px;}
      .pw-moon-links a svg{width:14px;height:14px;}
      /* 首屏滚动提示 absolute bottom-5 在窄屏会和两张量级卡片(bottom≈768)重叠 5px，
         "Scroll" 上沿被卡片压成半截字；手机端卡片已占满首屏底部，提示多余，直接收起。 */
      a[aria-label="向下阅读"]{display:none!important;}
    }
    @media print{.pw-moon-nav{display:none;}}
  </style>
  <script>
  (function () {
    var btn = document.getElementById('pw-moon-theme');
    if (!btn) return;
    var root = document.documentElement;
    function label() {
      var t = root.getAttribute('data-theme');
      var s = t === 'dark' ? '切换到亮色主题' : '切换到暗色主题';
      btn.setAttribute('aria-label', s);
      btn.setAttribute('title', s);
    }
    btn.addEventListener('click', function () {
      // 月牍主题由 React state 受控（zO hook 的 toggle + useEffect），直接改
      // data-theme 只动 DOM、不动 React state，正文不会跟着变且会被重渲染改回。
      // 因此优先点击月牍自带的主题按钮，走它自己的 toggle 完整驱动 state→DOM→
      // CSS 变量；head 桥接的 MutationObserver 再把 data-theme 写回 pw_theme_v2。
      var native = document.querySelector('button[aria-label="切换到亮色"]')
                || document.querySelector('button[aria-label="切换到暗色"]');
      if (native) {
        try { native.click(); return; } catch (e) {}
      }
      // 兜底：找不到原生按钮时直接改属性并写两个 key。
      var next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
      root.setAttribute('data-theme', next);
      try { localStorage.setItem('yt-theme', next); localStorage.setItem('pw_theme_v2', next); } catch (e) {}
      label();
    });
    label();
    new MutationObserver(label).observe(root, { attributes: true, attributeFilter: ['data-theme'] });
  })();
  </script>
'''
    # —— body：切换器（edition dock）——
    # 御兔 section 现有「默认(月牍) + 霜毫擘窠」两套，注入 dock 让默认页能切到
    # 真皮肤。current_id="default" 把月牍标为当前；page_dir="character" 让链接
    # 相对正确（../static/...、../skins/...）。仅 dock 三件套，不注入 app.css/
    # chrome.js/pwa.js，避免污染 React 整页应用。
    dock = (
        f'<link rel="stylesheet" href="{_rel_from("character", "static/css/editions.css")}">\n'
        + edition_launcher_html(
            "character", "character-yutu", "default",
            current_label=DEFAULT_ALIAS["character-yutu"],
        )
        + f'\n<script src="{_rel_from("character", "static/js/editions.js")}" defer></script>\n'
    )
    h2, sep2, t2 = doc.rpartition("</body>")
    doc = h2 + "\n" + nav + dock + sep2 + t2 if sep2 else doc + nav + dock

    (CHAR_OUT_DIR / "yutu.html").write_text(doc, encoding="utf-8")
    print("[yutu] default page = 「月牍」整页 (nav + theme bridge + edition dock)")


def build_xuqing_default_from_qingchuan() -> None:
    """许青默认角色页 = 「青川卷帙」整页（2026-11-21 定，仿御兔「月牍」）。

    许青原本只有 1 套皮肤。既然这套就是默认页，它就不再是可切换皮肤：
      - editions.json 已移除 xuqing-qingchuan 条目（与 moonfile 同）；
      - 不再生成 skins/xuqing-qingchuan/ 产物，只留 skins/_source/ 源文件
        作为默认页底；页面也不挂 edition dock / 切换器；
      - 只补主站接入层：主站导航 + 一个「← 角色档案」返回入口 + 明暗桥接。

    源文件是 React 整页、资源全内联、自带 viewport-fit=cover 与 day/night
    主题，无 .fade-on-load（从根上没有频闪）；定级正文是主站 md 的完整副本。
    定级正文、98 档数值、tiers.json、grading_baseline.json 全不动。
    """
    src = ROOT / "skins/_source/xuqing-qingchuan.html"
    if not src.exists():
        raise RuntimeError("[FATAL] qingchuan 源缺失：许青默认页无法升格，构建中止")
        return
    doc = src.read_text(encoding="utf-8", errors="replace")

    # 标记成非主站皮肤页：万一以后误注入 theme.js / chrome.js，它们会按
    # light/dark 改写 data-theme，与皮肤自身的 day/night 打架。
    doc = doc.replace("<html", '<html data-pw-edition="xuqing-qingchuan"', 1)

    # —— head 最前：PWA + 状态栏 + 明暗桥接 ——
    # 必须早于皮肤自己的首帧脚本（它读 hengtian-reader-v1 决定 data-theme）。
    head_inject = '''  <meta name="apple-mobile-web-app-status-bar-style" content="default">
  <link rel="manifest" href="../manifest.webmanifest">
  <link rel="apple-touch-icon" sizes="180x180" href="../static/img/icons/apple-touch-icon.png">
  <link rel="icon" type="image/png" sizes="32x32" href="../static/img/icons/favicon-32.png">
  <script>
  (function () {
    var PW = 'pw_theme_v2', HT = 'hengtian-reader-v1';
    function valid(t) { return t === 'light' || t === 'dark'; }
    function toHT(t) { return t === 'dark' ? 'night' : 'day'; }
    function toPW(t) { return t === 'night' ? 'dark' : 'light'; }
    function pref() { try { return JSON.parse(localStorage.getItem(HT) || '{}') || {}; } catch (e) { return {}; } }
    function setHT(t) { var p = pref(); p.theme = t; try { localStorage.setItem(HT, JSON.stringify(p)); } catch (e) {} }
    // 首帧：读者偏好没设过主题时，沿用主站明暗，保证跨页一致。
    try {
      var p = pref(), pw = localStorage.getItem(PW);
      if (!p.theme && valid(pw)) setHT(toHT(pw));
    } catch (e) {}
    var root = document.documentElement;
    // 页内切换（React 改 data-theme）→ 写回主站，保证原生昼/夜卷切换跨页同步。
    new MutationObserver(function () {
      var t = root.getAttribute('data-theme');
      if (t !== 'day' && t !== 'night') return;
      try { localStorage.setItem(PW, toPW(t)); } catch (e) {}
    }).observe(root, { attributes: true, attributeFilter: ['data-theme'] });
    // 其他标签页切主题 → 转发给原生昼/夜卷按钮（React 受控，不能直接改属性）。
    window.addEventListener('storage', function (e) {
      if (e.key !== PW || !valid(e.newValue)) return;
      var want = toHT(e.newValue);
      if (root.getAttribute('data-theme') === want) return;
      var label = want === 'night' ? '切换至夜卷暗色主题' : '切换至昼卷亮色主题';
      var b = document.querySelector('button[aria-label="' + label + '"]');
      if (b) { b.click(); }
      else { setHT(want); root.setAttribute('data-theme', want); }
    });
  })();
  </script>
'''
    hm = re.search(r"<head[^>]*>", doc, re.I)
    if hm:
        doc = doc[: hm.end()] + "\n" + head_inject + doc[hm.end():]
    else:
        doc = head_inject + doc

    # —— body：主站导航（含「← 角色档案」返回入口）+ 主题按钮 ——
    # 保留皮肤自带的 masthead（品牌 / 目录 / 昼夜 / 字号），浮层在它上方。
    nav = '''  <nav class="pw-skin-nav" aria-label="主导航">
    <a class="pw-skin-back" href="../characters.html" title="返回角色档案" aria-label="返回角色档案">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M19 12H5m0 0 6-6m-6 6 6 6"/></svg>
      <span>角色档案</span>
    </a>
    <a class="pw-skin-brand" href="../index.html" title="衡天 PowerWiki 首页">
      <svg class="pw-skin-logo" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 3.2v2.4M12 18.4v2.4M3.2 12h2.4M18.4 12h2.4"/><circle cx="12" cy="12" r="2.6"/></svg>
      <span>衡天 PowerWiki</span>
    </a>
    <div class="pw-skin-links">
      <a href="../index.html"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="m4 11.5 8-7.5 8 7.5"/><path d="M6.5 10v9h11v-9"/></svg><span>首页</span></a>
      <a href="../tiers.html"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="2.8"/><ellipse cx="12" cy="12" rx="10" ry="4.6" transform="rotate(-32 12 12)"/></svg><span>量级</span></a>
      <a href="../characters.html" aria-current="page"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="8" r="3.2"/><path d="M5.5 20c.7-4.1 3-6.2 6.5-6.2s5.8 2.1 6.5 6.2"/></svg><span>角色</span></a>
      <a href="../rules.html"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H11v17H6.5A2.5 2.5 0 0 0 4 22.5Z"/><path d="M20 5.5A2.5 2.5 0 0 0 17.5 3H13v17h4.5a2.5 2.5 0 0 1 2.5 2.5Z"/></svg><span>规则</span></a>
      <a href="../materials.html"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="m12 3 8 4.5-8 4.5-8-4.5Z"/><path d="m4 12 8 4.5 8-4.5M4 16.5 12 21l8-4.5"/></svg><span>材质</span></a>
      <a href="../search.html"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="10.8" cy="10.8" r="6.3"/><path d="m15.5 15.5 4.2 4.2"/></svg><span>检索</span></a>
    </div>
  </nav>
  <style data-pw-skin-nav>
    :root{--pw-nav-h:44px}
    /* 手机端两行导航（品牌/返回 + 6 栏目），高度 66px；masthead 与移动端
       目录条的 sticky top 都由本变量派生，无需逐条改。 */
    @media(max-width:640px){:root{--pw-nav-h:66px}}
    body{padding-top:calc(var(--pw-nav-h) + env(safe-area-inset-top,0px))!important}
    /* 本导航已占据顶部安全区；皮肤 masthead 自带的 padding-top:env(safe-area-inset-top)
       会把「衡天文库」内容再往下推一个刘海高度，与导航之间留出大块空白。
       注入导航后取消这段重复 padding，高度回到不含安全区的 --header-height，
       使原生顶栏紧贴导航下方。top 用实测变量做首帧兜底，加载后由 align() 内联覆盖。 */
    .masthead{top:var(--pw-nav-real,calc(var(--pw-nav-h) + env(safe-area-inset-top,0px)));
      padding-top:0!important;height:auto!important;min-height:var(--header-height,64px)!important;box-sizing:border-box!important}
    .mobile-contents-bar{top:calc(var(--pw-nav-real,var(--pw-nav-h)) + var(--pw-mast-real,var(--header-height,64px)))}
    .pw-skin-nav{position:fixed;inset:0 0 auto 0;z-index:9999;display:flex;align-items:center;gap:10px;
      height:calc(var(--pw-nav-h) + env(safe-area-inset-top,0px));
      padding:0 clamp(10px,3vw,28px);padding-top:env(safe-area-inset-top,0px);box-sizing:border-box;
      background:var(--header);border-bottom:1px solid var(--line);
      color:var(--ink);font-family:var(--sans);}
    .pw-skin-back{display:inline-flex;align-items:center;gap:5px;color:var(--ink);text-decoration:none;
      white-space:nowrap;font-size:13px;font-weight:600;padding:6px 10px;border-radius:8px;
      border:1px solid var(--line);background:var(--wash);}
    .pw-skin-back svg{width:15px;height:15px;flex:none;}
    .pw-skin-back:hover{background:var(--active);}
    .pw-skin-brand{display:inline-flex;align-items:center;gap:7px;color:var(--ink);text-decoration:none;white-space:nowrap;font-weight:700;font-size:14px;letter-spacing:.02em;}
    .pw-skin-logo{width:20px;height:20px;color:var(--gold);flex:none;}
    .pw-skin-links{display:flex;align-items:center;gap:2px;margin-left:auto;overflow-x:auto;scrollbar-width:none;}
    .pw-skin-links::-webkit-scrollbar{display:none;}
    .pw-skin-links a{display:inline-flex;align-items:center;gap:5px;color:var(--muted);text-decoration:none;font-size:13px;padding:6px 9px;border-radius:8px;white-space:nowrap;transition:background .18s,color .18s;}
    .pw-skin-links a svg{width:16px;height:16px;flex:none;}
    .pw-skin-links a:hover{background:var(--active);color:var(--ink);}
    .pw-skin-links a[aria-current="page"]{color:var(--ink);background:var(--active);font-weight:600;}
    .skip-link{z-index:10000!important}
    /* 手机端两行导航：第一行「← 角色档案」，第二行 6 个栏目等分铺满。
       明暗切换只保留页面顶栏原生的「昼卷/夜卷」，不在导航里重复放按钮。 */
    @media(max-width:640px){
      .pw-skin-nav{flex-wrap:wrap;align-content:center;row-gap:2px;gap:0 6px;padding-inline:8px;}
      .pw-skin-brand{display:none;}
      .pw-skin-back{order:0;flex:0 0 auto;padding:5px 7px;font-size:11.5px;gap:3px;}
      .pw-skin-back svg{width:14px;height:14px;}
      .pw-skin-links{order:3;flex:0 0 100%;margin-left:0;gap:0;min-width:0;overflow:visible;}
      .pw-skin-links a{flex:1 1 0;justify-content:center;min-width:0;
        padding:3px 0;font-size:11px;gap:2px;}
      .pw-skin-links a svg{width:14px;height:14px;}
    }
    /* pw-v79: iOS Safari 的 env(safe-area-inset-top) + sticky 计算与 Chromium
       不一致，静态 calc 会让第二/第三层顶栏压住正文。加载后实测三层高度，
       写入 --pw-nav-real，供 masthead / 目录条 / 正文锚点统一对齐。 */
    @media print{.pw-skin-nav{display:none;}body{padding-top:0!important}}
  </style>
  <script>
  (function(){
    function align(){
      var nav=document.querySelector('.pw-skin-nav');
      if(!nav) return;
      var navH=Math.round(nav.getBoundingClientRect().height);
      var mast=document.querySelector('header.masthead');
      var mastH=mast?Math.round(mast.getBoundingClientRect().height):0;
      var bar=document.querySelector('.mobile-contents-bar');
      var barH=bar?Math.round(bar.getBoundingClientRect().height):0;
      var root=document.documentElement;
      root.style.setProperty('--pw-nav-real',navH+'px');
      root.style.setProperty('--pw-mast-real',mastH+'px');
      root.style.setProperty('--pw-bar-real',barH+'px');
      if(mast) mast.style.top=navH+'px';
      if(bar) bar.style.top=(navH+mastH)+'px';
      document.querySelectorAll('.reading-section,.chapter,.section-heading,[id]').forEach(function(e){
        try{ e.style.scrollMarginTop=(navH+mastH+barH+14)+'px'; }catch(_){}
      });
    }
    if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',align);
    else align();
    addEventListener('load',align); addEventListener('resize',align);
  })();
  </script>
  <style>
    body{padding-top:var(--pw-nav-real,66px)!important}
  </style>
'''
    # 不挂 edition dock：许青已无可切换皮肤，切换器不该出现（用户 2026-11-21）。
    h2, sep2, t2 = doc.rpartition("</body>")
    doc = h2 + "\n" + nav + sep2 + t2 if sep2 else doc + nav

    (CHAR_OUT_DIR / "xuqing.html").write_text(doc, encoding="utf-8")
    print("[xuqing] default page = 「青川卷帙」整页 (nav + 返回角色档案 + theme bridge, 无切换器)")


def build_sunwukong_default_from_lingxiao() -> None:
    """孙悟空默认角色页 = 「大圣凌霄」整页（2026-11-25 用户指定）。

    与许青「青川卷帙」同一模式，唯一差别：孙悟空还剩「灵台夜狩」
    （sunwukong-lingtai）可切，所以默认页**必须保留 edition dock**，否则
    默认页成单向门，切不回另一套（违反 SOP #7 / #13）。

    - editions.json 已移除 sunwukong-lingxiao 条目、并加入 promoted_defaults；
    - 不再生成 skins/sunwukong-lingxiao/ 产物，只留 skins/_source/ 源文件；
    - character/sunwukong.html = 源整页 + 主站导航 + 返回角色档案 + 明暗桥接 + dock。

    源是 React 整页（4.3 MB，16 张图与 4 个字体全部 base64 内联，删产物目录
    不影响图片）；主题写 localStorage 的 wk-theme（light/dark），字号 wk-size；
    顶栏 .topbar 为 fixed top:0、高 62，所以注入导航后必须把它整体下移导航高度，
    否则两层顶栏叠在一起。定级正文、tiers.json、grading_baseline.json 全不动。
    """
    src = ROOT / "skins/_source/sunwukong-lingxiao.html"
    if not src.exists():
        raise RuntimeError("[FATAL] lingxiao 源缺失：孙悟空默认页无法升格，构建中止")
        return
    doc = src.read_text(encoding="utf-8", errors="replace")

    # 标记成非主站皮肤页：防止以后误注入 theme.js / chrome.js 改写 data-theme。
    doc = doc.replace("<html", '<html data-pw-edition="sunwukong-lingxiao"', 1)

    # —— head 最前：PWA + 明暗桥接（wk-theme ↔ pw_theme_v2，两侧值同为 light/dark）——
    head_inject = '''  <meta name="apple-mobile-web-app-status-bar-style" content="default">
  <link rel="manifest" href="../manifest.webmanifest">
  <link rel="apple-touch-icon" sizes="180x180" href="../static/img/icons/apple-touch-icon.png">
  <link rel="icon" type="image/png" sizes="32x32" href="../static/img/icons/favicon-32.png">
  <script>
  (function () {
    var WK = 'wk-theme', PW = 'pw_theme_v2';
    function valid(t) { return t === 'light' || t === 'dark'; }
    // 首帧：大圣凌霄没单独设过主题时，沿用主站明暗，跨页一致。
    try {
      if (!valid(localStorage.getItem(WK)) && valid(localStorage.getItem(PW))) {
        localStorage.setItem(WK, localStorage.getItem(PW));
      }
    } catch (e) {}
    var root = document.documentElement;
    // 页内切换（React 改 data-theme）→ 写回主站。
    new MutationObserver(function () {
      var t = root.getAttribute('data-theme');
      if (valid(t)) { try { localStorage.setItem(PW, t); localStorage.setItem(WK, t); } catch (e) {} }
    }).observe(root, { attributes: true, attributeFilter: ['data-theme'] });
    // 其他标签页切主题 → 同步进本页（storage 事件不含本页）。
    window.addEventListener('storage', function (e) {
      if (e.key !== PW || !valid(e.newValue)) return;
      try { localStorage.setItem(WK, e.newValue); } catch (err) {}
      if (root.getAttribute('data-theme') !== e.newValue) root.setAttribute('data-theme', e.newValue);
    });
  })();
  </script>
'''
    hm = re.search(r"<head[^>]*>", doc, re.I)
    if hm:
        doc = doc[: hm.end()] + "\n" + head_inject + doc[hm.end():]
    else:
        doc = head_inject + doc

    # —— body：主站导航（含「← 角色档案」）+ 顶栏下移对齐 + 切换器 ——
    # 配色全走皮肤自己的变量（--bg / --ink / --line / --chip-bg），明暗自动跟随；
    # 字号与 UI 字体也用皮肤的 --font-sans，和它原生「目录」条同一套语言。
    nav = '''  <nav class="pw-skin-nav" aria-label="主导航">
    <a class="pw-skin-back" href="../characters.html" title="返回角色档案" aria-label="返回角色档案">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M19 12H5m0 0 6-6m-6 6 6 6"/></svg>
      <span>角色档案</span>
    </a>
    <a class="pw-skin-brand" href="../index.html" title="衡天 PowerWiki 首页">
      <svg class="pw-skin-logo" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 3.2v2.4M12 18.4v2.4M3.2 12h2.4M18.4 12h2.4"/><circle cx="12" cy="12" r="2.6"/></svg>
      <span>衡天 PowerWiki</span>
    </a>
    <div class="pw-skin-links">
      <a href="../index.html"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="m4 11.5 8-7.5 8 7.5"/><path d="M6.5 10v9h11v-9"/></svg><span>首页</span></a>
      <a href="../tiers.html"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="2.8"/><ellipse cx="12" cy="12" rx="10" ry="4.6" transform="rotate(-32 12 12)"/></svg><span>量级</span></a>
      <a href="../characters.html" aria-current="page"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="8" r="3.2"/><path d="M5.5 20c.7-4.1 3-6.2 6.5-6.2s5.8 2.1 6.5 6.2"/></svg><span>角色</span></a>
      <a href="../rules.html"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H11v17H6.5A2.5 2.5 0 0 0 4 22.5Z"/><path d="M20 5.5A2.5 2.5 0 0 0 17.5 3H13v17h4.5a2.5 2.5 0 0 1 2.5 2.5Z"/></svg><span>规则</span></a>
      <a href="../materials.html"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="m12 3 8 4.5-8 4.5-8-4.5Z"/><path d="m4 12 8 4.5 8-4.5M4 16.5 12 21l8-4.5"/></svg><span>材质</span></a>
      <a href="../search.html"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="10.8" cy="10.8" r="6.3"/><path d="m15.5 15.5 4.2 4.2"/></svg><span>检索</span></a>
    </div>
  </nav>
  <style data-pw-skin-nav>
    :root{--pw-nav-h:44px}
    /* 手机端两行：第一行「← 角色档案」，第二行 6 栏目等分。 */
    @media(max-width:640px){:root{--pw-nav-h:66px}}
    .pw-skin-nav{position:fixed;inset:0 0 auto 0;z-index:9999;display:flex;align-items:center;gap:10px;
      height:calc(var(--pw-nav-h) + env(safe-area-inset-top,0px));
      padding:0 clamp(10px,3vw,22px);padding-top:env(safe-area-inset-top,0px);box-sizing:border-box;
      background:var(--bg,#f7f1e3);
      background:color-mix(in oklab,var(--bg,#f7f1e3) 92%,transparent);
      -webkit-backdrop-filter:blur(12px);backdrop-filter:blur(12px);
      border-bottom:1px solid var(--line,rgba(120,90,40,.22));
      color:var(--ink,#2a2116);font-family:var(--font-sans,system-ui);}
    .pw-skin-back{display:inline-flex;align-items:center;gap:5px;color:var(--ink,#2a2116);text-decoration:none;
      white-space:nowrap;font-size:13px;font-weight:600;padding:6px 10px;border-radius:8px;
      border:1px solid var(--line,rgba(120,90,40,.22));background:var(--chip-bg,rgba(120,90,40,.05));}
    .pw-skin-back svg{width:15px;height:15px;flex:none;}
    .pw-skin-back:hover{background:var(--line,rgba(120,90,40,.12));}
    .pw-skin-brand{display:inline-flex;align-items:center;gap:7px;color:var(--ink,#2a2116);text-decoration:none;
      white-space:nowrap;font-weight:700;font-size:14px;letter-spacing:.02em;}
    .pw-skin-logo{width:20px;height:20px;color:var(--a1,#b8873a);flex:none;}
    .pw-skin-links{display:flex;align-items:center;gap:2px;margin-left:auto;overflow-x:auto;scrollbar-width:none;}
    .pw-skin-links::-webkit-scrollbar{display:none;}
    .pw-skin-links a{display:inline-flex;align-items:center;gap:5px;color:var(--ink2,#5c5142);text-decoration:none;
      font-size:13px;padding:6px 9px;border-radius:8px;white-space:nowrap;transition:background .18s,color .18s;}
    .pw-skin-links a svg{width:16px;height:16px;flex:none;}
    .pw-skin-links a:hover{background:var(--chip-bg,rgba(120,90,40,.07));color:var(--ink,#2a2116);}
    .pw-skin-links a[aria-current="page"]{color:var(--ink,#2a2116);background:var(--chip-bg,rgba(120,90,40,.07));font-weight:600;}
    @media(max-width:640px){
      .pw-skin-nav{flex-wrap:wrap;align-content:center;row-gap:2px;gap:0 6px;padding-inline:8px;}
      .pw-skin-brand{display:none;}
      .pw-skin-back{order:0;flex:0 0 auto;padding:5px 7px;font-size:11.5px;gap:3px;}
      .pw-skin-back svg{width:14px;height:14px;}
      .pw-skin-links{order:3;flex:0 0 100%;margin-left:0;gap:0;min-width:0;overflow:visible;}
      .pw-skin-links a{flex:1 1 0;justify-content:center;min-width:0;padding:3px 0;font-size:11px;gap:2px;}
      .pw-skin-links a svg{width:14px;height:14px;}
    }
    @media print{.pw-skin-nav{display:none;}}
  </style>
  <script>
  (function(){
    function align(){
      var nav=document.querySelector('.pw-skin-nav');
      if(!nav) return;
      var navH=Math.round(nav.getBoundingClientRect().height);
      var root=document.documentElement;
      root.style.setProperty('--pw-nav-real', navH+'px');
      // 皮肤自己的顶栏是 fixed top:0，必须整体下移，否则与导航叠成两层。
      var tb=document.querySelector('.topbar');
      if(tb) tb.style.top=navH+'px';
      document.querySelectorAll('section[id],article[id],h1[id],h2[id],h3[id]').forEach(function(e){
        try{ e.style.scrollMarginTop=(navH+90)+'px'; }catch(_){}
      });
    }
    if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',align);
    else align();
    // React 整页在解析完成之后才把 .topbar 挂上来，首轮 align 可能扑空；
    // 定时重试 + 子树观察，谁先看到顶栏谁对齐，随后立刻停手。
    var tries=0, timer=setInterval(function(){
      align();
      if(document.querySelector('.topbar') || ++tries>40) clearInterval(timer);
    },150);
    try{
      new MutationObserver(function(_, ob){
        if(document.querySelector('.topbar')){ align(); ob.disconnect(); }
      }).observe(document.body, {childList:true, subtree:true});
    }catch(_){}
    addEventListener('load',align); addEventListener('resize',align);
  })();
  </script>
'''
    # 孙悟空 section 现有「默认(大圣凌霄) + 灵台夜狩」两套，dock 让默认页能切过去。
    dock = (
        f'<link rel="stylesheet" href="{_rel_from("character", "static/css/editions.css")}">\n'
        + edition_launcher_html(
            "character", "character-sunwukong", "default",
            current_label=DEFAULT_ALIAS["character-sunwukong"],
        )
        + f'\n<script src="{_rel_from("character", "static/js/editions.js")}" defer></script>\n'
    )
    h2, sep2, t2 = doc.rpartition("</body>")
    doc = h2 + "\n" + nav + dock + sep2 + t2 if sep2 else doc + nav + dock

    (CHAR_OUT_DIR / "sunwukong.html").write_text(doc, encoding="utf-8")
    print("[sunwukong] default page = 「大圣凌霄」整页 (nav + 返回角色档案 + theme bridge + edition dock)")


def build_zhigaowangzuo_default_from_yihuan() -> None:
    """至高王座默认角色页 = 「浑天环」整页（2026-11-27 用户指定）。

    与孙悟空「大圣凌霄」同一模式：至高王座还剩「日轮」（zhigaowangzuo-rilun）
    可切，所以默认页**必须保留 edition dock**，否则默认页成单向门（SOP #7 / #13）。

    - editions.json 已移除 zhigaowangzuo-yihuan 条目、并加入 promoted_defaults；
    - 不再生成 skins/zhigaowangzuo-yihuan/ 产物，只留 skins/_source/ 源文件；
    - character/zhigaowangzuo.html = 源整页 + 主站导航 + 返回角色档案
      + 明暗桥接（源用 localStorage 'ht-theme'）+ dock。

    源是 React 整页（约 5 MB，图片与字体全部 base64 内联），顶栏
    header.sticky.top-0 是 sticky、桌面 49px / 手机 86px（两行）。注入导航后
    只把它的 top 下移一个导航高度，几何（height/padding）完全交给源样式 ——
    约定第 29 条：绝不用 !important 的 height 去压源顶栏，否则分割线又会切字。
    定级正文、tiers.json、grading_baseline.json 全不动。
    """
    src = ROOT / "skins/_source/zhigaowangzuo-yihuan.html"
    if not src.exists():
        raise RuntimeError("[FATAL] yihuan 源缺失：至高王座默认页无法升格，构建中止")
        return
    doc = src.read_text(encoding="utf-8", errors="replace")

    doc = doc.replace("<html", '<html data-pw-edition="zhigaowangzuo-yihuan"', 1)

    # —— head 最前：PWA + 明暗桥接（ht-theme ↔ pw_theme_v2，两侧同为 light/dark）——
    # 必须早于源页自己的首帧脚本（它读 ht-theme 决定 data-theme）。
    head_inject = '''  <meta name="apple-mobile-web-app-status-bar-style" content="default">
  <link rel="manifest" href="../manifest.webmanifest">
  <link rel="apple-touch-icon" sizes="180x180" href="../static/img/icons/apple-touch-icon.png">
  <link rel="icon" type="image/png" sizes="32x32" href="../static/img/icons/favicon-32.png">
  <link rel="stylesheet" href="../static/css/clearbar.css">
  <script>
  (function () {
    var HT = 'ht-theme', PW = 'pw_theme_v2';
    function valid(t) { return t === 'light' || t === 'dark'; }
    // 首帧：浑天环没单独设过主题时，沿用主站明暗，跨页一致。
    try {
      if (!valid(localStorage.getItem(HT)) && valid(localStorage.getItem(PW))) {
        localStorage.setItem(HT, localStorage.getItem(PW));
      }
    } catch (e) {}
    var root = document.documentElement;
    // 页内切换（React 改 data-theme）→ 写回主站。
    new MutationObserver(function () {
      var t = root.getAttribute('data-theme');
      if (valid(t)) { try { localStorage.setItem(PW, t); localStorage.setItem(HT, t); } catch (e) {} }
    }).observe(root, { attributes: true, attributeFilter: ['data-theme'] });
    // 其他标签页切主题 → 同步进本页（storage 事件不含本页）。
    window.addEventListener('storage', function (e) {
      if (e.key !== PW || !valid(e.newValue)) return;
      try { localStorage.setItem(HT, e.newValue); } catch (err) {}
      if (root.getAttribute('data-theme') !== e.newValue) root.setAttribute('data-theme', e.newValue);
    });
  })();
  </script>
'''
    hm = re.search(r"<head[^>]*>", doc, re.I)
    if hm:
        doc = doc[: hm.end()] + "\n" + head_inject + doc[hm.end():]
    else:
        doc = head_inject + doc

    # —— body：主站导航 + 顶栏下移 + 切换器 ——
    # 源页是 Tailwind 整页，没有 --bg/--ink 这套站内变量，导航色改由本段
    # 自定义变量给出，并跟随 data-theme 明暗切换（默认 dark，light 覆盖）。
    nav = '''  <nav class="pw-skin-nav" aria-label="主导航">
    <a class="pw-skin-back" href="../characters.html" title="返回角色档案" aria-label="返回角色档案">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M19 12H5m0 0 6-6m-6 6 6 6"/></svg>
      <span>角色档案</span>
    </a>
    <a class="pw-skin-brand" href="../index.html" title="衡天 PowerWiki 首页">
      <svg class="pw-skin-logo" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 3.2v2.4M12 18.4v2.4M3.2 12h2.4M18.4 12h2.4"/><circle cx="12" cy="12" r="2.6"/></svg>
      <span>衡天 PowerWiki</span>
    </a>
    <div class="pw-skin-links">
      <a href="../index.html"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="m4 11.5 8-7.5 8 7.5"/><path d="M6.5 10v9h11v-9"/></svg><span>首页</span></a>
      <a href="../tiers.html"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="2.8"/><ellipse cx="12" cy="12" rx="10" ry="4.6" transform="rotate(-32 12 12)"/></svg><span>量级</span></a>
      <a href="../characters.html" aria-current="page"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="8" r="3.2"/><path d="M5.5 20c.7-4.1 3-6.2 6.5-6.2s5.8 2.1 6.5 6.2"/></svg><span>角色</span></a>
      <a href="../rules.html"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H11v17H6.5A2.5 2.5 0 0 0 4 22.5Z"/><path d="M20 5.5A2.5 2.5 0 0 0 17.5 3H13v17h4.5a2.5 2.5 0 0 1 2.5 2.5Z"/></svg><span>规则</span></a>
      <a href="../materials.html"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="m12 3 8 4.5-8 4.5-8-4.5Z"/><path d="m4 12 8 4.5 8-4.5M4 16.5 12 21l8-4.5"/></svg><span>材质</span></a>
      <a href="../search.html"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="10.8" cy="10.8" r="6.3"/><path d="m15.5 15.5 4.2 4.2"/></svg><span>检索</span></a>
    </div>
  </nav>
  <style data-pw-skin-nav>
    :root{
      --pw-nav-h:44px;
      --pw-nav-bg:#0c0a0d;--pw-nav-ink:#efe6d4;--pw-nav-muted:#b9ad98;
      --pw-nav-line:rgba(230,200,140,.22);--pw-nav-chip:rgba(230,200,140,.09);--pw-nav-gold:#d4a64f;
    }
    html[data-theme="light"]{
      --pw-nav-bg:#f2ebdd;--pw-nav-ink:#2a2116;--pw-nav-muted:#5c5142;
      --pw-nav-line:rgba(90,70,40,.24);--pw-nav-chip:rgba(90,70,40,.07);--pw-nav-gold:#a8792f;
    }
    @media(max-width:640px){:root{--pw-nav-h:66px}}
    body{padding-top:calc(var(--pw-nav-h) + env(safe-area-inset-top,0px))!important}
    /* 只下移 sticky 顶栏的 top；height / padding 一概不碰（约定第 29 条）。
       top 先用变量做首帧兜底，加载后由 align() 内联覆盖为实测值。 */
    header.sticky.top-0{top:var(--pw-nav-real,calc(var(--pw-nav-h) + env(safe-area-inset-top,0px)))!important}
    .pw-skin-nav{position:fixed;inset:0 0 auto 0;z-index:9999;display:flex;align-items:center;gap:10px;
      height:calc(var(--pw-nav-h) + env(safe-area-inset-top,0px));
      padding:0 clamp(10px,3vw,28px);padding-top:env(safe-area-inset-top,0px);box-sizing:border-box;
      background:var(--pw-nav-bg);border-bottom:1px solid var(--pw-nav-line);
      color:var(--pw-nav-ink);font-family:var(--font-sans,system-ui);}
    .pw-skin-back{display:inline-flex;align-items:center;gap:5px;color:var(--pw-nav-ink);text-decoration:none;
      white-space:nowrap;font-size:13px;font-weight:600;padding:6px 10px;border-radius:8px;
      border:1px solid var(--pw-nav-line);background:var(--pw-nav-chip);}
    .pw-skin-back svg{width:15px;height:15px;flex:none;}
    .pw-skin-back:hover{background:var(--pw-nav-line);}
    .pw-skin-brand{display:inline-flex;align-items:center;gap:7px;color:var(--pw-nav-ink);text-decoration:none;white-space:nowrap;font-weight:700;font-size:14px;letter-spacing:.02em;}
    .pw-skin-logo{width:20px;height:20px;color:var(--pw-nav-gold);flex:none;}
    .pw-skin-links{display:flex;align-items:center;gap:2px;margin-left:auto;overflow-x:auto;scrollbar-width:none;}
    .pw-skin-links::-webkit-scrollbar{display:none;}
    .pw-skin-links a{display:inline-flex;align-items:center;gap:5px;color:var(--pw-nav-muted);text-decoration:none;font-size:13px;padding:6px 9px;border-radius:8px;white-space:nowrap;transition:background .18s,color .18s;}
    .pw-skin-links a svg{width:16px;height:16px;flex:none;}
    .pw-skin-links a:hover{background:var(--pw-nav-chip);color:var(--pw-nav-ink);}
    .pw-skin-links a[aria-current="page"]{color:var(--pw-nav-ink);background:var(--pw-nav-chip);font-weight:600;}
    .skip-link{z-index:10000!important}
    @media(max-width:640px){
      .pw-skin-nav{flex-wrap:wrap;align-content:center;row-gap:2px;gap:0 6px;padding-inline:8px;}
      .pw-skin-brand{display:none;}
      .pw-skin-back{order:0;flex:0 0 auto;padding:5px 7px;font-size:11.5px;gap:3px;}
      .pw-skin-back svg{width:14px;height:14px;}
      .pw-skin-links{order:3;flex:0 0 100%;margin-left:0;gap:0;min-width:0;overflow:visible;}
      .pw-skin-links a{flex:1 1 0;justify-content:center;min-width:0;padding:3px 0;font-size:11px;gap:2px;}
      .pw-skin-links a svg{width:14px;height:14px;}
    }
    @media print{.pw-skin-nav{display:none;}body{padding-top:0!important}}
  </style>
  <script>
  (function(){
    function align(){
      var nav=document.querySelector('.pw-skin-nav');
      if(!nav) return;
      var navH=Math.round(nav.getBoundingClientRect().height);
      var mast=document.querySelector('header.sticky.top-0');
      var mastH=mast?Math.round(mast.getBoundingClientRect().height):0;
      var root=document.documentElement;
      root.style.setProperty('--pw-nav-real',navH+'px');
      root.style.setProperty('--pw-mast-real',mastH+'px');
      if(mast) mast.style.top=navH+'px';
      document.querySelectorAll('.reading-section,.chapter,.section-heading,[id]').forEach(function(e){
        try{ e.style.scrollMarginTop=(navH+mastH+14)+'px'; }catch(_){}
      });
    }
    if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',align);
    else align();
    addEventListener('load',align); addEventListener('resize',align);
  })();
  </script>
  <style>
    body{padding-top:var(--pw-nav-real,66px)!important}
  </style>
'''
    # 至高王座现有「默认(浑天环) + 日轮」两套，dock 让默认页能切过去。
    dock = (
        f'<link rel="stylesheet" href="{_rel_from("character", "static/css/editions.css")}">\n'
        + edition_launcher_html(
            "character", "character-zhigaowangzuo", "default",
            current_label=DEFAULT_ALIAS["character-zhigaowangzuo"],
        )
        + f'\n<script src="{_rel_from("character", "static/js/editions.js")}" defer></script>\n'
    )
    h2, sep2, t2 = doc.rpartition("</body>")
    doc = h2 + "\n" + nav + dock + sep2 + t2 if sep2 else doc + nav + dock

    (CHAR_OUT_DIR / "zhigaowangzuo.html").write_text(doc, encoding="utf-8")
    print("[zhigaowangzuo] default page = 「浑天环」整页 (nav + 返回角色档案 + theme bridge + edition dock)")


# 升格默认页注入 <base> 后，页内纯 hash 锚点 href="#s-xxx" 会被浏览器按 base
# 解析成「皮肤目录根/#s-xxx」（目录无 index.html → Directory listing / 404），
# 于是点左侧目录就"报错"。这段脚本在捕获阶段把站内 hash 锚点的 href 改写回
# 当前真实文档路径（location.pathname + search），保留原生平滑滚动与 hashchange。
# 只挂在这些带 base 的升格默认页上；皮肤页自身无 base，不受影响。
BASE_ANCHOR_FIX_JS = """<script data-pw-base-anchor-fix>
(function(){
  document.addEventListener('click', function(e){
    var a = e.target && e.target.closest ? e.target.closest('a[href^="#"]') : null;
    if (!a) return;
    var h = a.getAttribute('href');
    if (!h || h.charAt(0) !== '#') return;
    var want = location.pathname + location.search + h;
    if (a.getAttribute('href') !== want) a.setAttribute('href', want);
  }, true);
})();
</script>
"""


def build_product_defaults() -> None:
    """第二批升格（5 个角色）：以 skins 产物页为基底生成整页默认页。

    用户 2026-11-28 指定 pangu / starkiller / nvwa / shiva / juxingzhihui
    的指定皮肤作为对应角色默认页。与第一批 React 全内联整页不同，这批皮肤的
    图片 / 字体 / assets 仍放 skins/<id>/ 产物目录（尤其 shiva 依赖外链
    assets/reader.js、art/*.jpg），所以不重写整页，而是直接复用
    build_skin_editions() 已生成的产物页，只做两件事：
      1. 在 <head> 最前注入 <base href="../skins/<id>/">。产物页所有相对路径
         都是按 skins/<id>/ 目录写的（../../static 站内资源、./assets / ./art
         皮肤资源、../<其它皮肤>/ 切换器链接），加了 base 后在 character/ 下
         仍解析到同一批文件，画面 / 交互 / 切换器零改动。
      2. 产物页本身已带 data-pw-edition="<id>" 标记（build_skin_editions 注入），
         这里只校验，不重复写。

    标准页（带 .fade-on-load 频闪立绘）从源头不落盘（见 build_character_detail_pages），
    构建末尾 promoted_guards 硬断言保证这 5 页永远是整页皮肤。
    """
    for slug, ed_id in PROMOTED_PRODUCT_DEFAULTS:
        product = ROOT / f"skins/{ed_id}/character-{slug}.html"
        if not product.exists():
            raise RuntimeError(
                f"[FATAL] {ed_id} 产物页缺失：{slug} 默认页无法升格，构建中止"
            )
        doc = product.read_text(encoding="utf-8", errors="replace")

        # 硬前置校验：基底必须是「已注入标记的整页皮肤」，不是任何中间态。
        marker = f'data-pw-edition="{ed_id}"'
        if marker not in doc:
            raise RuntimeError(
                f"[FATAL] {product.relative_to(ROOT)} 缺 {marker}，不能作为升格基底"
            )
        if "fade-on-load" in doc:
            raise RuntimeError(
                f"[FATAL] {product.relative_to(ROOT)} 含 fade-on-load，拒绝用旧标准页升格"
            )

        # 已经注入过 base 就跳过（构建幂等：重复跑不叠加）。
        if not re.search(r"<base\b", doc, re.I):
            # base 必须落在任何相对 URL 之前——<head> 开标签后第一行最稳。
            hm = re.search(r"<head[^>]*>", doc, re.I)
            base_tag = f'  <base href="../skins/{ed_id}/">\n'
            if hm:
                doc = doc[: hm.end()] + "\n" + base_tag + doc[hm.end():]
            else:
                raise RuntimeError(f"[FATAL] {slug} 产物页无 <head>，无法注入 base")

        # base 劫持了页内纯 hash 锚点（点左侧目录跳到皮肤目录根 = 报错），
        # 注入捕获阶段脚本把锚点 href 改回当前真实路径。幂等：靠 data 标记跳过。
        if "data-pw-base-anchor-fix" not in doc:
            hm2 = re.search(r"<head[^>]*>", doc, re.I)
            if hm2:
                doc = doc[: hm2.end()] + "\n" + BASE_ANCHOR_FIX_JS + doc[hm2.end():]
            else:
                raise RuntimeError(f"[FATAL] {slug} 产物页无 <head>，无法注入锚点修复脚本")

        # inject_browse_memory() 在构建最末尾按 character/ 目录写 ../static/...，
        # 会被本页 base 重定向到 skins/static/...（404）。这里按「产物目录基准」
        # 提前挂上 ../../static/js/browse-memory.js（与基底其它站内资源同基准，
        # 经 base 解析正好落到根 /static/...），末尾步骤见 browse-memory.js 已存在
        # 即跳过，避免重复。构建幂等：重跑时产物基底由 build_skin_editions 重写，
        # 这里再挂一次，始终恰好一条。
        bm_src = ROOT / "static/js/browse-memory.js"
        if bm_src.exists() and "browse-memory.js" not in doc:
            bm_tag = '<script src="../../static/js/browse-memory.js" defer></script>\n'
            h2, sep2, t2 = doc.rpartition("</body>")
            doc = h2 + "\n" + bm_tag + sep2 + t2 if sep2 else doc + bm_tag

        # 删掉基底切换器里冗余的「默认 / 建筑感栅格」卡：升格皮肤已有自己的
        # is-current 卡，这张卡点了还是回当前页，是旧默认残留（用户 2026-11-29）。
        doc = strip_default_card_from_dock(doc)

        # 默认页就是本角色页：去掉面板底部指向自己的「回××页面」
        doc = re.sub(
            r'<a class="pw-edition-foot-home" href="\.\./\.\./character/'
            + re.escape(slug) + r'\.html">[^<]*</a>',
            "", doc)

        # 默认页的「当前」卡指向本页，而不是皮肤目录下内容相同的另一个网址
        doc = re.sub(
            r'(<a class="pw-edition-card is-current"[^>]*?) href="[^"]*"',
            r'\1 href="../../character/' + slug + '.html"',
            doc, count=1)

        (CHAR_OUT_DIR / f"{slug}.html").write_text(doc, encoding="utf-8")
        print(f"[{slug}] default page = 「{ed_id}」整页 (产物基底 + base 资源重定向, 去旧默认卡, 无频闪)")


def build_shangdi_default_from_jinian() -> None:
    """上帝默认角色页 = 「创世纪年」整页（2026-11-23 定，仿许青「青川卷帙」）。

    上帝原本只有 1 套皮肤（创世纪年）。既然这套就是默认页，它就不再是可切换皮肤：
      - editions.json 已移除 shangdi-jinian 条目；
      - 不再生成 skins/shangdi-jinian/ 产物，只留 skins/_source/ 源文件作为
        默认页底；页面也不挂 edition dock / 切换器；
      - 只补主站接入层：主站导航 + 「← 角色档案」返回入口 + 明暗桥接。

    与许青/御兔的关键差异（务必按创世纪年实际机制桥接，不能照抄）：
      - 主题存储键是 hengtian-edition（值 dark/light），不是 hengtian-reader-v1；
      - 主题标记是 documentElement 的 data-edition，不是 data-theme；
      - 主题值是 dark/light，不是 night/day；
      - 原生主题按钮 aria-label 是「亮色版」「暗色版」；
      - CSS 变量是 --background-header/--ink/--rule/--accent/--hover/--header-h，
        没有 --header/--line/--gold/--wash；没有 .mobile-contents-bar。
    定级正文、98 档数值、tiers.json、grading_baseline.json 全不动。
    """
    src = ROOT / "skins/_source/shangdi-jinian.html"
    if not src.exists():
        raise RuntimeError("[FATAL] jinian 源缺失：上帝默认页无法升格，构建中止")
        return
    doc = src.read_text(encoding="utf-8", errors="replace")

    # 标记成非主站皮肤页，避免 chrome.js/theme.js 误按 light/dark 改写 data-theme。
    doc = doc.replace("<html", '<html data-pw-edition="shangdi-jinian"', 1)

    # —— head 最前：PWA + 状态栏 + 明暗桥接 ——
    # 必须早于创世纪年自己的首帧脚本（它读 hengtian-edition 决定 data-edition）。
    head_inject = '''  <meta name="apple-mobile-web-app-status-bar-style" content="default">
  <link rel="manifest" href="../manifest.webmanifest">
  <link rel="apple-touch-icon" sizes="180x180" href="../static/img/icons/apple-touch-icon.png">
  <link rel="icon" type="image/png" sizes="32x32" href="../static/img/icons/favicon-32.png">
  <script>
  (function () {
    var PW = 'pw_theme_v2', SJ = 'hengtian-edition';
    function valid(t) { return t === 'light' || t === 'dark'; }
    function statusBar(t) {
      var m = document.querySelector('meta[name="apple-mobile-web-app-status-bar-style"]');
      if (m) m.setAttribute('content', t === 'dark' ? 'black' : 'default');
    }
    // 首帧：读者偏好没设过主题时，沿用主站明暗，保证跨页一致。
    // 创世纪年自己的首帧脚本随后读 hengtian-edition / data-edition，值已就位。
    try {
      var sj = localStorage.getItem(SJ), pw = localStorage.getItem(PW);
      var t = valid(sj) ? sj : (valid(pw) ? pw : null);
      if (t) {
        document.documentElement.dataset.edition = t;
        localStorage.setItem(SJ, t);
        statusBar(t);
      }
    } catch (e) {}
    var root = document.documentElement;
    // 页内原生「亮色版/暗色版」切换（React 改 data-edition）→ 写回主站 + 状态栏。
    new MutationObserver(function () {
      var t = root.getAttribute('data-edition');
      if (!valid(t)) return;
      try { localStorage.setItem(PW, t); } catch (e) {}
      statusBar(t);
    }).observe(root, { attributes: true, attributeFilter: ['data-edition'] });
    // 其他标签页切主题 → 转发给原生主题按钮（React 受控，不能直接改属性）。
    window.addEventListener('storage', function (e) {
      if (e.key !== PW || !valid(e.newValue)) return;
      if (root.getAttribute('data-edition') === e.newValue) return;
      var label = e.newValue === 'dark' ? '暗色版' : '亮色版';
      var b = document.querySelector('button[aria-label="' + label + '"]');
      if (b) { b.click(); }
      else {
        try { localStorage.setItem(SJ, e.newValue); } catch (er) {}
        root.dataset.edition = e.newValue;
        statusBar(e.newValue);
      }
    });
  })();
  </script>
'''
    hm = re.search(r"<head[^>]*>", doc, re.I)
    if hm:
        doc = doc[: hm.end()] + "\n" + head_inject + doc[hm.end():]
    else:
        doc = head_inject + doc

    # —— body：主站导航（含「← 角色档案」返回入口）——
    # 保留皮肤自带 masthead（品牌 / 目录 / 昼夜 / 字号），浮层在它上方。
    # CSS 变量全部用创世纪年自己的（--background-header/--ink/--rule/--accent/--hover）。
    nav = '''  <nav class="pw-skin-nav" aria-label="主导航">
    <a class="pw-skin-back" href="../characters.html" title="返回角色档案" aria-label="返回角色档案">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M19 12H5m0 0 6-6m-6 6 6 6"/></svg>
      <span>角色档案</span>
    </a>
    <a class="pw-skin-brand" href="../index.html" title="衡天 PowerWiki 首页">
      <svg class="pw-skin-logo" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 3.2v2.4M12 18.4v2.4M3.2 12h2.4M18.4 12h2.4"/><circle cx="12" cy="12" r="2.6"/></svg>
      <span>衡天 PowerWiki</span>
    </a>
    <div class="pw-skin-links">
      <a href="../index.html"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="m4 11.5 8-7.5 8 7.5"/><path d="M6.5 10v9h11v-9"/></svg><span>首页</span></a>
      <a href="../tiers.html"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="2.8"/><ellipse cx="12" cy="12" rx="10" ry="4.6" transform="rotate(-32 12 12)"/></svg><span>量级</span></a>
      <a href="../characters.html" aria-current="page"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="8" r="3.2"/><path d="M5.5 20c.7-4.1 3-6.2 6.5-6.2s5.8 2.1 6.5 6.2"/></svg><span>角色</span></a>
      <a href="../rules.html"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H11v17H6.5A2.5 2.5 0 0 0 4 22.5Z"/><path d="M20 5.5A2.5 2.5 0 0 0 17.5 3H13v17h4.5a2.5 2.5 0 0 1 2.5 2.5Z"/></svg><span>规则</span></a>
      <a href="../materials.html"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="m12 3 8 4.5-8 4.5-8-4.5Z"/><path d="m4 12 8 4.5 8-4.5M4 16.5 12 21l8-4.5"/></svg><span>材质</span></a>
      <a href="../search.html"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="10.8" cy="10.8" r="6.3"/><path d="m15.5 15.5 4.2 4.2"/></svg><span>检索</span></a>
    </div>
  </nav>
  <style data-pw-skin-nav>
    :root{--pw-nav-h:44px}
    @media(max-width:640px){:root{--pw-nav-h:66px}}
    body{padding-top:calc(var(--pw-nav-h) + env(safe-area-inset-top,0px))!important}
    /* 本导航占据顶部安全区；皮肤 masthead 从 y=0 起画，用 top 下移到
       导航之下，高度回到不含安全区的 --header-h，避免与导航之间留大块空白。 */
    .masthead{top:var(--pw-nav-real,calc(var(--pw-nav-h) + env(safe-area-inset-top,0px)));
      padding-top:0!important;height:auto!important;min-height:var(--header-h,4.5rem)!important;box-sizing:border-box!important}
    .pw-skin-nav{position:fixed;inset:0 0 auto 0;z-index:9999;display:flex;align-items:center;gap:10px;
      height:calc(var(--pw-nav-h) + env(safe-area-inset-top,0px));
      padding:0 clamp(10px,3vw,28px);padding-top:env(safe-area-inset-top,0px);box-sizing:border-box;
      background:var(--background-header);border-bottom:1px solid var(--rule);
      color:var(--ink);font-family:var(--ui);}
    .pw-skin-back{display:inline-flex;align-items:center;gap:5px;color:var(--ink);text-decoration:none;
      white-space:nowrap;font-size:13px;font-weight:600;padding:6px 10px;border-radius:8px;
      border:1px solid var(--rule);background:var(--hover);}
    .pw-skin-back svg{width:15px;height:15px;flex:none;}
    .pw-skin-back:hover{background:var(--mark-fill);}
    .pw-skin-brand{display:inline-flex;align-items:center;gap:7px;color:var(--ink);text-decoration:none;white-space:nowrap;font-weight:700;font-size:14px;letter-spacing:.02em;}
    .pw-skin-logo{width:20px;height:20px;color:var(--accent);flex:none;}
    .pw-skin-links{display:flex;align-items:center;gap:2px;margin-left:auto;overflow-x:auto;scrollbar-width:none;}
    .pw-skin-links::-webkit-scrollbar{display:none;}
    .pw-skin-links a{display:inline-flex;align-items:center;gap:5px;color:var(--muted);text-decoration:none;font-size:13px;padding:6px 9px;border-radius:8px;white-space:nowrap;transition:background .18s,color .18s;}
    .pw-skin-links a svg{width:16px;height:16px;flex:none;}
    .pw-skin-links a:hover{background:var(--hover);color:var(--ink);}
    .pw-skin-links a[aria-current="page"]{color:var(--ink);background:var(--hover);font-weight:600;}
    .skip-link{z-index:10000!important}
    @media(max-width:640px){
      .pw-skin-nav{flex-wrap:wrap;align-content:center;row-gap:2px;gap:0 6px;padding-inline:8px;}
      .pw-skin-brand{display:none;}
      .pw-skin-back{order:0;flex:0 0 auto;padding:5px 7px;font-size:11.5px;gap:3px;}
      .pw-skin-back svg{width:14px;height:14px;}
      .pw-skin-links{order:3;flex:0 0 100%;margin-left:0;gap:0;min-width:0;overflow:visible;}
      .pw-skin-links a{flex:1 1 0;justify-content:center;min-width:0;
        padding:3px 0;font-size:11px;gap:2px;}
      .pw-skin-links a svg{width:14px;height:14px;}
    }
    @media print{.pw-skin-nav{display:none;}body{padding-top:0!important}}
  </style>
  <script>
  (function(){
    function align(){
      var nav=document.querySelector('.pw-skin-nav');
      if(!nav) return;
      var navH=Math.round(nav.getBoundingClientRect().height);
      var mast=document.querySelector('header.masthead');
      var mastH=mast?Math.round(mast.getBoundingClientRect().height):0;
      var root=document.documentElement;
      root.style.setProperty('--pw-nav-real',navH+'px');
      root.style.setProperty('--pw-mast-real',mastH+'px');
      if(mast) mast.style.top=navH+'px';
      document.querySelectorAll('.reading-section,.chapter,.section-heading,[id]').forEach(function(e){
        try{ e.style.scrollMarginTop=(navH+mastH+14)+'px'; }catch(_){}
      });
    }
    if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',align);
    else align();
    addEventListener('load',align); addEventListener('resize',align);
  })();
  </script>
  <style>
    body{padding-top:var(--pw-nav-real,66px)!important}
  </style>
'''
    # 不挂 edition dock：上帝已无可切换皮肤，切换器不该出现。
    h2, sep2, t2 = doc.rpartition("</body>")
    doc = h2 + "\n" + nav + sep2 + t2 if sep2 else doc + nav

    # 「打开 Markdown 原文」指向 ./document/source.md，随页发布一份定级原文
    md_src = DATA_DIR / "docs" / "characters" / "上帝（圣经与基督教教义）衡天定级.md"
    if md_src.exists():
        (CHAR_OUT_DIR / "document").mkdir(exist_ok=True)
        (CHAR_OUT_DIR / "document" / "source.md").write_text(
            md_src.read_text(encoding="utf-8"), encoding="utf-8")

    (CHAR_OUT_DIR / "shangdi.html").write_text(doc, encoding="utf-8")
    print("[shangdi] default page = 「创世纪年」整页 (nav + 返回角色档案 + theme bridge, 无切换器)")


def build_materials_default_from_shatter() -> None:
    """默认材质页 = 「碎极」整页（用户 2026-11-22 决定）。

    与御兔/许青/上帝默认页的关键差异：那三页在皮肤顶栏上方另注入一层
    .pw-skin-nav 主站导航浮层（双层导航）。本次用户明确要求「导航栏别叠加，
    直接在皮肤基础上修改」——所以本函数**不注入任何主站导航浮层**，
    以碎极整页原样作为 materials.html，只补站内接入（字体表/切换器 dock/
    PWA/状态栏），保留皮肤原生顶栏（品牌/字号/主题/目录）与目录侧栏。

    碎极升为默认页后不再作为可切换皮肤：editions.json 已移除 material-shatter
    条目并加入 promoted_defaults 防回填；不再生成 skins/material-shatter/ 产物，
    只留 skins/_source/material-shatter.html 源文件作为默认页底。

    定级正文、98 档数值、tiers.json、grading_baseline.json 全不动。
    """
    src = ROOT / "skins/_source/material-shatter.html"
    if not src.exists():
        raise RuntimeError("[FATAL] shatter 源缺失：材质默认页无法升格，构建中止")
        return
    doc = src.read_text(encoding="utf-8", errors="replace")

    # 标记成皮肤页：clearbar.css 里已有的 material-shatter 顶栏避让规则借此命中；
    # 同时避免 chrome.js/theme.js 误把它当标准页改写（本页不注入那两个脚本）。
    doc = doc.replace("<html", '<html data-pw-edition="material-shatter"', 1)

    # 状态栏 meta 统一：源页自带 color-scheme / theme-color（明暗双版），只补
    # apple-mobile-web-app-status-bar-style。碎极首屏亮色 → default。
    sbs = SKIN_STATUS_BAR_MODE.get("material-shatter", "default")
    doc = re.sub(
        r'<meta[^>]+name=["\']apple-mobile-web-app-status-bar-style["\'][^>]*>\s*',
        "", doc, flags=re.I,
    )
    doc = re.sub(
        r"(<head\b[^>]*>)",
        lambda m: m.group(1) + '\n  <meta name="apple-mobile-web-app-status-bar-style" content="' + sbs + '">',
        doc, count=1, flags=re.I,
    )

    # head：站内字体表（碎极用 Songti/PingFang + Noto Serif/Sans SC，源页无 @font-face）
    # + PWA 清单/图标（静默离线）+ clearbar.css（顶栏避让）。page_dir="" 表示根目录。
    head_inject = "".join(
        f'<link rel="stylesheet" href="{_rel_from("", sheet)}">\n'
        for sheet in [_SITE_FONT_SHEET, "static/fonts/noto-serif-sc/index.css"]
    ) + (
        '<link rel="stylesheet" href="static/fonts/space-grotesk/index.css">\n'
        '<link rel="manifest" href="manifest.webmanifest">\n'
        '<link rel="apple-touch-icon" sizes="180x180" href="static/img/icons/apple-touch-icon.png">\n'
        '<link rel="icon" type="image/png" sizes="32x32" href="static/img/icons/favicon-32.png">\n'
        '<link rel="stylesheet" href="static/css/clearbar.css">\n'
    )
    hm = re.search(r"<head[^>]*>", doc, re.I)
    if hm:
        doc = doc[: hm.end()] + "\n" + head_inject + doc[hm.end():]
    else:
        doc = head_inject + doc

    # body 末尾：切换器 dock（ editions.css + launcher + editions.js）。
    # current_id="default"：现在显示的是默认材质页，dock 里「默认」标为当前，
    # 可切到「衡尺标本志」「轨观碎星」，并有返回主站首页的入口。
    # 这里不注入 .pw-skin-nav，符合用户「导航栏别叠加」的要求。
    dock = (
        '<link rel="stylesheet" href="static/css/editions.css">\n'
        + edition_launcher_html("", "materials", "default")
        + '\n<script src="static/js/editions.js" defer></script>\n'
    )
    h2, sep2, t2 = doc.rpartition("</body>")
    doc = h2 + "\n" + dock + sep2 + t2 if sep2 else doc + dock

    (ROOT / "materials.html").write_text(doc, encoding="utf-8")
    print("[materials] default page = 「碎极」整页 (皮肤原生顶栏 + dock, 无叠加导航)")


def build_rules_default_from_observatory() -> None:
    """默认规则页 = 「候星」整页（用户 2026-11-22 决定）。

    与碎极材质页同一模式：皮肤整页原样作为 rules.html，**不注入**
    .pw-skin-nav 主站导航浮层（避免双层导航），保留皮肤原生顶栏
    （品牌 / 检索 / 字号 / 昼测·深空主题 / 目录）与目录抽屉。

    与碎极的差异：候星是 font_rewrite 皮肤，源页 5 个 @font-face 指向
    ./assets/fonts/ht-*.woff2（这些字体文件从未随页面上传，线上一直 404），
    所以必须走 patch_skin_fonts 把族名改指站内 Noto，并 strip_dead_font_urls
    清掉死链——否则作为默认页会每访 5 个 404 且字体随设备漂移。

    候星升为默认页后不再作为可切换皮肤：editions.json 移除 observatory
    条目并加入 promoted_defaults 防回填；不再生成 skins/observatory/ 产物，
    只留 skins/_source/observatory.html 源文件作为默认页底。

    正文与 data/docs 最新 md 一致（tools/sync_rules_md.py 同步，含
    11-13 推定规则、11-15 超越类描述）；定级正文与档位数值零改动。
    """
    src = ROOT / "skins/_source/observatory.html"
    if not src.exists():
        raise RuntimeError("[FATAL] observatory 源缺失：规则默认页无法升格，构建中止")
        return
    doc = src.read_text(encoding="utf-8", errors="replace")
    page_dir = ""

    # 重复目录去重（与 build_skin_editions 同一结构指纹逻辑）
    doc, n_dock, n_calls = strip_duplicate_dock(doc)
    if n_dock:
        print(f"[rules] 候星底部目录真删 {n_dock} 处、挂载点 {n_calls} 处")

    # viewport-fit=cover（源页已有则不动）
    def _ensure_cover(m: re.Match) -> str:
        tag = m.group(0)
        if re.search(r"viewport-fit\s*=\s*cover", tag, re.I):
            return tag
        return re.sub(r'(content=["\'][^"\']*)(["\'])', r"\1, viewport-fit=cover\2", tag, count=1)

    doc, _ = re.subn(
        r'<meta[^>]*name=["\']viewport["\'][^>]*>', _ensure_cover, doc, count=1, flags=re.I
    )

    # 状态栏 meta：候星首屏深空暗色 → black（与 SKIN_STATUS_BAR_MODE 一致）
    sbs = SKIN_STATUS_BAR_MODE.get("observatory", "default")
    doc = re.sub(
        r'<meta[^>]+name=["\']apple-mobile-web-app-status-bar-style["\'][^>]*>\s*',
        "", doc, flags=re.I,
    )
    doc = re.sub(
        r"(<head\b[^>]*>)",
        lambda m: m.group(1) + '\n  <meta name="apple-mobile-web-app-status-bar-style" content="' + sbs + '">',
        doc, count=1, flags=re.I,
    )

    # 字体：候星自带 HT 系族名 + 缺失的 ht-*.woff2，改指站内字体并清死链
    doc = patch_skin_fonts(doc)
    doc = strip_dead_font_urls(doc, page_dir)

    # 标记皮肤页：clearbar.css 的 html[data-pw-edition="observatory"] header.topbar 借此命中
    doc = doc.replace("<html", '<html data-pw-edition="observatory"', 1)

    # head：站点字体表（font_rewrite 皮肤三张）+ PWA 图标 + clearbar.css
    font_tags = "".join(
        f'<link rel="stylesheet" href="{_rel_from(page_dir, sheet)}">\n' for sheet in SKIN_FONT_SHEETS
    )
    head_inject = font_tags + (
        '<link rel="manifest" href="manifest.webmanifest">\n'
        '<link rel="apple-touch-icon" sizes="180x180" href="static/img/icons/apple-touch-icon.png">\n'
        '<link rel="icon" type="image/png" sizes="32x32" href="static/img/icons/favicon-32.png">\n'
        '<link rel="stylesheet" href="static/css/clearbar.css">\n'
    )
    h, sep, t = doc.rpartition("</head>")
    doc = h + head_inject + sep + t if sep else doc + head_inject

    # body：切换器 dock（current=default）。不注入 .pw-skin-nav。
    dock = (
        '<link rel="stylesheet" href="static/css/editions.css">\n'
        + edition_launcher_html(page_dir, "rules", "default")
        + '\n<script src="static/js/editions.js" defer></script>\n'
    )
    h2, sep2, t2 = doc.rpartition("</body>")
    doc = h2 + "\n" + dock + sep2 + t2 if sep2 else doc + dock

    (ROOT / "rules.html").write_text(doc, encoding="utf-8")
    print("[rules] default page = 「候星」整页 (皮肤原生顶栏 + dock, 无叠加导航)")


def inject_browse_memory() -> int:
    """给每个产物页挂上阅读进度记忆脚本（换皮肤 / 退回角色页时接着往下读）。

    放在构建末尾统一处理：主站模板、皮肤整页、升格默认页、量级详情四条产出
    路径各不相同，逐条注入容易漏；这里只认"产物文件 + 真实的 </body>"，已经
    挂过的不重复挂。
    """
    target = "static/js/browse-memory.js"
    src = ROOT / target
    if not src.exists():
        print(f"[WARN] {target} 不存在，跳过阅读进度注入")
        return 0
    files: list[Path] = sorted(ROOT.glob("*.html"))
    for sub in ("character", "tier"):
        d = ROOT / sub
        if d.is_dir():
            files.extend(sorted(d.glob("*.html")))
    skins = ROOT / "skins"
    if skins.is_dir():
        for d in sorted(skins.iterdir()):
            if d.is_dir() and d.name != "_source":
                files.extend(sorted(d.glob("*.html")))
    done = 0
    for p in files:
        try:
            doc = p.read_text(encoding="utf-8")
        except Exception:
            continue
        if "browse-memory.js" in doc:
            continue
        head, sep, tail = doc.rpartition("</body>")
        if not sep:
            continue
        rel_dir = str(p.parent.relative_to(ROOT)).replace("\\", "/")
        if p.name == "404.html":
            # 404 会在任意深层错误地址上被展示，相对路径会指向不存在的目录，
            # 必须用站点根绝对路径，保证任何深度下都能加载阅读进度脚本。
            href = "/powerwiki/" + target
        else:
            href = _rel_from("" if rel_dir == "." else rel_dir, target)
        p.write_text(head + f'<script src="{href}" defer></script>\n' + sep + tail, encoding="utf-8")
        done += 1
    print(f"[browse] 阅读进度记忆注入 {done} 个页面")
    return done


def main() -> None:
    tiers_payload = json.loads((DATA_DIR / "tiers.json").read_text(encoding="utf-8"))
    chars_payload = json.loads((DATA_DIR / "characters.json").read_text(encoding="utf-8"))

    by_slug: Dict[str, Dict[str, Any]] = {}
    for entry in chars_payload.get("demo_archetypes", []):
        by_slug[entry["slug"]] = entry
    for entry in chars_payload.get("characters", []):
        by_slug[entry["slug"]] = entry
    all_chars = list(by_slug.values())
    enrich_character_media_dimensions(all_chars)

    rules_md = RULES_MD_PATH.read_text(encoding="utf-8")
    materials_md = MATERIALS_MD_PATH.read_text(encoding="utf-8")

    rules_html, rules_sections, rules_title_to_id = build_fulltext_doc_page(
        page_id="rules",
        active_nav="rules",
        title="衡天⊙ 多维战力量级体系（第六版·全文）",
        subtitle="核对判定通则、量级定义、无限类证据与图像测量规范。",
        source_filename="衡天量级体系【第六版·最新】.md",
        masthead_img="static/img/cosmos-eclipse.jpg",
        md_text=rules_md,
        other_doc_link=("materials.html", "材质与破坏能量数据库"),
    )
    # 根治「旧默认闪屏/残留」：默认规则页 = 「候星」整页，标准全文页不再落盘。
    # 只保留 rules_sections/rules_title_to_id 供搜索索引与量级页锚点使用。
    # 从源头不写标准页，构建中途失败也不会把旧默认页留在产物里。
    # rules_html 仅用于取 sections，本身不写出。
    build_rules_default_from_observatory()

    materials_html, materials_sections, _ = build_fulltext_doc_page(
        page_id="materials",
        active_nav="materials",
        title="材质与破坏能量数据库（第二版·全文）",
        subtitle="岩石、金属、生物与天体材质的破坏能量参考。",
        source_filename="材质与破坏能量数据库（新）.md",
        masthead_img="static/img/physics-lattice.jpg",
        md_text=materials_md,
        other_doc_link=("rules.html", "衡天量级体系（第六版）"),
    )
    # 根治「旧默认闪屏/残留」：默认材质页 = 「碎极」整页，标准全文页不再落盘。
    # 只保留 materials_sections 供搜索索引使用。
    # materials_html 仅用于取 sections，本身不写出。
    build_materials_default_from_shatter()

    tiers = tiers_payload["tiers"]
    groups = tiers_payload["groups"]

    (ROOT / "index.html").write_text(
        build_home_page(
            tiers,
            all_chars,
            rules_lines=len(rules_md.splitlines()),
            materials_lines=len(materials_md.splitlines()),
            rules_toc_count=len(rules_sections),
        ),
        encoding="utf-8",
    )
    (ROOT / "tiers.html").write_text(build_tiers_page(tiers, groups, all_chars), encoding="utf-8")
    build_tier_detail_pages(tiers, groups, all_chars, rules_title_to_id)

    (ROOT / "characters.html").write_text(build_characters_page(all_chars, tiers), encoding="utf-8")
    char_doc_sections = build_character_detail_pages(all_chars, tiers, groups, rules_title_to_id)

    (ROOT / "search.html").write_text(build_search_page(), encoding="utf-8")
    # 站内 404 页：GitHub Pages 任何深度错误地址都返回它，内部一律绝对路径。
    (ROOT / "404.html").write_text(build_404_page(), encoding="utf-8")

    JS_OUT_DIR.mkdir(parents=True, exist_ok=True)
    bundle_js = build_search_index_bundle(
        tiers_payload=tiers_payload,
        all_chars=all_chars,
        char_doc_sections=char_doc_sections,
        rules_sections=rules_sections,
        materials_sections=materials_sections,
    )
    (JS_OUT_DIR / "search-index.js").write_text(bundle_js, encoding="utf-8")

    editions_built = build_skin_editions()

    # 御兔默认页 = 「月牍」整页设计（用户 2026-11-19 决定）。
    # 月牍是 React 整页、无 .fade-on-load 淡入，从根上没有频闪；
    # 这里把它当默认页注入导航浮层 + 明暗桥接，写回 character/yutu.html。
    build_yutu_default_from_moonfile()
    # 试点：许青默认角色页 = 「青川卷帙」整页（用户 2026-11-21 要求先拿单皮肤角色验证）。
    build_xuqing_default_from_qingchuan()
    # 上帝默认角色页 = 「创世纪年」整页（用户 2026-11-23 要求）。
    build_shangdi_default_from_jinian()
    # 孙悟空默认角色页 = 「大圣凌霄」整页（用户 2026-11-25 指出该页更适合当默认）。
    build_sunwukong_default_from_lingxiao()
    # 至高王座默认角色页 = 「浑天环」整页（2026-11-27 用户指定）。
    build_zhigaowangzuo_default_from_yihuan()
    # 第二批升格（2026-11-28 用户指定 5 个角色）：以 skins 产物页为基底，
    # 注入 <base> 指向产物目录，画面/资源/切换器零改动。
    build_product_defaults()

    inject_browse_memory()

    # 构建期硬断言：7 个升格默认页必须是整页皮肤，绝不能是旧标准页。
    # 这些页面已从源头不写标准页；只要哪一步升格失败/源缺失，文件就会缺失或
    # 仍是旧标准页，这里直接抛错，不让旧默认悄悄进产物（玉兔「有时进旧默认」根治）。
    # (相对路径, 升格整页必须出现的识别标记)
    promoted_guards = [
        ("character/yutu.html", "pw-moon-nav"),           # 月牍 React 整页，无 data-pw-edition
        ("character/xuqing.html", 'data-pw-edition="xuqing-qingchuan"'),
        ("character/shangdi.html", 'data-pw-edition="shangdi-jinian"'),
        ("character/sunwukong.html", 'data-pw-edition="sunwukong-lingxiao"'),
        ("character/zhigaowangzuo.html", 'data-pw-edition="zhigaowangzuo-yihuan"'),
        ("materials.html", 'data-pw-edition="material-shatter"'),
        ("rules.html", 'data-pw-edition="observatory"'),
        # 第二批 5 个（产物基底 + base）：
        ("character/pangu.html", 'data-pw-edition="pangu-hunyuan"'),
        ("character/starkiller.html", 'data-pw-edition="starkiller-chixiao"'),
        ("character/nvwa.html", 'data-pw-edition="nvwa-boshan"'),
        ("character/shiva.html", 'data-pw-edition="shiva-yeke"'),
        ("character/juxingzhihui.html", 'data-pw-edition="juxingzhihui-lingchun"'),
        # 第三批 17 个（2026-11-29，产物基底 + base）：由映射自动生成，避免手写漏项
    ] + [
        (f"character/{slug}.html", f'data-pw-edition="{ed}"')
        for slug, ed in PROMOTED_PRODUCT_DEFAULTS
        if slug not in {"pangu", "starkiller", "nvwa", "shiva", "juxingzhihui"}
    ]
    for rel, marker in promoted_guards:
        page = ROOT / rel
        if not page.exists():
            raise RuntimeError(f"[FATAL] 升格默认页缺失：{rel}（标准页已不落盘，升格步骤没跑全）")
        html = page.read_text(encoding="utf-8")
        if marker not in html:
            raise RuntimeError(
                f"[FATAL] {rel} 不是升格整页（缺识别标记 {marker}），疑似旧标准页残留"
            )
        if "fade-on-load" in html:
            raise RuntimeError(
                f"[FATAL] {rel} 仍是会闪屏的旧标准页（含 fade-on-load），升格覆盖失败"
            )
        # 旧默认卡守卫（2026-11-29「默认你压根没删」）：升格页切换器里绝不能再出现
        # 显示名为「默认」+ default.jpg 建筑栅格的那张卡。角色页应已删除 default 卡；
        # 材质/规则若无其它皮肤可切则整个切换器收起，有则用 DEFAULT_ALIAS 改名。
        if re.search(r'data-edition-id="default"[^>]*>.*?pw-edition-name">默认<', html, re.S):
            raise RuntimeError(
                f"[FATAL] {rel} 切换器里仍有旧「默认 / 建筑感栅格」卡未删未改名（用户明确要求清除）"
            )

    print(
        f"[OK] PowerWiki v9.1 built successfully:\n"
        f"  - Core pages: index.html, tiers.html, characters.html, rules.html, materials.html, search.html\n"
        f"  - Standalone Tier pages: {len(tiers)} files in tier/*.html\n"
        f"  - Standalone Character pages: {len(all_chars)} files in character/*.html ({len(char_doc_sections)} full-text sections indexed)\n"
        f"  - Rules v6 TOC anchors: {len(rules_sections)} sections | Materials TOC anchors: {len(materials_sections)} sections\n"
        f"  - Page skins (editions): {editions_built} standalone builds in skins/*/"
    )


if __name__ == "__main__":
    main()
