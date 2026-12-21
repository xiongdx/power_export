from pathlib import Path
from playwright.sync_api import sync_playwright
import time
import re


# ============================================================
# 配置
# ============================================================

PROFILE_DIR = Path(r"D:\power_export\edge_profile")

START_URL = "https://www.jspec.com.cn/#/dashboard"

TARGET_KEYWORD = "spotUnitShortSystemLoadForecast"

# 本次测试日期
TEST_DATE = "2026-09-01"

# 下载目录
DOWNLOAD_DIR = Path(
    r"E:\Project\VSCodeProject\power_export\downloads"
)


# ============================================================
# 获取当前页面所有 iframe 的真实 DOM 信息
# ============================================================

def get_iframe_info(page):

    result = []

    try:

        iframes = page.locator("iframe")

        count = iframes.count()

        for i in range(count):

            iframe = iframes.nth(i)

            try:
                src = iframe.get_attribute("src")
            except Exception:
                src = None

            try:
                iframe_id = iframe.get_attribute("id")
            except Exception:
                iframe_id = None

            try:
                class_name = iframe.get_attribute("class")
            except Exception:
                class_name = None

            try:
                visible = iframe.is_visible()
            except Exception:
                visible = False

            result.append({
                "index": i,
                "src": src,
                "id": iframe_id,
                "class": class_name,
                "visible": visible,
            })

    except Exception as e:

        print()
        print("读取 iframe 时发生异常：")
        print(e)

    return result


# ============================================================
# 打印 iframe
# ============================================================

def print_iframes(page, reason=""):

    print()
    print("=" * 80)

    if reason:
        print(f"📌 {reason}")

    print("页面 URL：")
    print(f"    {page.url}")

    infos = get_iframe_info(page)

    print()
    print(f"iframe 数量：{len(infos)}")

    for item in infos:

        print()
        print(f"iframe[{item['index']}]")

        print(f"  src      : {item['src']}")
        print(f"  id       : {item['id']}")
        print(f"  class    : {item['class']}")
        print(f"  visible  : {item['visible']}")

    print("=" * 80)


# ============================================================
# 查找目标 iframe
# ============================================================

def find_target_iframe(page):

    infos = get_iframe_info(page)

    for item in infos:

        src = item["src"] or ""

        if TARGET_KEYWORD.lower() in src.lower():

            return item

    return None


# ============================================================
# 找到目标业务页面
# ============================================================

def wait_for_business_frame(page, timeout=300):

    print()
    print("=" * 80)
    print("程序正在实时等待“短期系统负荷预测”页面...")
    print("=" * 80)

    print()
    print("现在请在 Edge 中操作：")
    print()
    print("    江苏省内现货")
    print("        ↓")
    print("    事前信息披露")
    print("        ↓")
    print("    短期系统负荷预测")
    print()
    print("⚠️ 不需要按 Enter")
    print()

    last_state = None

    start_time = time.time()

    while True:

        elapsed = time.time() - start_time

        if elapsed > timeout:

            print()
            print()
            print("=" * 80)
            print(f"❌ {timeout} 秒内没有检测到目标 iframe")
            print("=" * 80)

            print_iframes(
                page,
                "最终 iframe 状态"
            )

            return None

        infos = get_iframe_info(page)

        current_state = tuple(
            (
                item["src"],
                item["id"],
                item["class"],
                item["visible"]
            )
            for item in infos
        )

        if current_state != last_state:

            print()
            print()
            print("🔄 检测到 iframe 发生变化！")

            print_iframes(
                page,
                f"监控时间：{elapsed:.1f} 秒"
            )

            last_state = current_state

        target = find_target_iframe(page)

        if target:

            print()
            print()
            print("=" * 80)
            print("🎯 找到目标 iframe！")
            print("=" * 80)

            print()
            print("iframe 信息：")

            print(f"  index   : {target['index']}")
            print(f"  src     : {target['src']}")
            print(f"  id      : {target['id']}")
            print(f"  class   : {target['class']}")
            print(f"  visible : {target['visible']}")

            try:

                iframe_locator = page.locator(
                    "iframe"
                ).nth(
                    target["index"]
                )

                frame_locator = iframe_locator.content_frame

            except Exception as e:

                print()
                print("获取 FrameLocator 失败：")
                print(e)

                time.sleep(1)
                continue

            if frame_locator is None:

                print()
                print("⚠️ iframe 已找到，但是 content_frame 暂时不可用。")

                time.sleep(1)
                continue

            # ------------------------------------------------
            # 等待业务元素
            # ------------------------------------------------

            print()
            print("正在等待【短期系统负荷预测】页面加载...")

            for i in range(30):

                try:

                    date_input = frame_locator.locator(
                        'input[placeholder="选择日期"]'
                    )

                    buttons = frame_locator.locator(
                        "button"
                    )

                    button_count = buttons.count()

                    query_count = 0
                    export_count = 0

                    for j in range(button_count):

                        try:

                            text = buttons.nth(
                                j
                            ).inner_text().strip()

                            if "查 询" in text:
                                query_count += 1

                            if "导 出" in text:
                                export_count += 1

                        except Exception:
                            pass

                    print(
                        f"\r第 {i + 1:02d} 秒："
                        f"日期输入框={date_input.count()} "
                        f"查询按钮={query_count} "
                        f"导出按钮={export_count}",
                        end=""
                    )

                    if (
                        date_input.count() > 0
                        and query_count > 0
                        and export_count > 0
                    ):

                        print()

                        print()
                        print("=" * 80)
                        print("✅ 成功进入【短期系统负荷预测】页面！")
                        print("=" * 80)

                        return frame_locator

                except Exception as e:

                    print(
                        f"\r检查业务页面失败：{e}",
                        end=""
                    )

                time.sleep(1)

            print()

            print()
            print("⚠️ 找到了目标 iframe，但是业务页面没有完全加载。")

            return None

        time.sleep(0.5)


