# main
from scraper.moneyforward import collect_assets
from notifier.line import send_line_message
from excel_io.asset_excel import append_asset_row
from utils.date_utils import today_str
from config import ASSET_WORKBOOK_PATH, ASSET_SHEET_NAME

def main():
    result = collect_assets()
    send_line_message(result.line_message)

    append_asset_row(
        ASSET_WORKBOOK_PATH,
        ASSET_SHEET_NAME,
        today_str(),
        result.excel_row,
        skip_indices={21, 22, 23, 24},
    )

if __name__ == "__main__":
    main()
