from pathlib import Path
from datetime import datetime, timedelta
import time
import re

from playwright.sync_api import (
    sync_playwright,
    TimeoutError as PlaywrightTimeoutError,
)


# ============================================================
# 配置
# ============================================================

BASE_DIR = Path(r"E:\Project\VSCodeProject\power_export")

PROFILE_DIR = BASE_DIR / "edge_profile"
DOWNLOAD_DIR = BASE_DIR / "downloads"

START_URL = "https://www.jspec.com.cn/#/dashboard"

# 当前真正要导出的业务
PROGRAM_NAME = "统调风光功率预测"

# 根据实际运行得到的 iframe URL
TARGET_KEYWORDS = [
    "regulateWindPowerForecastV2",
]

# 实际 iframe name / id
TARGET_FRAME_ID = "pxf-spotgoods-province-extranet"

# 日期范围
START_DATE = "2026-12-10"
END_DATE = "2026-12-20"

# 当前页面中的能源类型
ENERGY_TYPE = "风力"

# 等待目标业务 iframe 最大时间
FRAME_TIMEOUT = 300

# 等待业务页面元素最大时间
PAGE_ELEMENT_TIMEOUT = 30

# 查询超时时间
QUERY_TIMEOUT = 60

# 下载超时时间
DOWNLOAD_TIMEOUT = 60

# 每一天最多重试次数
MAX_RETRY_PER_DAY = 2

# 正常情况下预计至少有 96 条数据
MIN_EXPECTED_ROWS = 96


# ============================================================
# 日期生成
# ============================================================

def generate_dates(start_date, end_date):
    start = datetime.strptime(
        start_date,
        "%Y-%m-%d"
    ).date()

    end = datetime.strptime(
        end_date,
        "%Y-%m-%d"
    ).date()

    if start > end:
        raise ValueError(
            f"开始日期不能晚于结束日期："
            f"{start_date} > {end_date}"
        )

    dates = []

    current = start

    while current <= end:
        dates.append(
            current.strftime("%Y-%m-%d")
        )

        current += timedelta(days=1)

    return dates


# ============================================================
# 启动 Edge
# ============================================================

def launch_edge(playwright):

    print()
    print("=" * 80)
    print("🚀 正在启动 Edge")
    print("=" * 80)

    PROFILE_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    DOWNLOAD_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    context = playwright.chromium.launch_persistent_context(
        user_data_dir=str(PROFILE_DIR),
        channel="msedge",
        headless=False,
        viewport=None,
        accept_downloads=True,
        args=[
            "--start-maximized"
        ]
    )

    return context


# ============================================================
# 获取所有仍然打开的 Page
# ============================================================

def get_live_pages(context):

    try:
        pages = context.pages
    except Exception as e:
        raise RuntimeError(
            f"无法获取 Edge 页面列表：{e}"
        )

    live_pages = []

    for page in pages:

        try:

            if not page.is_closed():
                live_pages.append(page)

        except Exception:

            continue

    return live_pages


# ============================================================
# 获取最合适的 Page
#
# 注意：
# 之前 Page[0] 可能是 about:blank，
# Page[1] 才是真正的平台页面。
#
# 因此不能简单返回 pages[0]。
# ============================================================

def get_live_page(context):

    live_pages = get_live_pages(context)

    if not live_pages:

        raise RuntimeError(
            "Edge 中没有找到仍然打开的 Page"
        )

    # --------------------------------------------------------
    # 第一优先级：
    # 已经进入 jspec.com.cn 的页面
    # --------------------------------------------------------

    for page in live_pages:

        try:

            url = page.url or ""

            if "jspec.com.cn" in url:
                return page

        except Exception:

            continue

    # --------------------------------------------------------
    # 第二优先级：
    # 非 about:blank 页面
    # --------------------------------------------------------

    for page in live_pages:

        try:

            url = page.url or ""

            if url and url != "about:blank":
                return page

        except Exception:

            continue

    # --------------------------------------------------------
    # 最后才返回第一个 Page
    # --------------------------------------------------------

    return live_pages[0]


# ============================================================
# 如果没有 Page，则创建新的 Page
# ============================================================

def get_or_create_page(context):

    try:

        return get_live_page(context)

    except Exception:

        print()
        print(
            "⚠️ 当前没有可用 Page，正在创建新的 Page..."
        )

        page = context.new_page()

        return page


# ============================================================
# 打印当前 Page 状态
# ============================================================

def print_page_status(context):

    print()
    print("-" * 80)
    print("🔎 当前 Edge Page 状态")
    print("-" * 80)

    try:

        pages = context.pages

        print(
            f"Page 数量：{len(pages)}"
        )

        for i, page in enumerate(pages):

            try:

                print(
                    f"Page[{i}] "
                    f"closed={page.is_closed()} "
                    f"url={page.url}"
                )

            except Exception as e:

                print(
                    f"Page[{i}] 状态读取失败：{e}"
                )

    except Exception as e:

        print(
            f"无法读取 Edge Page 状态：{e}"
        )

    print("-" * 80)


# ============================================================
# 判断 Frame 是否是目标业务 Frame
# ============================================================

def is_target_frame(frame):

    try:

        url = frame.url or ""

    except Exception:

        return False

    if not url:
        return False

    # --------------------------------------------------------
    # 通过 URL 判断
    # --------------------------------------------------------

    for keyword in TARGET_KEYWORDS:

        if keyword in url:
            return True

    # --------------------------------------------------------
    # 通过 Frame Name 判断
    # --------------------------------------------------------

    try:

        frame_name = frame.name or ""

        if frame_name == TARGET_FRAME_ID:
            return True

    except Exception:

        pass

    return False


# ============================================================
# 打印所有 Frame
# ============================================================

