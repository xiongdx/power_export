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

# ------------------------------------------------------------
# 程序名称
#
# 以后如果要批量导出其他数据，只需要修改这里即可。
#
# 例如：
# PROGRAM_NAME = "短期系统负荷预测"
# PROGRAM_NAME = "统调风光功率预测"
# PROGRAM_NAME = "非市场化储能发电计划"
# ------------------------------------------------------------

PROGRAM_NAME = "短期系统负荷预测"


# Edge 用户配置目录
PROFILE_DIR = Path(
    r"D:\power_export\edge_profile"
)


# 江苏电力交易平台
START_URL = "https://www.jspec.com.cn/#/dashboard"


# ------------------------------------------------------------
# 目标 iframe URL 关键词
#
# 注意：
# 这个不是页面显示名称。
#
# 它是网站内部 iframe URL 中用于定位业务页面的关键词。
#
# 如果以后换成其他业务页面，需要根据实际 iframe URL
# 修改这个值。
# ------------------------------------------------------------

TARGET_KEYWORD = "spotUnitShortSystemLoadForecast"


# ------------------------------------------------------------
# 日期范围
# ------------------------------------------------------------

START_DATE = "2026-12-10"
END_DATE = "2026-12-20"


# ------------------------------------------------------------
# 下载目录
# ------------------------------------------------------------

DOWNLOAD_DIR = Path(
    r"E:\Project\VSCodeProject\power_export\downloads"
)


# ------------------------------------------------------------
# 等待目标 iframe 最大时间
# ------------------------------------------------------------

FRAME_TIMEOUT = 300


# ------------------------------------------------------------
# 等待业务页面元素最大时间
# ------------------------------------------------------------

PAGE_ELEMENT_TIMEOUT = 30


# ------------------------------------------------------------
# 等待查询结果最大时间
# ------------------------------------------------------------

QUERY_TIMEOUT = 60


# ------------------------------------------------------------
# 等待下载最大时间
# ------------------------------------------------------------

DOWNLOAD_TIMEOUT = 60


# ------------------------------------------------------------
# 某一天失败后最多重新尝试次数
# ------------------------------------------------------------

MAX_RETRY_PER_DAY = 2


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
# 获取当前仍然存活的 Page
#
# 注意：
# 不再简单地认为 pages[0] 永远是正确 Page。
# 每次操作前都重新寻找一个没有关闭的 Page。
# ============================================================

def get_live_page(context):

    try:

        pages = context.pages

    except Exception as e:

        raise RuntimeError(
            f"无法获取 Edge 页面列表：{e}"
        )

    for page in pages:

        try:

            if not page.is_closed():

                return page

        except Exception:

            continue

    raise RuntimeError(
        "Edge 中没有找到仍然打开的 Page"
    )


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
# 等待目标 iframe
# ============================================================

