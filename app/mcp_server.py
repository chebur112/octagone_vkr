from mcp.server import MCPServer
from typing import Any

from app.onec.client import OneCClient


def create_mcp_server(onec: OneCClient) -> MCPServer:
    mcp = MCPServer("Отчёты УНФ")

    @mcp.tool()
    async def sales_report(
        start: str,
        end: str,
        store: str | None = None,
        group_by_store: bool = False,
    ) -> dict[str, Any]:
        
        """Возвращает сумму продаж за период, при необходимости с разбивкой по точкам."""
        return await onec.sales_report(start, end, store, group_by_store)

    

    @mcp.tool()
    async def payroll_report(
        start: str,
        end: str,
        employee: str | None = None,
        group_by_employee: bool = False,
    ) -> dict[str, Any]:
        
        """Возвращает сумму ФОТ за период, при необходимости с разбивкой по сотрудникам."""
        return await onec.payroll_report(start, end, employee, group_by_employee)

    @mcp.tool()
    async def payroll_debt_report(date: str) -> dict[str, Any]:
        """Возвращает общий долг по зарплате на указанную дату."""
        return await onec.payroll_debt_report(date)
    
    @mcp.tool()
    async def purchases_report(start: str, end: str) -> dict[str, Any]:
        """Возвращает общую сумму закупок за указанный период."""
        return await onec.purchases_report(start, end)

    return mcp