def print_all_frames(page):

    print()
    print("=" * 80)
    print("📋 当前 Page 中的 Frame")
    print("=" * 80)

    try:

        frames = page.frames

        print(
            f"Frame 数量：{len(frames)}"
        )

        for i, frame in enumerate(frames):

            try:

                print(
                    f"Frame[{i}]"
                )

                print(
                    f"  name : {frame.name}"
                )

                print(
                    f"  url  : {frame.url}"
                )

            except Exception as e:

                print(
                    f"  读取失败：{e}"
                )

    except Exception as e:

        print(
            f"读取 Frame 失败：{e}"
        )

    print("=" * 80)


# ============================================================
# 查找目标业务 Frame
# ============================================================

# ============================================================
# 查找目标业务 Frame
#
# 重要：
# Playwright 中：
#
# page.frames
#     -> 返回真正的 Frame 对象
#
# iframe.content_frame
#     -> 在当前版本中可能返回 FrameLocator
#
# 后面的代码需要使用：
#     frame.url
#     frame.name
#     frame.locator(...)
#
# 所以这里必须返回真正的 Frame。
# ============================================================

def find_target_frame(page):

    if page.is_closed():
        return None

    # ========================================================
    # 第一优先级：
    # 直接从 page.frames 中寻找真正的 Frame
    # ========================================================

    try:

        frames = page.frames

        for frame in frames:

            try:

                frame_url = frame.url or ""
                frame_name = frame.name or ""

                # --------------------------------------------
                # 通过 Frame URL 判断
                # --------------------------------------------

                for keyword in TARGET_KEYWORDS:

                    if keyword in frame_url:

                        print()
                        print(
                            "✅ 通过 Frame URL 找到目标业务 Frame"
                        )

                        print(
                            f"Frame Name：{frame_name}"
                        )

                        print(
                            f"Frame URL：{frame_url}"
                        )

                        return frame

                # --------------------------------------------
                # 通过 Frame Name 判断
                # --------------------------------------------

                if frame_name == TARGET_FRAME_ID:

                    print()
                    print(
                        "✅ 通过 Frame Name 找到目标业务 Frame"
                    )

                    print(
                        f"Frame Name：{frame_name}"
                    )

                    print(
                        f"Frame URL：{frame_url}"
                    )

                    return frame

            except Exception:

                continue

    except Exception:

        pass

    # ========================================================
    # 第二优先级：
    # 从 iframe DOM 中读取 id / src，
    # 然后再回到 page.frames 中寻找真正的 Frame。
    #
    # 注意：
    # 这里绝对不能：
    #
    #     return iframe.content_frame
    #
    # 因为那可能得到 FrameLocator。
    # ========================================================

    try:

        iframe_locator = page.locator(
            "iframe"
        )

        iframe_count = iframe_locator.count()

        for i in range(iframe_count):

            iframe = iframe_locator.nth(i)

            try:

                iframe_id = (
                    iframe.get_attribute("id")
                    or ""
                )

                iframe_name = (
                    iframe.get_attribute("name")
                    or ""
                )

                src = (
                    iframe.get_attribute("src")
                    or ""
                )

                # --------------------------------------------
                # 判断这个 iframe 是否可能是目标 iframe
                # --------------------------------------------

                is_target = False

                if iframe_id == TARGET_FRAME_ID:
                    is_target = True

                if iframe_name == TARGET_FRAME_ID:
                    is_target = True

                for keyword in TARGET_KEYWORDS:

                    if keyword in src:

                        is_target = True
                        break

                if not is_target:
                    continue

                print()
                print(
                    "🔎 发现疑似目标 iframe"
                )

                print(
                    f"iframe[{i}] id   = {iframe_id!r}"
                )

                print(
                    f"iframe[{i}] name = {iframe_name!r}"
                )

                print(
                    f"iframe[{i}] src  = {src!r}"
                )

                # ============================================
                # 关键：
                # 不返回 iframe.content_frame
                #
                # 而是从 page.frames 中重新寻找真正的 Frame
                # ============================================

                for frame in page.frames:

                    try:

                        frame_url = frame.url or ""
                        frame_name = frame.name or ""

                        # ------------------------------------
                        # Frame name 匹配
                        # ------------------------------------

                        if (
                            iframe_id
                            and frame_name == iframe_id
                        ):

                            print(
                                "✅ 已通过 iframe id "
                                "匹配到真正 Frame"
                            )

                            return frame

                        if (
                            iframe_name
                            and frame_name == iframe_name
                        ):

                            print(
                                "✅ 已通过 iframe name "
                                "匹配到真正 Frame"
                            )

                            return frame

                        # ------------------------------------
                        # Frame URL 匹配
                        # ------------------------------------

                        if src and src != "about:blank":

                            for keyword in TARGET_KEYWORDS:

                                if keyword in frame_url:

                                    print(
                                        "✅ 已通过 iframe src "
                                        "匹配到真正 Frame"
                                    )

                                    print(
                                        f"Frame URL：{frame_url}"
                                    )

                                    return frame

                    except Exception:

                        continue

            except Exception:

                continue

    except Exception:

        pass

    return None


# ============================================================
# 在所有 Page 中寻找目标 Frame
#
# 这是本次重要修复之一。
#
# 因为：
#
# Page[0] = about:blank
# Page[1] = jspec dashboard
#
# 不能只检查一个 Page。
# ============================================================

# ============================================================
# 在所有 Page 中寻找目标 Frame
# ============================================================