def wait_for_target_frame(page):

    print()
    print("=" * 80)

    print(
        f"程序正在等待“{PROGRAM_NAME}”页面..."
    )

    print("=" * 80)

    print()
    print("如果还没有进入页面，请在 Edge 中操作：")
    print()
    print("    江苏省内现货")
    print("        ↓")
    print("    事前信息披露")
    print(
        f"        ↓\n"
        f"    {PROGRAM_NAME}"
    )
    print()

    start_time = time.time()

    last_signature = None

    while True:

        # ----------------------------------------------------
        # 这里只检查当前传入的 Page。
        #
        # 如果真的关闭，会抛出异常。
        # 但是不会因为 iframe 重建而认为 Edge 关闭。
        # ----------------------------------------------------

        if page.is_closed():

            raise RuntimeError(
                "当前 Page 确实已经关闭"
            )

        try:

            iframe_count = page.locator(
                "iframe"
            ).count()

            frames_info = []

            for i in range(iframe_count):

                iframe = page.locator(
                    "iframe"
                ).nth(i)

                try:

                    src = iframe.get_attribute(
                        "src"
                    ) or ""

                    iframe_id = iframe.get_attribute(
                        "id"
                    ) or ""

                    class_name = iframe.get_attribute(
                        "class"
                    ) or ""

                    visible = iframe.is_visible()

                    frames_info.append(
                        (
                            src,
                            iframe_id,
                            class_name,
                            visible
                        )
                    )

                except Exception:

                    continue

            signature = tuple(
                frames_info
            )

            # ------------------------------------------------
            # iframe 发生变化时打印
            # ------------------------------------------------

            if signature != last_signature:

                print()
                print(
                    "🔄 检测到 iframe 发生变化！"
                )

                print()

                print("=" * 80)

                elapsed = (
                    time.time()
                    - start_time
                )

                print(
                    f"📌 监控时间：{elapsed:.1f} 秒"
                )

                print(
                    "页面 URL："
                )

                try:

                    print(
                        f"    {page.url}"
                    )

                except Exception:

                    print(
                        "    <无法获取 URL>"
                    )

                print()

                print(
                    f"iframe 数量：{iframe_count}"
                )

                print()

                for i, info in enumerate(
                    frames_info
                ):

                    (
                        src,
                        iframe_id,
                        class_name,
                        visible
                    ) = info

                    print(
                        f"iframe[{i}]"
                    )

                    print(
                        f"  src      : {src}"
                    )

                    print(
                        f"  id       : {iframe_id}"
                    )

                    print(
                        f"  class    : {class_name}"
                    )

                    print(
                        f"  visible  : {visible}"
                    )

                    print()

                print("=" * 80)

                last_signature = signature

            # ------------------------------------------------
            # 寻找目标 iframe
            # ------------------------------------------------

            for i in range(
                iframe_count
            ):

                iframe = page.locator(
                    "iframe"
                ).nth(i)

                try:

                    src = (
                        iframe.get_attribute(
                            "src"
                        )
                        or ""
                    )

                    if (
                        TARGET_KEYWORD
                        not in src
                    ):

                        continue

                    visible = iframe.is_visible()

                    if not visible:

                        continue

                    print()
                    print("=" * 80)

                    print(
                        f"🎯 找到【{PROGRAM_NAME}】iframe"
                    )

                    print("=" * 80)

                    print()

                    print(
                        f"src     : {src}"
                    )

                    print(
                        "id      : "
                        f"{iframe.get_attribute('id')}"
                    )

                    print(
                        "visible : "
                        f"{iframe.is_visible()}"
                    )

                    # ------------------------------------------------
                    # 直接从当前 iframe 获取 Frame。
                    #
                    # 注意：
                    # 不把这个 Frame 长时间保存。
                    # 下一天会重新调用本函数获取新的 Frame。
                    # ------------------------------------------------

                    frame = iframe.content_frame

                    if frame is None:

                        raise RuntimeError(
                            "目标 iframe 已找到，但 content_frame 为空"
                        )

                    return frame

                except Exception:

                    continue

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
                f"等待【{PROGRAM_NAME}】iframe 超时"
            )

        time.sleep(0.5)


# ============================================================
# 等待业务页面元素
# ============================================================

def wait_for_business_page(frame):

    print()
    print(
        f"正在等待“{PROGRAM_NAME}”业务页面元素..."
    )

    start = time.time()

    while True:

        try:

            date_count = frame.locator(
                'input[placeholder="选择日期"]'
            ).count()

            query_count = frame.get_by_role(
                "button",
                name="查 询"
            ).count()

            export_count = frame.get_by_role(
                "button",
                name="导 出"
            ).count()

            elapsed = int(
                time.time()
                - start
            )

            if elapsed <= 3:

                print(
                    f"第 {elapsed + 1:02d} 秒："
                    f"日期={date_count} "
                    f"查询={query_count} "
                    f"导出={export_count}"
                )

            if (
                date_count > 0
                and query_count > 0
                and export_count > 0
            ):

                print()
                print(
                    "✅ 业务页面加载完成"
                )

                return True

        except Exception:

            pass

        if (
            time.time()
            - start
            > PAGE_ELEMENT_TIMEOUT
        ):

            raise TimeoutError(
                f"“{PROGRAM_NAME}”业务页面元素加载超时"
            )

        time.sleep(0.5)


# ============================================================
# 获取日期输入框
# ============================================================