# ============================================================
# 获取按钮
# ============================================================

def find_button(frame_locator, text):

    buttons = frame_locator.locator("button")

    count = buttons.count()

    for i in range(count):

        try:

            button = buttons.nth(i)

            button_text = button.inner_text().strip()

            if text in button_text and button.is_visible():

                return button

        except Exception:
            pass

    return None


# ============================================================
# 打印日期选择器当前状态
# ============================================================

def print_date_picker(frame_locator):

    print()
    print("=" * 80)
    print("📅 当前日期选择器 DOM 信息")
    print("=" * 80)

    try:

        # Element UI 日期选择器
        picker = frame_locator.locator(
            ".el-picker-panel"
        ).filter(
            has=frame_locator.locator(
                ".el-date-picker"
            )
        )

        print(
            f".el-picker-panel 数量：{picker.count()}"
        )

    except Exception:
        pass

    # --------------------------------------------------------
    # 所有可见日期选择器
    # --------------------------------------------------------

    try:

        panels = frame_locator.locator(
            ".el-picker-panel"
        )

        for i in range(panels.count()):

            panel = panels.nth(i)

            if not panel.is_visible():
                continue

            print()
            print(f"可见 picker panel[{i}]")

            try:
                print(
                    "文本：",
                    panel.inner_text()[:2000]
                )
            except Exception:
                pass

    except Exception as e:

        print("读取日期选择器失败：", e)


# ============================================================
# 获取日期选择器当前年月
# ============================================================

def get_picker_year_month(frame_locator):

    # Element UI：

    # .el-date-picker__header-label

    labels = frame_locator.locator(
        ".el-date-picker__header-label"
    )

    visible_labels = []

    for i in range(labels.count()):

        try:

            label = labels.nth(i)

            if label.is_visible():

                text = label.inner_text().strip()

                if text:
                    visible_labels.append(text)

        except Exception:
            pass

    return visible_labels


# ============================================================
# 选择目标年月
# ============================================================