def find_target_frame_in_all_pages(context):

    try:

        pages = get_live_pages(context)

    except Exception:

        return None, None

    # --------------------------------------------------------
    # 优先检查 jspec 页面
    # --------------------------------------------------------

    pages_sorted = []

    for page in pages:

        try:

            url = page.url or ""

            if "jspec.com.cn" in url:

                pages_sorted.insert(
                    0,
                    page
                )

            else:

                pages_sorted.append(
                    page
                )

        except Exception:

            pages_sorted.append(
                page
            )

    # --------------------------------------------------------
    # 检查所有 Page
    # --------------------------------------------------------

    for page in pages_sorted:

        try:

            frame = find_target_frame(page)

            if frame is not None:

                return page, frame

        except Exception as e:

            print(
                f"⚠️ 检查 Page 时出现异常：{e}"
            )

            continue

    return None, None


# ============================================================
# 等待目标业务 Frame
# ============================================================

def wait_for_target_frame(context):

    print()
    print("=" * 80)
    print(
        f"程序正在等待“{PROGRAM_NAME}”页面..."
    )
    print("=" * 80)

    print()
    print(
        "如果还没有进入页面，请在 Edge 中操作："
    )

    print()
    print("    江苏省内现货")
    print("        ↓")
    print("    事前信息披露")
    print(f"        ↓")
    print(f"    {PROGRAM_NAME}")

    print()
    print(
        "🎯 目标业务路由："
        "regulateWindPowerForecastV2"
    )

    start_time = time.time()

    last_signature = None
    last_report_time = 0

    while True:

        # ----------------------------------------------------
        # 获取所有 Page 并寻找目标 Frame
        # ----------------------------------------------------

        page, frame = find_target_frame_in_all_pages(
            context
        )

        if frame is not None:

            print()
            print("=" * 80)
            print(
                f"🎯 找到【{PROGRAM_NAME}】业务 Frame"
            )
            print("=" * 80)

            print()
            print(
                f"Frame URL：\n{frame.url}"
            )

            print(
                f"Frame Name：{frame.name}"
            )

            print()

            return page, frame

        # ----------------------------------------------------
        # 打印当前所有 Page / Frame 状态
        # ----------------------------------------------------

        try:

            pages = get_live_pages(context)

            signature_items = []

            for page_item in pages:

                try:

                    signature_items.append(
                        (
                            page_item.url,
                            tuple(
                                (
                                    frame_item.name,
                                    frame_item.url
                                )
                                for frame_item in page_item.frames
                            )
                        )
                    )

                except Exception:

                    continue

            signature = tuple(signature_items)

            if signature != last_signature:

                elapsed = (
                    time.time()
                    - start_time
                )

                print()
                print("=" * 80)

                print(
                    f"📌 监控时间：{elapsed:.1f} 秒"
                )

                print()

                for i, page_item in enumerate(pages):

                    try:

                        print(
                            f"Page[{i}] "
                            f"url={page_item.url}"
                        )

                        print_all_frames(
                            page_item
                        )

                    except Exception:

                        continue

                print("=" * 80)

                last_signature = signature
                last_report_time = time.time()

            elif (
                time.time()
                - last_report_time
                > 10
            ):

                elapsed = (
                    time.time()
                    - start_time
                )

                print()
                print(
                    f"⏳ 仍在等待业务 Frame..."
                    f" 已等待 {elapsed:.1f} 秒"
                )

                last_report_time = time.time()

        except Exception:

            pass

        # ----------------------------------------------------
        # 超时
        # ----------------------------------------------------

        if (
            time.time()
            - start_time
            > FRAME_TIMEOUT
        ):

            raise TimeoutError(
                f"等待【{PROGRAM_NAME}】业务 Frame 超时"
            )

        time.sleep(0.5)


# ============================================================
# 获取页面中的日期输入框
#
# 实际页面：
# placeholder="日期"
# ============================================================

def get_date_input(frame):

    return frame.locator(
        'input[placeholder="日期"]'
    ).first


# ============================================================
# 获取能源类型输入框
#
# 实际页面：
# placeholder="请选择"
# 当前值：太阳能
# ============================================================

def get_energy_type_input(frame):

    return frame.locator(
        'input[placeholder="请选择"]'
    ).first


# ============================================================
# 诊断页面输入框
# ============================================================

def print_page_inputs(frame):

    print()
    print("=" * 80)
    print("🔎 当前业务页面 Input 信息")
    print("=" * 80)

    try:

        inputs = frame.locator("input")

        count = inputs.count()

        print(
            f"当前 input 数量：{count}"
        )

        for i in range(count):

            try:

                inp = inputs.nth(i)

                placeholder = (
                    inp.get_attribute(
                        "placeholder"
                    )
                )

                input_type = (
                    inp.get_attribute(
                        "type"
                    )
                )

                value = inp.input_value()

                print(
                    f"input[{i}] "
                    f"placeholder={placeholder!r} "
                    f"type={input_type!r} "
                    f"value={value!r}"
                )

            except Exception:

                pass

    except Exception as e:

        print(
            f"读取 input 失败：{e}"
        )

    print("=" * 80)


# ============================================================
# 诊断页面按钮
# ============================================================

def print_page_buttons(frame):

    print()
    print("=" * 80)
    print("🔎 当前业务页面 Button 信息")
    print("=" * 80)

    try:

        buttons = frame.locator(
            "button:visible"
        )

        count = buttons.count()

        print(
            f"当前可见 button 数量：{count}"
        )

        for i in range(count):

            try:

                button = buttons.nth(i)

                text = (
                    button.inner_text()
                    .strip()
                    .replace("\n", " ")
                )

                print(
                    f"button[{i}] text={text!r}"
                )

            except Exception:

                pass

    except Exception as e:

        print(
            f"读取 button 失败：{e}"
        )

    print("=" * 80)


# ============================================================
# 等待业务页面元素
# ============================================================