def get_date_input(frame):

    return frame.locator(
        'input[placeholder="选择日期"]'
    ).first


# ============================================================
# 读取日期选择器当前年月
# ============================================================

def get_picker_year_month(picker):

    # --------------------------------------------------------
    # 优先读取 header label
    # --------------------------------------------------------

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

        header_text = ""

    # --------------------------------------------------------
    # 如果 header 没拿到内容，使用整个 picker 文本
    # --------------------------------------------------------

    if not header_text:

        try:

            header_text = picker.inner_text()

        except Exception:

            header_text = ""

    # --------------------------------------------------------
    # 兼容：
    #
    # 2026年10月
    # 2026 年 10 月
    # 2026-10
    # 2026/10
    # --------------------------------------------------------

    year_match = re.search(
        r"(20\d{2})\s*[年\-\/\.]?",
        header_text
    )

    month_match = re.search(
        r"(?:年\s*)?(\d{1,2})\s*月",
        header_text
    )

    # --------------------------------------------------------
    # 如果中文月份没有匹配，尝试 YYYY-MM
    # --------------------------------------------------------

    if (
        year_match
        and not month_match
    ):

        ym_match = re.search(
            r"(20\d{2})\s*[-\/]\s*(\d{1,2})",
            header_text
        )

        if ym_match:

            current_year = int(
                ym_match.group(1)
            )

            current_month = int(
                ym_match.group(2)
            )

            return (
                current_year,
                current_month
            )

    if (
        year_match
        and month_match
    ):

        current_year = int(
            year_match.group(1)
        )

        current_month = int(
            month_match.group(1)
        )

        return (
            current_year,
            current_month
        )

    # --------------------------------------------------------
    # 最后尝试整个 picker 中的文本
    # --------------------------------------------------------

    full_text = header_text

    match = re.search(
        r"(20\d{2}).{0,10}?(\d{1,2})\s*月",
        full_text
    )

    if match:

        return (
            int(match.group(1)),
            int(match.group(2))
        )

    raise RuntimeError(
        "无法识别日期选择器当前年月："
        f"{header_text!r}"
    )


# ============================================================
# 选择日期
# ============================================================