def select_year_month(
    frame_locator,
    target_year,
    target_month,
    max_clicks=24
):

    print()
    print(
        f"📅 正在定位日期："
        f"{target_year}-{target_month:02d}"
    )

    # --------------------------------------------------------
    # 尝试读取当前 picker 年月
    # --------------------------------------------------------

    labels = get_picker_year_month(
        frame_locator
    )

    print()

    if labels:

        print("当前日期选择器标题：")

        for label in labels:
            print(f"    {label}")

    else:

        print(
            "⚠️ 暂时无法读取日期选择器年月标题。"
        )

    # --------------------------------------------------------
    # Element UI 月份选择的标准结构
    #
    # .el-date-picker__header
    # .el-picker-panel__icon-btn
    #
    # 常见：
    # 上一年
    # 上一月
    # 下一月
    # 下一年
    # --------------------------------------------------------

    # 先找日期选择器
    picker = frame_locator.locator(
        ".el-date-picker"
    )

    if picker.count() == 0:

        print()
        print("❌ 没有找到 .el-date-picker")

        print_date_picker(
            frame_locator
        )

        return False

    # --------------------------------------------------------
    # 打印 header 按钮
    # --------------------------------------------------------

    print()
    print("日期选择器按钮：")

    header_buttons = picker.locator(
        ".el-picker-panel__icon-btn"
    )

    for i in range(header_buttons.count()):

        try:

            button = header_buttons.nth(i)

            if button.is_visible():

                print(
                    f"    button[{i}] "
                    f"text={repr(button.inner_text())} "
                    f"aria-label={repr(button.get_attribute('aria-label'))}"
                )

        except Exception:
            pass

    # --------------------------------------------------------
    # 首先判断是否已经是目标月份
    # --------------------------------------------------------

    # Element UI 日期选择器通常有：
    #
    # .el-date-picker__header-label
    #
    # 例如：
    # 2026
    # 9月
    #
    # 或：
    # 2026年
    # 9月

    def current_year_month():

        labels = picker.locator(
            ".el-date-picker__header-label"
        )

        texts = []

        for i in range(labels.count()):

            try:

                label = labels.nth(i)

                if label.is_visible():

                    text = label.inner_text().strip()

                    if text:
                        texts.append(text)

            except Exception:
                pass

        combined = " ".join(texts)

        year_match = re.search(
            r"(20\d{2})",
            combined
        )

        month_match = re.search(
            r"(\d{1,2})\s*月",
            combined
        )

        if year_match and month_match:

            return (
                int(year_match.group(1)),
                int(month_match.group(1))
            )

        return None

    # --------------------------------------------------------
    # 尝试读取
    # --------------------------------------------------------

    current = current_year_month()

    print()

    if current:

        print(
            f"当前显示月份："
            f"{current[0]}-{current[1]:02d}"
        )

    else:

        print(
            "⚠️ 无法解析当前年月。"
        )

    # --------------------------------------------------------
    # 如果可以读取年月，则自动翻月份
    # --------------------------------------------------------

    if current:

        current_year, current_month = current

        target_index = (
            target_year * 12
            + target_month
        )

        current_index = (
            current_year * 12
            + current_month
        )

        diff = target_index - current_index

        print(
            f"需要移动月份：{diff}"
        )

        if abs(diff) > max_clicks:

            print()
            print(
                f"❌ 月份跨度太大：{diff}"
            )

            return False

        if diff < 0:

            # 上一个月
            button = picker.locator(
                "button.el-picker-panel__icon-btn.el-icon-arrow-left"
            )

            if button.count() == 0:

                # 备用选择器
                button = picker.locator(
                    ".el-picker-panel__icon-btn"
                ).filter(
                    has_text=""
                ).nth(1)

            for _ in range(abs(diff)):

                try:

                    button.click()

                except Exception as e:

                    print()
                    print(
                        "❌ 点击上一个月失败：",
                        e
                    )

                    return False

                time.sleep(0.15)

        elif diff > 0:

            # 下一个月
            button = picker.locator(
                "button.el-picker-panel__icon-btn.el-icon-arrow-right"
            )

            if button.count() == 0:

                # 备用方式：
                # 读取所有 header 按钮
                visible_buttons = []

                for i in range(
                    picker.locator(
                        ".el-picker-panel__icon-btn"
                    ).count()
                ):

                    try:

                        b = picker.locator(
                            ".el-picker-panel__icon-btn"
                        ).nth(i)

                        if b.is_visible():
                            visible_buttons.append(b)

                    except Exception:
                        pass

                # Element UI 常见顺序：
                # 上一年、上一月、下一月、下一年
                if len(visible_buttons) >= 4:

                    button = visible_buttons[2]

                else:

                    print()
                    print(
                        "❌ 无法找到“下一月”按钮"
                    )

                    return False

            for _ in range(diff):

                try:

                    button.click()

                except Exception as e:

                    print()
                    print(
                        "❌ 点击下一个月失败：",
                        e
                    )

                    return False

                time.sleep(0.15)

        # ----------------------------------------------------
        # 再次确认月份
        # ----------------------------------------------------

        final_current = current_year_month()

        print()

        if final_current:

            print(
                f"调整后月份："
                f"{final_current[0]}-"
                f"{final_current[1]:02d}"
            )

            if final_current != (
                target_year,
                target_month
            ):

                print()
                print(
                    "❌ 日期选择器月份没有到达目标月份"
                )

                return False

    else:

        print()
        print(
            "⚠️ 无法自动计算月份。"
        )

        print(
            "为了避免误选日期，本次测试停止。"
        )

        print()
        print_date_picker(
            frame_locator
        )

        return False

    return True