def wait_for_business_page(frame):

    print()
    print(
        f"正在等待【{PROGRAM_NAME}】页面元素..."
    )

    start = time.time()

    last_status = None

    while True:

        try:

            date_count = frame.locator(
                'input[placeholder="日期"]'
            ).count()

            energy_count = frame.locator(
                'input[placeholder="请选择"]'
            ).count()

            query_count = frame.locator(
                'button:visible:has-text("查 询")'
            ).count()

            # 同时兼容：
            # 导 出
            # 导出
            export_count = frame.locator(
                'button:visible:has-text("导 出")'
            ).count()

            if export_count == 0:

                export_count = frame.locator(
                    'button:visible:has-text("导出")'
                ).count()

            status = (
                date_count,
                energy_count,
                query_count,
                export_count
            )

            if status != last_status:

                elapsed = int(
                    time.time()
                    - start
                )

                print(
                    f"第 {elapsed:02d} 秒："
                    f"日期={date_count} "
                    f"类型={energy_count} "
                    f"查询={query_count} "
                    f"导出={export_count}"
                )

                last_status = status

            if (
                date_count > 0
                and query_count > 0
                and export_count > 0
            ):

                print()

                print(
                    f"✅ 【{PROGRAM_NAME}】业务页面加载完成"
                )

                print_page_inputs(frame)
                print_page_buttons(frame)

                return True

        except Exception:

            pass

        if (
            time.time()
            - start
            > PAGE_ELEMENT_TIMEOUT
        ):

            print_page_inputs(frame)
            print_page_buttons(frame)

            raise TimeoutError(
                f"【{PROGRAM_NAME}】页面元素加载超时"
            )

        time.sleep(0.5)


# ============================================================
# 获取日期选择器当前年月
# ============================================================

def get_picker_year_month(picker):

    header_text = ""

    try:

        header = picker.locator(
            ".el-date-picker__header-label"
        )

        count = header.count()

        labels = []

        for i in range(count):

            try:

                text = (
                    header.nth(i)
                    .inner_text()
                    .strip()
                )

                if text:
                    labels.append(text)

            except Exception:

                continue

        header_text = " ".join(labels)

    except Exception:

        pass

    if not header_text:

        try:

            header_text = picker.inner_text()

        except Exception:

            header_text = ""

    # --------------------------------------------------------
    # 常见格式：
    #
    # 2026年10月
    # 2026-10
    # 2026/10
    # --------------------------------------------------------

    patterns = [

        r"(20\d{2})\s*年\s*(\d{1,2})\s*月",

        r"(20\d{2})\s*[-/.]\s*(\d{1,2})",

        r"(20\d{2}).{0,8}?(\d{1,2})\s*月",

    ]

    for pattern in patterns:

        match = re.search(
            pattern,
            header_text
        )

        if match:

            year = int(
                match.group(1)
            )

            month = int(
                match.group(2)
            )

            if 1 <= month <= 12:

                return year, month

    raise RuntimeError(
        "无法识别日期选择器当前年月："
        f"{header_text!r}"
    )


# ============================================================
# 点击日期选择器月份按钮
# ============================================================

def click_month_button(
    picker,
    previous=True
):

    if previous:

        selectors = [
            'button[aria-label="上个月"]:visible',
            'button[aria-label="前一个月"]:visible',
            'button.el-picker-panel__icon-btn.el-icon-arrow-left:visible',
        ]

    else:

        selectors = [
            'button[aria-label="下个月"]:visible',
            'button[aria-label="后一个月"]:visible',
            'button.el-picker-panel__icon-btn.el-icon-arrow-right:visible',
        ]

    for selector in selectors:

        try:

            button = picker.locator(
                selector
            ).first

            if button.count() > 0:

                button.click()

                return True

        except Exception:

            continue

    return False



# ============================================================
# 选择日期
#
# 重要稳定性修复：
# 日期选择成功后，江苏电力交易平台可能会重新创建业务 iframe。
# 因此这里：
# 1. 如果当前日期已经正确，直接返回；
# 2. 点击目标日期后，不再继续使用旧 Frame 做 input_value() 验证；
# 3. 验证工作交给调用方，在重新获取新 Frame 后完成。
# ============================================================