def select_date(frame, target_date):

    print()
    print("=" * 80)

    print(
        f"📅 选择日期：{target_date}"
    )

    print("=" * 80)

    # --------------------------------------------------------
    # 日期输入框
    # --------------------------------------------------------

    date_input = get_date_input(
        frame
    )

    date_input.wait_for(
        state="visible",
        timeout=10000
    )

    date_input.click()

    print(
        "✅ 日期选择器已打开"
    )

    target_dt = datetime.strptime(
        target_date,
        "%Y-%m-%d"
    )

    target_year = target_dt.year
    target_month = target_dt.month
    target_day = target_dt.day

    # --------------------------------------------------------
    # 关键修复：
    #
    # 不使用：
    #
    # .filter(visible=True)
    #
    # 使用：
    #
    # .locator(":visible")
    # --------------------------------------------------------

    picker = frame.locator(
        ".el-date-picker:visible"
    ).first

    picker.wait_for(
        state="visible",
        timeout=10000
    )

    # --------------------------------------------------------
    # 定位目标年月
    # --------------------------------------------------------

    for _ in range(24):

        (
            current_year,
            current_month
        ) = get_picker_year_month(
            picker
        )

        print(
            "当前显示月份："
            f"{current_year}-{current_month:02d}"
        )

        # ----------------------------------------------------
        # 已经是目标月份
        # ----------------------------------------------------

        if (
            current_year == target_year
            and current_month == target_month
        ):

            print(
                f"✅ 已定位到 "
                f"{target_year}-{target_month:02d}"
            )

            break

        # ----------------------------------------------------
        # 计算月份位置
        # ----------------------------------------------------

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

        # ----------------------------------------------------
        # 上个月
        # ----------------------------------------------------

        if diff < 0:

            button = picker.locator(
                'button[aria-label="上个月"]:visible'
            ).first

            if button.count() == 0:

                raise RuntimeError(
                    "找不到可见的“上个月”按钮"
                )

            button.click()

        # ----------------------------------------------------
        # 下个月
        # ----------------------------------------------------

        else:

            button = picker.locator(
                'button[aria-label="下个月"]:visible'
            ).first

            if button.count() == 0:

                raise RuntimeError(
                    "找不到可见的“下个月”按钮"
                )

            button.click()

        time.sleep(0.2)

    else:

        raise RuntimeError(
            f"无法定位到 {target_date}"
        )

    # --------------------------------------------------------
    # 点击目标日期
    #
    # 先限定：
    #
    # 1. available
    # 2. 当前月份
    # 3. 可见
    #
    # 这样不会误点上月 / 下月日期。
    # --------------------------------------------------------

    day_text = str(
        target_day
    )

    candidates = picker.locator(
        "td.available"
    ).locator(
        ":visible"
    )

    valid_days = []

    count = candidates.count()

    for i in range(count):

        td = candidates.nth(i)

        try:

            classes = (
                td.get_attribute(
                    "class"
                )
                or ""
            )

            # 排除上个月
            if "prev-month" in classes:

                continue

            # 排除下个月
            if "next-month" in classes:

                continue

            # ------------------------------------------------
            # 使用 inner_text 精确匹配日期数字。
            # ------------------------------------------------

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
    # 点击日期
    # --------------------------------------------------------

    valid_days[0].click()

    print(
        f"✅ 已选择 {target_day} 号"
    )

    time.sleep(0.3)

    # --------------------------------------------------------
    # 有些 Element UI 日期选择器有确定按钮
    # --------------------------------------------------------

    try:

        confirm_button = picker.locator(
            'button:has-text("确定"):visible'
        ).first

        if confirm_button.count() > 0:

            confirm_button.click()

            print(
                "✅ 已点击“确定”"
            )

    except Exception:

        print(
            "ℹ️ 没有可见“确定”按钮，"
            "继续验证日期输入框。"
        )

    # --------------------------------------------------------
    # 验证输入框
    # --------------------------------------------------------

    time.sleep(0.3)

    value = date_input.input_value()

    print()
    print(
        f"日期输入框：{value}"
    )

    if value != target_date:

        raise RuntimeError(
            "日期设置失败："
            f"期望 {target_date}，"
            f"实际 {value}"
        )

    print(
        f"✅ 日期设置成功：{target_date}"
    )


# ============================================================
# 查询
# ============================================================

def query_data(frame):

    print()
    print(
        f"🔍 点击“查 询”..."
    )

    query_button = frame.get_by_role(
        "button",
        name="查 询"
    ).locator(
        ":visible"
    ).first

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

            # ------------------------------------------------
            # 正常情况下应该有 96 行
            # ------------------------------------------------

            if count >= 96:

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

    if target_file.exists():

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

    # --------------------------------------------------------
    # 获取导出按钮
    # --------------------------------------------------------

    export_button = frame.get_by_role(
        "button",
        name="导 出"
    ).locator(
        ":visible"
    ).first

    export_button.wait_for(
        state="visible",
        timeout=10000
    )

    print(
        "正在点击“导 出”..."
    )

    # --------------------------------------------------------
    # 根据 PROGRAM_NAME 自动生成文件名
    #
    # 例如：
    #
    # 短期系统负荷预测_2026-07-28.xls
    #
    # 如果以后修改：
    #
    # PROGRAM_NAME = "统调风光功率预测"
    #
    # 自动变成：
    #
    # 统调风光功率预测_2026-07-28.xls
    # --------------------------------------------------------

    target_file = (
        DOWNLOAD_DIR
        / f"{PROGRAM_NAME}_{target_date}.xls"
    )

    # --------------------------------------------------------
    # 每次都重新下载。
    #
    # 不再跳过已经存在的文件。
    # 如果存在旧文件，先删除。
    # --------------------------------------------------------

    remove_old_file(
        target_file
    )

    # --------------------------------------------------------
    # 等待下载
    # --------------------------------------------------------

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

    # --------------------------------------------------------
    # 保存真实 .xls 文件
    # --------------------------------------------------------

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
# ============================================================