# ============================================================
# 点击目标日期
# ============================================================

def select_day(
    frame_locator,
    target_day
):

    print()
    print(
        f"📅 正在点击 {target_day} 号..."
    )

    picker = frame_locator.locator(
        ".el-date-picker"
    )

    # --------------------------------------------------------
    # Element UI 日期表格
    # --------------------------------------------------------

    date_cells = picker.locator(
        "td.available"
    )

    candidates = []

    for i in range(date_cells.count()):

        try:

            cell = date_cells.nth(i)

            if not cell.is_visible():
                continue

            text = cell.inner_text().strip()

            if text == str(target_day):

                candidates.append(cell)

        except Exception:
            pass

    print(
        f"找到可点击的“{target_day}”号候选："
        f"{len(candidates)}"
    )

    if len(candidates) == 0:

        print()
        print(
            f"❌ 没有找到 {target_day} 号"
        )

        print_date_picker(
            frame_locator
        )

        return False

    # --------------------------------------------------------
    # 优先选择当前月份的日期
    #
    # Element UI 对上月/下月日期一般有
    # .prev-month / .next-month
    # --------------------------------------------------------

    real_candidates = []

    for cell in candidates:

        try:

            classes = cell.get_attribute(
                "class"
            ) or ""

            if (
                "prev-month" not in classes
                and "next-month" not in classes
            ):

                real_candidates.append(cell)

        except Exception:
            pass

    if real_candidates:

        target_cell = real_candidates[0]

    else:

        target_cell = candidates[0]

    # --------------------------------------------------------
    # 点击
    # --------------------------------------------------------

    try:

        target_cell.click()

    except Exception as e:

        print()
        print(
            "❌ 点击日期失败：",
            e
        )

        return False

    time.sleep(0.5)

    print(
        f"✅ 已点击 {target_day} 号"
    )

    return True


# ============================================================
# 点击“确定”
# ============================================================

def confirm_date(frame_locator):

    print()
    print("正在确认日期...")

    buttons = frame_locator.locator(
        "button"
    )

    for i in range(buttons.count()):

        try:

            button = buttons.nth(i)

            if not button.is_visible():
                continue

            text = button.inner_text().strip()

            if text == "确定":

                print(
                    f"找到可见“确定”按钮：button[{i}]"
                )

                button.click()

                time.sleep(0.5)

                print(
                    "✅ 日期选择完成"
                )

                return True

        except Exception:
            pass

    print()
    print(
        "⚠️ 没有找到可见的“确定”按钮。"
    )

    # 某些 Element UI 日期选择器选择日期后会直接完成
    # 因此检查输入框值
    try:

        value = frame_locator.locator(
            'input[placeholder="选择日期"]'
        ).input_value()

        print(
            f"当前日期输入框值：{value}"
        )

        if value:

            print(
                "日期输入框已有值，继续执行。"
            )

            return True

    except Exception:
        pass

    return False


# ============================================================
# 选择日期
# ============================================================