def select_date(frame, target_date):

    print()
    print("=" * 80)
    print(f"📅 选择日期：{target_date}")
    print("=" * 80)

    date_input = get_date_input(frame)

    date_input.wait_for(
        state="visible",
        timeout=10000
    )

    try:
        current_value = date_input.input_value()
        print(f"当前日期输入框值：{current_value}")

        # --------------------------------------------------------
        # 如果当前 Frame 中已经是目标日期，不重复操作日期选择器
        # --------------------------------------------------------

        if current_value == target_date:
            print(f"✅ 当前日期已经是目标日期：{target_date}")
            return

    except Exception:
        current_value = ""

    # --------------------------------------------------------
    # 打开日期选择器
    # --------------------------------------------------------

    date_input.click()

    print("✅ 日期选择器已打开")

    target_dt = datetime.strptime(
        target_date,
        "%Y-%m-%d"
    )

    target_year = target_dt.year
    target_month = target_dt.month
    target_day = target_dt.day

    # --------------------------------------------------------
    # 获取可见日期选择器
    # --------------------------------------------------------

    picker = frame.locator(
        ".el-date-picker:visible"
    ).first

    picker.wait_for(
        state="visible",
        timeout=10000
    )

    # --------------------------------------------------------
    # 定位年月
    # --------------------------------------------------------

    located = False

    for _ in range(24):

        current_year, current_month = (
            get_picker_year_month(picker)
        )

        print(
            "当前显示月份："
            f"{current_year}-{current_month:02d}"
        )

        if (
            current_year == target_year
            and current_month == target_month
        ):

            print(
                f"✅ 已定位到 "
                f"{target_year}-{target_month:02d}"
            )

            located = True
            break

        current_index = (
            current_year * 12
            + current_month
        )

        target_index = (
            target_year * 12
            + target_month
        )

        diff = (
            target_index
            - current_index
        )

        if diff < 0:

            success = click_month_button(
                picker,
                previous=True
            )

        else:

            success = click_month_button(
                picker,
                previous=False
            )

        if not success:

            raise RuntimeError(
                "找不到可见的日期月份切换按钮"
            )

        time.sleep(0.3)

    if not located:

        raise RuntimeError(
            f"无法定位到 {target_date}"
        )

    # --------------------------------------------------------
    # 点击日期
    # --------------------------------------------------------

    day_text = str(target_day)

    candidates = picker.locator(
        "td.available:visible"
    )

    valid_days = []

    count = candidates.count()

    for i in range(count):

        td = candidates.nth(i)

        try:

            classes = (
                td.get_attribute("class")
                or ""
            )

            if "prev-month" in classes:
                continue

            if "next-month" in classes:
                continue

            text = (
                td.inner_text()
                .strip()
            )

            if text != day_text:
                continue

            if not td.is_visible():
                continue

            valid_days.append(td)

        except Exception:
            continue

    print(
        f"找到当前月份 {target_day} 号："
        f"{len(valid_days)} 个"
    )

    if not valid_days:

        raise RuntimeError(
            f"没有找到 {target_date} 的日期按钮"
        )

    # --------------------------------------------------------
    # 关键：
    # 点击日期后页面可能立即开始重建 iframe。
    # 因此这里点击后只打印，不再访问旧 Frame。
    # --------------------------------------------------------

    valid_days[0].click()

    print(
        f"✅ 已选择 {target_date}"
    )

    # --------------------------------------------------------
    # 如果有确定按钮，尝试点击。
    #
    # 注意：
    # 点击“确定”也可能触发 Frame 重建。
    # 因此这里不再对旧 Frame 做任何验证。
    # --------------------------------------------------------

    try:

        confirm_button = picker.locator(
            'button:visible:has-text("确定")'
        ).first

        if confirm_button.count() > 0:

            confirm_button.click()

            print(
                "✅ 已点击“确定”"
            )

    except Exception as e:

        # Frame 在日期选择后被重建时，这里可能出现：
        # TargetClosedError / Connection closed 等异常。
        # 不把它直接当成日期选择失败。
        print(
            "ℹ️ 日期选择后页面正在刷新，"
            "旧 Frame 可能已经失效。"
        )
        print(
            f"   旧 Frame 操作提示：{type(e).__name__}: {e}"
        )

    print(
        "ℹ️ 日期选择操作完成，"
        "下面将重新获取业务 Frame。"
    )



# ============================================================
# 日期切换后重新获取业务 Frame
#
# 这是批量导出稳定性的核心修复。
#
# 日期选择可能导致：
#   旧 Frame detach
#       ↓
#   新 Frame 创建
#
# 所以不能继续使用 select_date() 之前保存的 frame。
# ============================================================

def reacquire_business_frame_after_date_change(
    context,
    target_date,
    timeout=PAGE_ELEMENT_TIMEOUT
):

    print()
    print("=" * 80)
    print("🔄 日期切换后，正在重新获取业务 Frame...")
    print("=" * 80)

    start = time.time()
    last_error = None

    while True:

        try:

            page, frame = find_target_frame_in_all_pages(
                context
            )

            if frame is not None:

                # ------------------------------------------------
                # 确认业务页面控件已经重新建立
                # ------------------------------------------------

                date_input = get_date_input(frame)

                if date_input.count() == 0:
                    raise RuntimeError(
                        "新 Frame 中尚未找到日期输入框"
                    )

                date_input.wait_for(
                    state="visible",
                    timeout=3000
                )

                current_value = date_input.input_value()

                print(
                    f"🔎 新 Frame 日期值：{current_value}"
                )

                # ------------------------------------------------
                # 如果新 Frame 已经是目标日期
                # ------------------------------------------------

                if current_value == target_date:

                    print(
                        f"✅ 新业务 Frame 已确认日期："
                        f"{target_date}"
                    )

                    return page, frame

                # ------------------------------------------------
                # 新 Frame 建立了，但日期还没同步完成
                # ------------------------------------------------

                print(
                    f"⏳ 新 Frame 已建立，"
                    f"但日期仍为 {current_value!r}，"
                    f"目标为 {target_date!r}"
                )

        except Exception as e:

            last_error = e

        if time.time() - start > timeout:

            if last_error is not None:

                raise TimeoutError(
                    "日期切换后重新获取业务 Frame 超时；"
                    f"最后一次错误："
                    f"{type(last_error).__name__}: {last_error}"
                )

            raise TimeoutError(
                "日期切换后重新获取业务 Frame 超时"
            )

        time.sleep(0.5)


# ============================================================
# 安全地重新获取 Page + Frame
#
# 用于 TargetClosedError / Frame detach 后恢复。
# ============================================================

def recover_business_page_and_frame(
    context,
    target_date=None,
    timeout=FRAME_TIMEOUT
):

    print()
    print("=" * 80)
    print("🛠️ 正在恢复业务页面...")
    print("=" * 80)

    start = time.time()
    last_error = None

    while True:

        try:

            page, frame = find_target_frame_in_all_pages(
                context
            )

            if frame is not None:

                wait_for_business_page(frame)

                if target_date is not None:

                    date_input = get_date_input(frame)

                    if date_input.count() == 0:
                        raise RuntimeError(
                            "恢复后的业务 Frame 没有日期输入框"
                        )

                    current_value = date_input.input_value()

                    if current_value != target_date:

                        print(
                            f"ℹ️ 恢复后的日期为 "
                            f"{current_value!r}，"
                            f"目标为 {target_date!r}"
                        )

                print("✅ 业务页面恢复成功")

                return page, frame

        except Exception as e:

            last_error = e

        if time.time() - start > timeout:

            if last_error is not None:

                raise TimeoutError(
                    "恢复业务页面超时；"
                    f"最后一次错误："
                    f"{type(last_error).__name__}: {last_error}"
                )

            raise TimeoutError(
                "恢复业务页面超时"
            )

        time.sleep(0.5)


