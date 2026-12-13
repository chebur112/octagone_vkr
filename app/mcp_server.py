from typing import Any, Literal

from mcp.server import MCPServer

from app.onec.client import OneCClient


def create_mcp_server(onec: OneCClient) -> MCPServer:
    mcp = MCPServer("Отчёты УНФ")

    @mcp.tool()
    async def sales_report(
        start: str,
        end: str,
        store: str | None = None,
        group_by_store: bool = False,
        mode: Literal["total", "monthly", "top_products", "top_buyers", "gross_profit"] = "total",
    ) -> dict[str, Any]:
        
        """Продажи за период, помесячное сравнение, рейтинги и валовая прибыль."""
        return await onec.sales_report(start, end, store, group_by_store, mode)

    

    @mcp.tool()
    async def payroll_report(
        start: str,
        end: str,
        employee: str | None = None,
        group_by_employee: bool = False,
        top_5: bool = False,
    ) -> dict[str, Any]:
        
        """ФОТ за период, начисления сотруднику, разбивка или топ-5 по сотрудникам."""
        return await onec.payroll_report(start, end, employee, group_by_employee, top_5)

    @mcp.tool()
    async def payroll_debt_report(date: str) -> dict[str, Any]:
        """Возвращает общий долг по зарплате на указанную дату."""
        return await onec.payroll_debt_report(date)
    
    @mcp.tool()
    async def purchases_report(
        start: str, end: str, product: str | None = None, top_5: bool = False,
    ) -> dict[str, Any]:
        """Сумма закупок, количество и сумма по товару или топ-5 товаров по сумме."""
        return await onec.purchases_report(start, end, product, top_5)

    @mcp.tool()
    async def buyer_debt_report(
        date: str,
        buyer: str | None = None,
        top_5: bool = False,
    ) -> dict[str, Any]:
        """Возвращает долг покупателей перед компанией на указанную дату."""
        return await onec.buyer_debt_report(date, buyer=buyer, top_5=top_5)

    @mcp.tool()
    async def supplier_debt_report(date: str) -> dict[str, Any]:
        """Возвращает общий долг поставщикам на указанную дату."""
        return await onec.supplier_debt_report(date)

    @mcp.tool()
    async def cash_balance_report(date: str, group_by_type: bool = False) -> dict[str, Any]:
        """Остаток денег на момент, при необходимости по наличным и безналичным."""
        return await onec.cash_balance_report(date, group_by_type)

    @mcp.tool()
    async def cash_flow_report(start: str, end: str, supplier_payments: bool = False) -> dict[str, Any]:
        """Поступления и расходы денег за период или сумма выплат поставщикам за период."""
        return await onec.cash_flow_report(start, end, supplier_payments)

    @mcp.tool()
    async def stock_quantity_report(
        date: str, store: str | None = None, product: str | None = None, top_5: bool = False,
    ) -> dict[str, Any]:
        """Количество запасов на момент по складу или товару либо топ-5 по количеству."""
        return await onec.stock_quantity_report(date, store, product, top_5)

    @mcp.tool()
    async def stock_value_report(date: str) -> dict[str, Any]:
        """Стоимость запасов на указанный момент."""
        return await onec.stock_value_report(date)

    @mcp.tool()
    async def production_report(
        start: str, end: str, product: str | None = None,
        mode: Literal["total", "monthly", "top_5"] = "total",
    ) -> dict[str, Any]:
        """Количество выпущенной продукции, динамика по месяцам или топ-5 изделий."""
        return await onec.production_report(start, end, product, mode)

    @mcp.tool()
    async def profit_and_loss_report(
        start: str, end: str, mode: Literal["totals", "profit", "top_expenses"] = "totals",
    ) -> dict[str, Any]:
        """Доходы и расходы, прибыль за период или топ-5 статей расходов."""
        return await onec.profit_and_loss_report(start, end, mode)

    return mcp