def select_date(
    frame_locator,
    date_string
):

    print()
    print("=" * 80)
    print(f"📅 开始选择日期：{date_string}")
    print("=" * 80)

    # --------------------------------------------------------
    # 解析日期
    # --------------------------------------------------------

    year = int(date_string[0:4])
    month = int(date_string[5:7])
    day = int(date_string[8:10])

    # --------------------------------------------------------
    # 找日期输入框
    # --------------------------------------------------------

    date_input = frame_locator.locator(
        'input[placeholder="选择日期"]'
    )

    if date_input.count() == 0:

        print(
            "❌ 找不到日期输入框"
        )

        return False

    if not date_input.first.is_visible():

        print(
            "❌ 日期输入框不可见"
        )

        return False

    # --------------------------------------------------------
    # 点击输入框
    # --------------------------------------------------------

    print()
    print("正在打开日期选择器...")

    try:

        date_input.first.click()

    except Exception as e:

        print(
            "❌ 点击日期输入框失败：",
            e
        )

        return False

    time.sleep(0.5)

    # --------------------------------------------------------
    # 检查 picker
    # --------------------------------------------------------

    picker = frame_locator.locator(
        ".el-date-picker"
    )

    if picker.count() == 0:

        print()
        print(
            "❌ 点击后没有找到 .el-date-picker"
        )

        print_date_picker(
            frame_locator
        )

        return False

    print()
    print("✅ 日期选择器已打开")

    # --------------------------------------------------------
    # 定位年月
    # --------------------------------------------------------

    if not select_year_month(
        frame_locator,
        year,
        month
    ):

        return False

    # --------------------------------------------------------
    # 选择日期
    # --------------------------------------------------------

    if not select_day(
        frame_locator,
        day
    ):

        return False

    # --------------------------------------------------------
    # 点击确定
    # --------------------------------------------------------

    if not confirm_date(
        frame_locator
    ):

        return False

    # --------------------------------------------------------
    # 最终检查输入框
    # --------------------------------------------------------

    time.sleep(0.5)

    try:

        final_value = date_input.first.input_value()

    except Exception:

        final_value = ""

    print()
    print(
        f"日期输入框最终值：{final_value}"
    )

    if date_string in final_value:

        print()
        print(
            f"✅ 日期已经成功设置为 {date_string}"
        )

        return True

    # 有些页面日期显示格式可能是：
    #
    # 2026-09-01
    # 或
    # 2026/09/01
    #
    normalized = (
        final_value
        .replace("/", "-")
        .strip()
    )

    if normalized == date_string:

        print()
        print(
            f"✅ 日期已经成功设置为 {date_string}"
        )

        return True

    print()
    print(
        "⚠️ 日期选择器操作完成，但是输入框值与目标日期不完全一致。"
    )

    print(
        f"目标：{date_string}"
    )

    print(
        f"实际：{final_value}"
    )

    return False


# ============================================================
# 点击查询
# ============================================================

def click_query(frame_locator):

    print()
    print("=" * 80)
    print("🔍 开始查询")
    print("=" * 80)

    button = find_button(
        frame_locator,
        "查 询"
    )

    if button is None:

        print(
            "❌ 没有找到可见的“查 询”按钮"
        )

        return False

    try:

        print(
            "正在点击“查 询”..."
        )

        button.click()

    except Exception as e:

        print(
            "❌ 点击查询失败：",
            e
        )

        return False

    print(
        "✅ 已点击“查 询”"
    )

    return True


# ============================================================
# 等待查询结果
# ============================================================

def wait_for_query_result(
    frame_locator,
    timeout=30
):

    print()
    print("正在等待查询结果...")

    start = time.time()

    last_row_count = -1

    while True:

        elapsed = time.time() - start

        if elapsed > timeout:

            print()
            print(
                f"⚠️ {timeout} 秒内没有确认查询完成。"
            )

            return False

        try:

            # ------------------------------------------------
            # Element UI table
            # ------------------------------------------------

            rows = frame_locator.locator(
                ".el-table__body-wrapper tbody tr"
            )

            row_count = rows.count()

            # ------------------------------------------------
            # 检查 loading
            # ------------------------------------------------

            loading = frame_locator.locator(
                ".el-loading-mask"
            )

            loading_visible = False

            for i in range(loading.count()):

                try:

                    if loading.nth(i).is_visible():

                        loading_visible = True
                        break

                except Exception:
                    pass

            if row_count != last_row_count:

                print()
                print(
                    f"当前表格行数：{row_count}"
                )

                last_row_count = row_count

            if (
                row_count >= 1
                and not loading_visible
            ):

                print()
                print(
                    "✅ 查询结果已经加载"
                )

                # 打印前几行
                print()
                print("查询结果预览：")

                for i in range(
                    min(row_count, 5)
                ):

                    try:

                        text = rows.nth(
                            i
                        ).inner_text().strip()

                        print(
                            f"  [{i + 1}] {text}"
                        )

                    except Exception:
                        pass

                return True

        except Exception:
            pass

        time.sleep(0.5)


# ============================================================
# 导出 Excel
# ============================================================

