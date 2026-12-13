import unittest
from unittest.mock import AsyncMock

from mcp import Client

from app.bot import reports
from app.mcp_server import create_mcp_server
from app.onec.client import OneCClient


class ReportToolTests(unittest.IsolatedAsyncioTestCase):
    async def test_report_modes_and_existing_routes(self):
        onec = OneCClient.__new__(OneCClient)
        onec._call = AsyncMock(return_value={"ok": True})
        start = "2021-01-01T00:00:00"
        end = "2021-12-31T23:59:59"
        date = "2022-01-01T00:00:00"
        period = {"start": start, "end": end}
        cases = (
            ("sales_report", period, "/sales", {**period, "group_by_store": False}),
            ("sales_report", {**period, "mode": "monthly"}, "/reports", {**period, "report": "sales_monthly"}),
            ("sales_report", {**period, "mode": "top_products"}, "/reports", {**period, "report": "sales_top_products"}),
            ("sales_report", {**period, "mode": "top_buyers"}, "/reports", {**period, "report": "sales_top_buyers"}),
            ("sales_report", {**period, "mode": "gross_profit"}, "/reports", {**period, "report": "sales_gross_profit"}),
            ("purchases_report", period, "/purchases", period),
            ("purchases_report", {**period, "product": "Холодильник"}, "/reports", {**period, "report": "purchases_product", "product": "Холодильник"}),
            ("purchases_report", {**period, "top_5": True}, "/reports", {**period, "report": "purchases_top"}),
            ("payroll_report", {**period, "employee": "Романов"}, "/payroll", {**period, "employee": "Романов", "group_by_employee": False}),
            ("payroll_report", {**period, "top_5": True}, "/reports", {**period, "report": "payroll_top"}),
            ("payroll_debt_report", {"date": date}, "/payroll_debt", {"date": date}),
            ("supplier_debt_report", {"date": date}, "/supplier_debt", {"date": date}),
            ("buyer_debt_report", {"date": date}, "/buyer_debt", {"date": date}),
            ("buyer_debt_report", {"date": date, "buyer": "Ладыгин"}, "/buyer_debt", {"date": date, "buyer": "Ладыгин"}),
            ("buyer_debt_report", {"date": date, "top_5": True}, "/buyer_debt", {"date": date, "top_5": True}),
            ("cash_balance_report", {"date": date}, "/reports", {"date": date, "report": "cash_total"}),
            ("cash_balance_report", {"date": date, "group_by_type": True}, "/reports", {"date": date, "report": "cash_by_type"}),
            ("cash_flow_report", period, "/reports", {**period, "report": "cash_flow"}),
            ("cash_flow_report", {**period, "supplier_payments": True}, "/reports", {**period, "report": "cash_supplier_payments"}),
            ("stock_quantity_report", {"date": date, "store": "Хозяйственные товары"}, "/reports", {"date": date, "store": "Хозяйственные товары", "report": "stock_quantity"}),
            ("stock_quantity_report", {"date": date, "product": "Вытяжка"}, "/reports", {"date": date, "product": "Вытяжка", "report": "stock_quantity"}),
            ("stock_quantity_report", {"date": date, "top_5": True}, "/reports", {"date": date, "report": "stock_top"}),
            ("stock_value_report", {"date": date}, "/reports", {"date": date, "report": "stock_value"}),
            ("production_report", {**period, "product": "Деталь"}, "/reports", {**period, "report": "production_total", "product": "Деталь"}),
            ("production_report", {**period, "mode": "monthly", "product": "Деталь"}, "/reports", {**period, "report": "production_monthly", "product": "Деталь"}),
            ("production_report", {**period, "mode": "top_5"}, "/reports", {**period, "report": "production_top"}),
            ("profit_and_loss_report", period, "/reports", {**period, "report": "finance_totals"}),
            ("profit_and_loss_report", {**period, "mode": "profit"}, "/reports", {**period, "report": "finance_profit"}),
            ("profit_and_loss_report", {**period, "mode": "top_expenses"}, "/reports", {**period, "report": "finance_top_expenses"}),
        )

        async with Client(create_mcp_server(onec)) as client:
            registered = {tool.name for tool in (await client.list_tools()).tools}
            self.assertEqual(registered, reports.REPORT_TOOL_NAMES)
            for name, args, path, body in cases:
                with self.subTest(name=name, args=args):
                    onec._call.reset_mock()
                    result = await client.call_tool(name, args)
                    self.assertFalse(result.is_error)
                    self.assertEqual(result.structured_content, {"ok": True})
                    onec._call.assert_awaited_once_with("POST", path, body)

    async def test_incompatible_filters_stop_before_http(self):
        onec = OneCClient.__new__(OneCClient)
        onec._call = AsyncMock()
        async with Client(create_mcp_server(onec)) as client:
            result = await client.call_tool("stock_quantity_report", {
                "date": "2022-01-01T00:00:00", "product": "Вытяжка", "top_5": True,
            })
        self.assertFalse(result.structured_content["ok"])
        onec._call.assert_not_awaited()

    def test_tabular_format_keeps_each_row_and_quantity_precision(self):
        result = {
            "columns": ["period", "quantity", "amount"],
            "rows": [["2022-01-01T00:00:00", 264.574, 1234.5], ["2022-02-01T00:00:00", 125, 3]],
        }
        self.assertEqual(
            reports.format_tabular_report(result),
            "01.2022 — Количество: 264,574 ед., Сумма: 1 234,50 руб.\n"
            "02.2022 — Количество: 125 ед., Сумма: 3,00 руб.",
        )