# ============================================================
# 设置能源类型


# ============================================================
# 设置能源类型
#
# 当前页面检测到：
# placeholder="请选择"
# value="太阳能"
# ============================================================

def set_energy_type(frame):

    energy_input = get_energy_type_input(frame)

    if energy_input.count() == 0:

        raise RuntimeError(
            "未发现能源类型选择框 "
            'input[placeholder="请选择"]'
        )

    energy_input.wait_for(
        state="visible",
        timeout=5000
    )

    current_value = energy_input.input_value()

    print(
        f"当前能源类型：{current_value}"
    )

    if current_value == ENERGY_TYPE:

        print(
            f"✅ 能源类型已经是：{ENERGY_TYPE}"
        )

        return

    print(
        f"⚠️ 当前能源类型为：{current_value}"
    )

    print(
        f"准备切换为：{ENERGY_TYPE}"
    )

    # --------------------------------------------------------
    # 点击下拉框
    # --------------------------------------------------------

    energy_input.click()

    time.sleep(0.5)

    # --------------------------------------------------------
    # 寻找目标选项
    # --------------------------------------------------------

    option = frame.get_by_text(
        ENERGY_TYPE,
        exact=True
    ).last

    if option.count() == 0:

        raise RuntimeError(
            f"找不到能源类型选项：{ENERGY_TYPE}"
        )

    option.click()

    time.sleep(0.5)

    current_value = energy_input.input_value()

    print(
        f"选择后能源类型：{current_value}"
    )

    if current_value != ENERGY_TYPE:

        raise RuntimeError(
            f"能源类型设置失败："
            f"期望 {ENERGY_TYPE}，"
            f"实际 {current_value}"
        )

    print(
        f"✅ 能源类型设置成功：{ENERGY_TYPE}"
    )


# ============================================================
# 获取查询按钮
# ============================================================

def get_query_button(frame):

    selectors = [
        'button:visible:has-text("查 询")',
        'button:visible:has-text("查询")',
    ]

    for selector in selectors:

        try:

            button = frame.locator(
                selector
            ).first

            if button.count() > 0:
                return button

        except Exception:

            continue

    raise RuntimeError(
        "找不到可见的“查询”按钮"
    )


# ============================================================
# 获取导出按钮
# ============================================================

def get_export_button(frame):

    selectors = [
        'button:visible:has-text("导 出")',
        'button:visible:has-text("导出")',
    ]

    for selector in selectors:

        try:

            button = frame.locator(
                selector
            ).first

            if button.count() > 0:
                return button

        except Exception:

            continue

    raise RuntimeError(
        "找不到可见的“导出”按钮"
    )


# ============================================================
# 查询
# ============================================================

def query_data(frame):

    print()
    print(
        "🔍 点击“查询”..."
    )

    query_button = get_query_button(frame)

    query_button.wait_for(
        state="visible",
        timeout=10000
    )

    query_button.click()

    print(
        "✅ 查询按钮已点击"
    )

    print()
    print(
        "⏳ 等待查询结果..."
    )

    start = time.time()

    last_count = -1
    stable_count = 0

    while True:

        try:

            rows = frame.locator(
                ".el-table__body-wrapper tbody tr"
            )

            count = rows.count()

            if count != last_count:

                print(
                    f"当前表格行数：{count}"
                )

                last_count = count
                stable_count = 0

            else:

                stable_count += 1

            # ------------------------------------------------
            # 等待加载遮罩消失
            # ------------------------------------------------

            try:

                loading_count = frame.locator(
                    ".el-loading-mask:visible"
                ).count()

            except Exception:

                loading_count = 0

            # ------------------------------------------------
            # 正常情况下至少 96 行
            # ------------------------------------------------

            if (
                count >= MIN_EXPECTED_ROWS
                and loading_count == 0
            ):

                print()
                print(
                    f"✅ 查询完成，共 {count} 行"
                )

                return

        except Exception:

            pass

        if (
            time.time()
            - start
            > QUERY_TIMEOUT
        ):

            raise TimeoutError(
                "查询结果等待超时"
            )

        time.sleep(0.5)


# ============================================================
# 删除旧文件
# ============================================================

def remove_old_file(target_file):

    if not target_file.exists():
        return

    print()
    print(
        "🗑️ 发现旧文件，准备删除："
    )

    print(
        target_file
    )

    try:

        target_file.unlink()

        print(
            "✅ 旧文件已删除"
        )

    except Exception as e:

        raise RuntimeError(
            "无法删除旧文件："
            f"{target_file}\n"
            f"{e}"
        )


# ============================================================
# 导出
# ============================================================