def export_excel(
    page,
    frame_locator,
    date_string
):

    print()
    print("=" * 80)
    print("📥 开始导出 Excel")
    print("=" * 80)

    button = find_button(
        frame_locator,
        "导 出"
    )

    if button is None:

        print(
            "❌ 没有找到可见的“导 出”按钮"
        )

        return False

    DOWNLOAD_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    save_path = DOWNLOAD_DIR / (
        f"短期系统负荷预测_{date_string}.xlsx"
    )

    # 如果之前测试生成过，删除旧文件
    if save_path.exists():

        try:

            save_path.unlink()

            print()
            print(
                "已删除旧文件：",
                save_path
            )

        except Exception as e:

            print()
            print(
                "⚠️ 删除旧文件失败：",
                e
            )

    print()
    print(
        "目标保存路径："
    )

    print(
        save_path
    )

    try:

        print()
        print(
            "正在点击“导 出”..."
        )

        # ----------------------------------------------------
        # 关键：
        # expect_download 必须挂在 Page 上
        # ----------------------------------------------------

        with page.expect_download(
            timeout=30000
        ) as download_info:

            button.click()

        download = download_info.value

        print()
        print(
            "✅ 浏览器检测到下载："
        )

        print(
            f"  默认文件名：{download.suggested_filename}"
        )

        download.save_as(
            str(save_path)
        )

        print()
        print(
            "✅ Excel 保存成功："
        )

        print(
            save_path
        )

        # ----------------------------------------------------
        # 检查文件
        # ----------------------------------------------------

        if save_path.exists():

            size = save_path.stat().st_size

            print()
            print(
                f"文件大小：{size:,} bytes"
            )

            if size > 0:

                print()
                print(
                    "🎉🎉🎉 导出测试成功！"
                )

                return True

        print()
        print(
            "⚠️ 文件路径存在，但是文件大小异常。"
        )

        return False

    except Exception as e:

        print()
        print("=" * 80)
        print("❌ 导出失败")
        print("=" * 80)

        print()
        print(
            "异常信息："
        )

        print(
            repr(e)
        )

        return False


# ============================================================
# 主程序
# ============================================================

def main():

    print()
    print("=" * 80)
    print("江苏电力交易平台 —— 短期系统负荷预测")
    print("单日导出测试程序")
    print("=" * 80)

    print()
    print(
        f"测试日期：{TEST_DATE}"
    )

    print(
        f"下载目录：{DOWNLOAD_DIR}"
    )

    print()

    with sync_playwright() as p:

        # ----------------------------------------------------
        # 启动持久化 Edge
        # ----------------------------------------------------

        print(
            "正在启动 Edge..."
        )

        context = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR),
            channel="msedge",
            headless=False,
            viewport=None,
            args=[
                "--start-maximized"
            ]
        )

        # ----------------------------------------------------
        # 获取 Page
        # ----------------------------------------------------

        if context.pages:

            page = context.pages[0]

        else:

            page = context.new_page()

        # ----------------------------------------------------
        # 打开平台
        # ----------------------------------------------------

        print()
        print(
            "正在打开江苏电力交易平台..."
        )

        page.goto(
            START_URL,
            wait_until="domcontentloaded",
            timeout=60000
        )

        time.sleep(3)

        # ----------------------------------------------------
        # 等待目标业务 Frame
        # ----------------------------------------------------

        frame_locator = wait_for_business_frame(
            page,
            timeout=300
        )

        if frame_locator is None:

            print()
            print(
                "❌ 无法进入短期系统负荷预测页面。"
            )

            input(
                "\n按 Enter 退出..."
            )

            return

        # ====================================================
        # 第一阶段：
        # 选择日期
        # ====================================================

        if not select_date(
            frame_locator,
            TEST_DATE
        ):

            print()
            print("=" * 80)
            print("❌ 日期选择失败")
            print("=" * 80)

            input(
                "\n按 Enter 退出..."
            )

            return

        # ====================================================
        # 第二阶段：
        # 查询
        # ====================================================

        if not click_query(
            frame_locator
        ):

            print()
            print(
                "❌ 查询按钮点击失败"
            )

            input(
                "\n按 Enter 退出..."
            )

            return

        # ====================================================
        # 第三阶段：
        # 等待数据
        # ====================================================

        if not wait_for_query_result(
            frame_locator,
            timeout=30
        ):

            print()
            print(
                "❌ 没有确认查询结果加载完成"
            )

            input(
                "\n按 Enter 退出..."
            )

            return

        # ====================================================
        # 第四阶段：
        # 导出
        # ====================================================

        export_success = export_excel(
            page,
            frame_locator,
            TEST_DATE
        )

        # ====================================================
        # 最终结果
        # ====================================================

        print()
        print()
        print("=" * 80)

        if export_success:

            print(
                "🎉🎉🎉 2026-09-01 导出测试全部成功！"
            )

            print()
            print(
                "文件："
            )

            print(
                DOWNLOAD_DIR
                / f"短期系统负荷预测_{TEST_DATE}.xlsx"
            )

        else:

            print(
                "❌ 2026-09-01 导出测试失败"
            )

        print("=" * 80)

        input(
            "\n按 Enter 退出..."
        )


# ============================================================
# 程序入口
# ============================================================

if __name__ == "__main__":
    main()