def process_one_day(
    page,
    frame,
    target_date
):

    # --------------------------------------------------------
    # 选择日期
    # --------------------------------------------------------

    select_date(
        frame,
        target_date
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

    return target_file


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
        f"程序名称：{PROGRAM_NAME}"
    )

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

            context = launch_edge(
                p
            )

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

        except Exception:

            print(
                "当前没有 Page，创建新 Page..."
            )

            page = context.new_page()

        # ====================================================
        # 打开网站
        # ====================================================

        print()
        print(
            "正在打开江苏电力交易平台..."
        )

        try:

            page.goto(
                START_URL,
                wait_until="domcontentloaded"
            )

        except Exception as e:

            print()
            print(
                "⚠️ 打开平台时出现异常："
            )

            print(
                repr(e)
            )

        # ====================================================
        # 等待用户进入业务页面
        # ====================================================

        try:

            frame = wait_for_target_frame(
                page
            )

            wait_for_business_page(
                frame
            )

        except Exception as e:

            print()
            print(
                f"❌ 无法进入“{PROGRAM_NAME}”业务页面"
            )

            print(
                repr(e)
            )

            print_page_status(
                context
            )

            return

        # ====================================================
        # 开始日期循环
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
                f"业务类型：{PROGRAM_NAME}"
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
            # 当前日期最多重试两次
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
                    # 重要：
                    #
                    # 每次尝试重新获取 live page
                    #
                    # 但不会因为一天完成就重启 Edge。
                    # ========================================

                    page = get_live_page(
                        context
                    )

                    # ========================================
                    # 重新获取业务 iframe
                    #
                    # iframe 可能被 SPA 重建。
                    # 所以不要长期使用旧 frame。
                    # ========================================

                    frame = wait_for_target_frame(
                        page
                    )

                    wait_for_business_page(
                        frame
                    )

                    # ========================================
                    # 执行当天任务
                    # ========================================

                    process_one_day(
                        page,
                        frame,
                        target_date
                    )

                    success_dates.append(
                        target_date
                    )

                    completed = True

                    # ========================================
                    # 关键：
                    #
                    # 导出完成以后不检查：
                    #
                    # page.is_closed()
                    #
                    # 不重启 Edge。
                    # ========================================

                    print()
                    print(
                        f"ℹ️ {PROGRAM_NAME} "
                        "当前日期导出完成，"
                        "保持现有 Edge 会话继续下一天。"
                    )

                    break

                # =================================================
                # Playwright 超时
                # =================================================

                except PlaywrightTimeoutError as e:

                    print()
                    print(
                        f"⚠️ {target_date} "
                        f"“{PROGRAM_NAME}”操作超时"
                    )

                    print(
                        repr(e)
                    )

                    if retry < MAX_RETRY_PER_DAY:

                        print()
                        print(
                            "🔄 保持当前 Edge 不变，"
                            "重新获取业务 iframe 后重试"
                        )

                        time.sleep(1)

                # =================================================
                # 其他异常
                # =================================================

                except Exception as e:

                    print()
                    print(
                        f"⚠️ {target_date} "
                        f"“{PROGRAM_NAME}”处理失败"
                    )

                    print(
                        f"错误类型："
                        f"{type(e).__name__}"
                    )

                    print(
                        f"错误信息：{e}"
                    )

                    # ------------------------------------------------
                    # 只有明确发现 Page 不存在时才报告。
                    #
                    # 不再根据某一次操作异常就重启 Edge。
                    # ------------------------------------------------

                    try:

                        live_page = get_live_page(
                            context
                        )

                        print()
                        print(
                            "ℹ️ Edge 当前仍有打开的 Page："
                        )

                        print(
                            live_page.url
                        )

                    except Exception:

                        print()
                        print(
                            "⚠️ 当前没有可用 Page"
                        )

                    if retry < MAX_RETRY_PER_DAY:

                        print()
                        print(
                            "🔄 保持当前 Edge，"
                            "重新获取 Page / iframe 后重试..."
                        )

                        time.sleep(1)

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
            "批量导出完成"
        )

        print(
            "=" * 80
        )

        print()

        print(
            f"业务类型：{PROGRAM_NAME}"
        )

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
        # 程序全部结束后才关闭 Edge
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