def export_data(
    page,
    frame,
    target_date
):

    print()
    print("=" * 80)
    print(
        f"📥 导出 {PROGRAM_NAME}：{target_date}"
    )
    print("=" * 80)

    export_button = get_export_button(frame)

    export_button.wait_for(
        state="visible",
        timeout=10000
    )

    target_file = (
        DOWNLOAD_DIR
        / f"{PROGRAM_NAME}_{ENERGY_TYPE}_{target_date}.xls"
    )

    remove_old_file(
        target_file
    )

    print(
        "正在点击“导出”..."
    )

    with page.expect_download(
        timeout=DOWNLOAD_TIMEOUT * 1000
    ) as download_info:

        export_button.click()

    download = download_info.value

    print()
    print(
        "✅ 检测到文件下载"
    )

    print(
        "原始文件名："
        f"{download.suggested_filename}"
    )

    print()
    print(
        "正在保存下载文件..."
    )

    download.save_as(
        str(target_file)
    )

    # --------------------------------------------------------
    # 验证
    # --------------------------------------------------------

    if not target_file.exists():

        raise RuntimeError(
            "文件保存后不存在"
        )

    file_size = (
        target_file.stat().st_size
    )

    if file_size <= 0:

        raise RuntimeError(
            "文件大小异常"
        )

    print()
    print(
        "✅ 文件保存成功："
    )

    print(
        target_file
    )

    print(
        f"文件大小：{file_size:,} bytes"
    )

    return target_file



# ============================================================
# 处理单日
#
# 关键稳定性设计：
# 1. 先设置日期；
# 2. 日期选择完成后，主动重新获取 Page + Frame；
# 3. 后续能源类型 / 查询 / 导出全部使用“新 Frame”；
# 4. 如果日期切换导致旧 Frame detach，不再继续操作旧对象。
# ============================================================

def process_one_day(
    context,
    page,
    frame,
    target_date
):

    # --------------------------------------------------------
    # 设置日期
    # --------------------------------------------------------

    select_date(
        frame,
        target_date
    )

    # --------------------------------------------------------
    # 关键修复：
    # 日期选择可能让原 Frame 被 Chromium detach。
    # 所以这里必须重新获取业务 Frame。
    # --------------------------------------------------------

    page, frame = (
        reacquire_business_frame_after_date_change(
            context,
            target_date
        )
    )

    # --------------------------------------------------------
    # 确认能源类型
    # --------------------------------------------------------

    set_energy_type(
        frame
    )

    # --------------------------------------------------------
    # 查询
    # --------------------------------------------------------

    query_data(
        frame
    )

    # --------------------------------------------------------
    # 导出
    # --------------------------------------------------------

    target_file = export_data(
        page,
        frame,
        target_date
    )

    print()
    print(
        f"🎉 {target_date} 完成"
    )

    return target_file, page, frame


# ============================================================
# 异常时等待用户
#
# 防止：
# “页面弹出来 -> 报错 -> Edge 立即关闭”
#
# ============================================================

def pause_before_close():

    print()
    print("=" * 80)
    print("⚠️ 程序暂时不会自动关闭 Edge")
    print("=" * 80)
    print()
    print(
        "请检查当前 Edge 页面状态。"
    )
    print(
        "确认不再需要浏览器后，再回到终端按 Enter 结束。"
    )

    try:

        input(
            "\n按 Enter 结束程序..."
        )

    except EOFError:

        pass


# ============================================================
# 主程序
# ============================================================

