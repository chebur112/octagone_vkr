import asyncio

import httpx

from app.config import settings


class OneCError(Exception):
    """1С недоступна или ответила не JSON. Ошибки самого запроса приходят в ответе с ok=false."""


class OneCClient:
    def __init__(self) -> None:
        self._http = httpx.AsyncClient(
            base_url=settings.unf_base_url,
            auth=(settings.unf_user, settings.unf_password),
            timeout=60,
            trust_env=False,
            headers={"Connection": "close"},
        )
        self._lock = asyncio.Lock()

    async def _call(self, method: str, path: str, body: dict | None = None) -> dict:
        async with self._lock:
            try:
                response = await self._http.request(method, path, json=body)
                response.raise_for_status()
                return response.json()
            except (httpx.HTTPError, ValueError) as e:
                raise OneCError(f"{method} {path}: {e}") from e

    async def metadata(self) -> list[dict]:
        return (await self._call("GET", "/metadata"))["objects"]

    async def lookup(self, catalog: str, text: str) -> dict:
        return await self._call("POST", "/lookup", {"catalog": catalog, "text": text})

    async def query(self, text: str, params: dict | None = None) -> dict:
        return await self._call("POST", "/query", {"text": text, "params": params or {}})
    
    async def sales_report(
        self, start: str, end: str, store: str | None = None,
        group_by_store: bool = False, mode: str = "total",
    ) -> dict:
        if mode != "total":
            if store is not None or group_by_store:
                return {"ok": False, "error": "Выберите специальный отчёт по продажам или разбивку/отбор по точке."}
            return await self._report(f"sales_{mode}", start=start, end=end)
        body = {"start": start, "end": end,  "group_by_store":  group_by_store}
        if store is not None:
            body["store"] = store
        return await self._call("POST", "/sales", body)
    
    async def payroll_report(
        self, start: str, end: str, employee: str | None = None,
        group_by_employee: bool = False, top_5: bool = False,
    ) -> dict:
        if top_5:
            if employee is not None:
                return {"ok": False, "error": "Выберите одного сотрудника или топ-5 начислений."}
            return await self._report("payroll_top", start=start, end=end)
        body = {"start": start, "end": end, "group_by_employee": group_by_employee}
        if employee is not None:
            body["employee"] = employee
        return await self._call("POST", "/payroll", body)
        
    async def payroll_debt_report(self, date: str) -> dict:
            body = {"date": date}
            return await self._call("POST", "/payroll_debt", body)    

    async def purchases_report(
        self, start: str, end: str, product: str | None = None, top_5: bool = False,
    ) -> dict:
        if top_5:
            if product is not None:
                return {"ok": False, "error": "Выберите один товар или топ-5 закупок."}
            return await self._report("purchases_top", start=start, end=end)
        if product is not None:
            return await self._report("purchases_product", start=start, end=end, product=product)
        body = {"start": start, "end": end}
        return await self._call("POST", "/purchases", body)

    async def buyer_debt_report(
        self,
        date: str,
        buyer: str | None = None,
        top_5: bool = False,
    ) -> dict:
        body: dict[str, str | bool] = {"date": date}
        if buyer is not None:
            body["buyer"] = buyer
        if top_5:
            body["top_5"] = True
        return await self._call("POST", "/buyer_debt", body)

    async def supplier_debt_report(self, date: str) -> dict:
        body = {"date": date}
        return await self._call("POST", "/supplier_debt", body)

    async def cash_balance_report(self, date: str, group_by_type: bool = False) -> dict:
        report = "cash_by_type" if group_by_type else "cash_total"
        return await self._report(report, date=date)

    async def cash_flow_report(self, start: str, end: str, supplier_payments: bool = False) -> dict:
        report = "cash_supplier_payments" if supplier_payments else "cash_flow"
        return await self._report(report, start=start, end=end)

    async def stock_quantity_report(
        self, date: str, store: str | None = None, product: str | None = None, top_5: bool = False,
    ) -> dict:
        if top_5 and (store is not None or product is not None):
            return {"ok": False, "error": "Для топ-5 остатков уберите отбор по складу и товару."}
        report = "stock_top" if top_5 else "stock_quantity"
        return await self._report(report, date=date, store=store, product=product)

    async def stock_value_report(self, date: str) -> dict:
        return await self._report("stock_value", date=date)

    async def production_report(
        self, start: str, end: str, product: str | None = None, mode: str = "total",
    ) -> dict:
        if mode == "top_5":
            if product is not None:
                return {"ok": False, "error": "Выберите одно изделие или топ-5 выпуска."}
            return await self._report("production_top", start=start, end=end)
        return await self._report(f"production_{mode}", start=start, end=end, product=product)

    async def profit_and_loss_report(self, start: str, end: str, mode: str = "totals") -> dict:
        return await self._report(f"finance_{mode}", start=start, end=end)

    async def _report(self, report: str, **parameters: str | None) -> dict:
        body = {key: value for key, value in parameters.items() if value is not None}
        body["report"] = report
        return await self._call("POST", "/reports", body)
        
    async def close(self) -> None:
        await self._http.aclose()
    
