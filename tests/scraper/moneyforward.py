# scraper/moneyforward.py
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException
import time

from config import *
from model.performance import Performance
from utils.selenium_utils import webelem_to_int, safe_find_elements
from utils.selenium_wait import wait_clickable, wait_loading_finish
from utils.selenium_retry import retry


class AssetResult:
    """
    main.py に返すドメイン結果
    """
    def __init__(self, performances, nets, overall_total, line_message, excel_row):
        self.performances = performances
        self.nets = nets
        self.overall_total = overall_total
        self.line_message = line_message
        self.excel_row = excel_row


def create_and_login():
    browser = webdriver.Chrome()
    browser.get(LOGIN_URL)

    # ---- login --------------------------------------------------
    retry(lambda: wait_clickable(browser, By.CLASS_NAME, "signin").click())
    wait_clickable(browser, By.NAME, "sign_in_session_service[email]").send_keys(LOGIN_EMAIL)
    wait_clickable(browser, By.NAME, "sign_in_session_service[password]").send_keys(LOGIN_PASSWORD)
    wait_clickable(browser, By.NAME, "commit").click()

    return browser


def update_accounts(browser):
    """
    口座更新のみ実施
    """
    WebDriverWait(browser, 20).until(
        EC.presence_of_element_located((By.CLASS_NAME, "mf-icon-account"))
    )
    retry(lambda: wait_clickable(browser, By.CLASS_NAME, "mf-icon-account").click())

    for row in range(2, 13):
        try:
            retry(lambda r=row: wait_clickable(browser, By.XPATH,
                f"/html/body/div[1]/div[2]/div[1]/div/div/div/section/div/section/table/tbody/tr[{r}]/td[5]/form/input[2]",
                timeout=10
            ).click())
        except TimeoutException:
            print(f"skip row {row}")

    # ⏳更新完了待ち
    wait_loading_finish(browser)



def collect_assets() -> AssetResult:
    browser = webdriver.Chrome()
    browser.get(LOGIN_URL)

    # ---- login --------------------------------------------------
    retry(lambda: wait_clickable(browser, By.CLASS_NAME, "signin").click())
    wait_clickable(browser, By.NAME, "sign_in_session_service[email]").send_keys(LOGIN_EMAIL)
    wait_clickable(browser, By.NAME, "sign_in_session_service[password]").send_keys(LOGIN_PASSWORD)
    wait_clickable(browser, By.NAME, "commit").click()

    # ---- account update ----------------------------------------
    WebDriverWait(browser, 20).until(EC.presence_of_element_located((By.CLASS_NAME, "mf-icon-account")))
    retry(lambda: wait_clickable(browser, By.CLASS_NAME, "mf-icon-account").click())

    for row in range(2, 13):
        try:
            retry(lambda r=row: wait_clickable(browser, By.XPATH,
                f"/html/body/div[1]/div[2]/div[1]/div/div/div/section/div/section/table/tbody/tr[{r}]/td[5]/form/input[2]",
                timeout=10
            ).click())
        except TimeoutException:
            # 更新ボタンが存在しない行はスキップ
            print(f"skip row {row}")
    # ⏳ 更新完了待ち
    wait_loading_finish(browser)

    # ---- asset page --------------------------------------------
    # retry(lambda: scroll_and_js_click(browser, By.CLASS_NAME, "mf-icon-asset"))
    browser.get("https://ssnb.x.moneyforward.com/bs/portfolio")

    # ---- totals ------------------------------------------------
    table_sum = safe_find_elements(browser, By.XPATH, XPATH_SUM_TABLE)
    cash, stock, invest, pension = map(webelem_to_int, table_sum[:4])
    overall_total = cash + stock + invest + pension

    # ---- tables ------------------------------------------------
    table_asset = safe_find_elements(browser, By.XPATH, XPATH_ASSET)
    table_gain = safe_find_elements(browser, By.XPATH, XPATH_GAIN)
    table_net = safe_find_elements(browser, By.XPATH, XPATH_NET)
    table_stk_asset = safe_find_elements(browser, By.XPATH, XPATH_STK_ASSET)
    table_stk_gain = safe_find_elements(browser, By.XPATH, XPATH_STK_GAIN)
    table_jis_asset = safe_find_elements(browser, By.XPATH, XPATH_JIS_ASSET)
    table_jis_gain = safe_find_elements(browser, By.XPATH, XPATH_JIS_GAIN)

    # ---- performances ------------------------------------------
    sbi_sp5 = Performance(
        asset=sum(webelem_to_int(table_asset[i]) for i in [0, 2, 4, 6]),
        gain=sum(webelem_to_int(table_gain[i]) for i in [0, 2, 4, 6]),
    )

    sbi_alc = Performance(
        asset=sum(webelem_to_int(table_asset[i]) for i in [1, 5]),
        gain=sum(webelem_to_int(table_gain[i]) for i in [1, 5]),
    )

    sbi_nas = Performance(
        asset=webelem_to_int(table_asset[3]),
        gain=webelem_to_int(table_gain[3]),
    )

    auk_alc = Performance(
        asset=webelem_to_int(table_asset[7]),
        gain=webelem_to_int(table_gain[7]),
    )

    rak_nas = Performance(
        asset=webelem_to_int(table_asset[8]),
        gain=webelem_to_int(table_gain[8]),
    )

    rak_nas2 = Performance(
        asset=webelem_to_int(table_asset[9]),
        gain=webelem_to_int(table_gain[9]),
    )

    stk = Performance(
        asset=webelem_to_int(table_stk_asset[0]) + webelem_to_int(table_stk_asset[2]),
        gain=webelem_to_int(table_stk_gain[0]) + webelem_to_int(table_stk_gain[2]),
    )

    jis = Performance(
        asset=sum(webelem_to_int(table_jis_asset[i]) for i in range(3)),
        gain=sum(webelem_to_int(table_jis_gain[i]) for i in range(3)),
    )

    overall = sbi_sp5 + sbi_alc + sbi_nas + auk_alc + rak_nas + rak_nas2 + stk + jis

    # ---- nets --------------------------------------------------
    nets = {
        "sp5": webelem_to_int(table_net[0]),
        "alc": webelem_to_int(table_net[1]),
        "nas": webelem_to_int(table_net[3]),
        "nas2": webelem_to_int(table_net[9]),
    }

    # ---- line message ------------------------------------------
    lines = ["【 全体 】"]
    for k, v in overall.summary_strings.items():
        lines.append(v)

    line_message = "\n".join(lines)

    # ---- excel row ---------------------------------------------
    excel_row = [
        overall.asset, overall.orig, overall.gain, overall.perf,
        sbi_sp5.asset, sbi_sp5.orig, sbi_sp5.gain, sbi_sp5.perf,
        (sbi_alc + auk_alc).asset, (sbi_alc + auk_alc).orig,
        (sbi_alc + auk_alc).gain, (sbi_alc + auk_alc).perf,
        (rak_nas + sbi_nas).asset, (rak_nas + sbi_nas).orig,
        (rak_nas + sbi_nas).gain, (rak_nas + sbi_nas).perf,
        rak_nas2.asset, rak_nas2.orig, rak_nas2.gain, rak_nas2.perf,
        jis.asset, jis.orig, jis.gain, jis.perf,
        nets["sp5"], nets["alc"], nets["nas"], nets["nas2"],
        stk.asset, stk.orig, stk.gain, stk.perf,
        overall_total,
    ]

    browser.quit()

    return AssetResult(
        performances=overall,
        nets=nets,
        overall_total=overall_total,
        line_message=line_message,
        excel_row=excel_row,
    )