def main():

    dates = generate_dates(
        START_DATE,
        END_DATE
    )

    print()
    print("=" * 80)
    print(
        "江苏电力交易平台"
    )
    print(
        f"{PROGRAM_NAME} —— 批量导出程序"
    )
    print("=" * 80)

    print()
    print(
        f"开始日期：{START_DATE}"
    )

    print(
        f"结束日期：{END_DATE}"
    )

    print(
        f"共计：{len(dates)} 天"
    )

    print()
    print(
        "能源类型："
        f"{ENERGY_TYPE}"
    )

    print()
    print(
        "下载目录："
    )

    print(
        DOWNLOAD_DIR
    )

    print()
    print(
        "日期列表："
    )

    print(
        "  "
        + "、".join(dates)
    )

    print()
    print("=" * 80)

    success_dates = []
    failed_dates = []

    with sync_playwright() as p:

        # ====================================================
        # 启动 Edge
        # ====================================================

        print()
        print(
            "正在启动 Edge..."
        )

        try:

            context = launch_edge(p)

        except Exception as e:

            print()
            print(
                "❌ Edge 启动失败"
            )

            print(
                repr(e)
            )

            return

        # ====================================================
        # 获取 Page
        # ====================================================

        try:

            page = get_live_page(
                context
            )

            print(
                f"当前使用 Page：{page.url}"
            )

        except Exception:

            print(
                "当前没有 Page，创建新 Page..."
            )

            page = context.new_page()

        # ====================================================
        # 打开平台
        # ====================================================

        print()
        print(
            "正在打开江苏电力交易平台..."
        )

        try:

            # 如果当前 Page 已经是平台页面，
            # 不重复 goto。
            current_url = page.url or ""

            if "jspec.com.cn" not in current_url:

                page.goto(
                    START_URL,
                    wait_until="domcontentloaded",
                    timeout=60000
                )

            print(
                f"当前平台页面：{page.url}"
            )

        except Exception as e:

            print()
            print(
                "⚠️ 打开平台时出现异常："
            )

            print(
                repr(e)
            )

            print_page_status(
                context
            )

            pause_before_close()

            return

        # ====================================================
        # 等待业务页面
        # ====================================================

        try:

            page, frame = wait_for_target_frame(
                context
            )

            wait_for_business_page(
                frame
            )

        except Exception as e:

            print()
            print(
                f"❌ 无法进入【{PROGRAM_NAME}】业务页面"
            )

            print(
                f"错误类型："
                f"{type(e).__name__}"
            )

            print(
                f"错误信息：{e}"
            )

            print_page_status(
                context
            )

            # ------------------------------------------------
            # 重要：
            # 不再让 Edge 直接关闭
            # ------------------------------------------------

            pause_before_close()

            return

        # ====================================================
        # 日期循环
        # ====================================================

        for index, target_date in enumerate(
            dates,
            start=1
        ):

            print()
            print()
            print(
                "#" * 80
            )

            print(
                f"开始处理：{target_date}"
            )

            print(
                f"进度："
                f"{index}/{len(dates)}"
            )

            print(
                "#" * 80
            )

            completed = False

            # ------------------------------------------------
            # 当前日期重试
            # ------------------------------------------------

            for retry in range(
                1,
                MAX_RETRY_PER_DAY + 1
            ):

                print()

                if retry > 1:

                    print(
                        f"🔁 第 {retry}/"
                        f"{MAX_RETRY_PER_DAY} 次尝试"
                    )

                try:

                    # ========================================
                    # 重新获取业务 Frame
                    # ========================================

                    page, frame = (
                        wait_for_target_frame(
                            context
                        )
                    )

                    wait_for_business_page(
                        frame
                    )

                    # ========================================
                    # 执行当天任务
                    # ========================================

                    result = process_one_day(
                        context,
                        page,
                        frame,
                        target_date
                    )

                    # process_one_day() 返回日期切换后的最新
                    # Page + Frame，供下一次操作使用。
                    _, page, frame = result

                    success_dates.append(
                        target_date
                    )

                    completed = True

                    print()
                    print(
                        "ℹ️ 当前日期导出完成，"
                        "保持现有 Edge 会话继续下一天。"
                    )

                    break

                # =================================================
                # Playwright 超时
                # =================================================

                except PlaywrightTimeoutError as e:

                    print()
                    print(
                        f"⚠️ {target_date} 操作超时"
                    )

                    print(
                        repr(e)
                    )

                    if retry < MAX_RETRY_PER_DAY:

                        print()
                        print(
                            "🔄 保持当前 Edge，"
                            "重新获取业务 Frame 后重试..."
                        )

                        # 等待页面/iframe 完成重建后再尝试
                        time.sleep(3)

                        try:
                            page, frame = recover_business_page_and_frame(
                                context,
                                target_date=None,
                                timeout=30
                            )
                        except Exception as recover_error:
                            print(
                                "⚠️ 业务页面恢复失败："
                                f"{type(recover_error).__name__}: "
                                f"{recover_error}"
                            )

                # =================================================
                # 其他异常
                # =================================================

                except Exception as e:

                    print()
                    print(
                        f"⚠️ {target_date} 处理失败"
                    )

                    print(
                        f"错误类型："
                        f"{type(e).__name__}"
                    )

                    print(
                        f"错误信息：{e}"
                    )

                    # -----------------------------------------
                    # 检查当前 Edge
                    # -----------------------------------------

                    try:

                        print_page_status(
                            context
                        )

                    except Exception:

                        pass

                    if retry < MAX_RETRY_PER_DAY:

                        print()
                        print(
                            "🔄 重新获取 Page / "
                            "业务 Frame 后重试..."
                        )

                        # TargetClosed / Frame detach 后，
                        # 给 Chromium 和业务 iframe 一点时间重建。
                        time.sleep(3)

                        try:
                            page, frame = recover_business_page_and_frame(
                                context,
                                target_date=None,
                                timeout=30
                            )
                        except Exception as recover_error:
                            print(
                                "⚠️ 业务页面恢复失败："
                                f"{type(recover_error).__name__}: "
                                f"{recover_error}"
                            )

            # ------------------------------------------------
            # 当天最终失败
            # ------------------------------------------------

            if not completed:

                failed_dates.append(
                    target_date
                )

                print()
                print(
                    f"❌ {target_date} 最终失败"
                )

        # ====================================================
        # 最终统计
        # ====================================================

        print()
        print()

        print(
            "=" * 80
        )

        print(
            f"{PROGRAM_NAME} 批量导出完成"
        )

        print(
            "=" * 80
        )

        print()

        print(
            f"成功："
            f"{len(success_dates)} 天"
        )

        print(
            f"失败："
            f"{len(failed_dates)} 天"
        )

        # ----------------------------------------------------
        # 成功日期
        # ----------------------------------------------------

        if success_dates:

            print()
            print(
                "✅ 成功日期："
            )

            for date in success_dates:

                print(
                    f"    {date}"
                )

        # ----------------------------------------------------
        # 失败日期
        # ----------------------------------------------------

        if failed_dates:

            print()
            print(
                "❌ 失败日期："
            )

            for date in failed_dates:

                print(
                    f"    {date}"
                )

        print()
        print(
            "文件目录："
        )

        print(
            DOWNLOAD_DIR
        )

        print()
        print(
            "=" * 80
        )

        print(
            "程序结束"
        )

        print(
            "=" * 80
        )

        # ----------------------------------------------------
        # 全部完成以后关闭 Edge
        # ----------------------------------------------------

        try:

            context.close()

        except Exception:

            pass


# ============================================================
# 程序入口
# ============================================================

if __name__ == "__main__":

    try:

        main()

    except KeyboardInterrupt:

        print()
        print()
        print(
            "=" * 80
        )

        print(
            "⚠️ 用户手动中断程序"
        )

        print(
            "=" * 80
        )

    except Exception as e:

        print()
        print()

        print(
            "=" * 80
        )

        print(
            "❌ 程序发生未处理异常"
        )

        print(
            "=" * 80
        )

        print(
            f"{type(e).__name__}: {e}"
        )

        print()

        # ----------------------------------------------------
        # 顶层异常时也不要立即关闭浏览器
        # ----------------------------------------------------

        print(
            "程序发生异常。"
        )

        print(
            "如果 Edge 仍然打开，请先检查页面状态。"
        )

        try:

            input(
                "\n按 Enter 结束..."
            )

        except EOFError:

            pass