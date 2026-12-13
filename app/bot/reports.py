import json
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from mcp import Client
from openai.types.chat import ChatCompletionMessage

from app.llm.client import YandexGPTClient


REPORT_TOOL_NAMES = {
    "sales_report",
    "purchases_report",
    "payroll_report",
    "payroll_debt_report",
    "buyer_debt_report",
    "supplier_debt_report",
    "cash_balance_report",
    "cash_flow_report",
    "stock_quantity_report",
    "stock_value_report",
    "production_report",
    "profit_and_loss_report",
}


async def select_report_tool(
    question: str,
    mcp_client: Client,
    llm: YandexGPTClient,
) -> ChatCompletionMessage:
    listing = await mcp_client.list_tools()
    tools = [
        {
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description or "",
                "parameters": tool.input_schema,
            },
        }
        for tool in listing.tools
        if tool.name in REPORT_TOOL_NAMES
    ]

    today = datetime.now(ZoneInfo("Asia/Irkutsk")).date()

    messages = [
        {
            "role": "system",
            "content": (
                f"Сегодня {today.isoformat()} по Иркутску. "
                "Определяй относительные периоды по этой дате. "
                "Прошлый месяц — предыдущий календарный месяц целиком. "
                "Вызывай sales_report для продаж за период. Для сравнения соседних месяцев "
                "передавай один вызов mode=monthly со всем интервалом. Для топа товаров "
                "выбирай mode=top_products, покупателей — top_buyers, валовой прибыли — gross_profit. "
                "Вызывай purchases_report для закупок. Для количества и суммы по товару "
                "передавай product, для топа по сумме — top_5=true. "
                "Вызывай payroll_report для ФОТ и начислений за период, для рейтинга — top_5=true. "
                "Вызывай payroll_debt_report для вопросов о долге по зарплате на дату. "
                "Для payroll_debt_report передавай один аргумент date. "
                "Вызывай buyer_debt_report для вопросов о долге покупателей перед компанией на дату. "
                "Если назван покупатель, передавай его имя или фамилию в buyer. "
                "Для вопросов о том, кто из покупателей должен больше всех, передавай top_5=true. "
                "Вызывай supplier_debt_report для вопросов о сумме долга поставщикам на дату. "
                "Вызывай cash_balance_report для остатка денег, для кассы и счетов передавай group_by_type=true. "
                "Вызывай cash_flow_report для поступлений и расхода денег за период. "
                "Для вопроса о том, сколько заплатили поставщикам, передавай supplier_payments=true. "
                "Вызывай stock_quantity_report для количества запасов. Название склада передавай в store, "
                "товара — в product, для топа передавай top_5=true без отборов. "
                "Вызывай stock_value_report для стоимости запасов на дату. "
                "Вызывай production_report для объёма выпуска, mode=monthly для динамики, mode=top_5 для рейтинга. "
                "Для закупок, запасов и выпуска передавай товар в именительном падеже единственного числа. "
                "Например: Холодильник, Вытяжка, Мебельная деталь 600х600. "
                "Вызывай profit_and_loss_report для доходов и расходов, mode=profit для прибыли, "
                "mode=top_expenses для рейтинга расходов. Валовая прибыль по продажам относится к sales_report. "
                "Для остатка или долга на начало периода используй 00:00:00 первого дня. "
                "Для остатка на конец периода передавай 00:00:00 дня, следующего за последним днём. "
                "Передавай даты в формате YYYY-MM-DDTHH:MM:SS. "
                "Для полных дней начало периода — 00:00:00, конец — 23:59:59. "
                "Если период для отчёта неясен, попроси уточнить его."
            ),
        },
        {"role": "user", "content": question},
    ]

    return await llm.chat_with_tools(
        tools=tools,
        messages=messages,
        temperature=0,
    )


async def execute_report_tool(
    selection: ChatCompletionMessage,
    mcp_client: Client,
) -> dict | None:
    if not selection.tool_calls:
        return None

    call = selection.tool_calls[0]
    if call.type != "function" or call.function.name not in REPORT_TOOL_NAMES:
        raise ValueError("Получен неподдерживаемый вызов инструмента")

    arguments = json.loads(call.function.arguments)
    if not isinstance(arguments, dict):
        raise ValueError(f"Аргументы {call.function.name} должны быть объектом JSON")

    result = await mcp_client.call_tool(call.function.name, arguments)
    if result.is_error or result.structured_content is None:
        raise RuntimeError("MCP не вернул данные отчёта")

    return result.structured_content


def _format_amount(amount: int | float) -> str:
    return f"{Decimal(str(amount)):,.2f}".replace(",", " ").replace(".", ",")


def format_tabular_report(report: dict) -> str:
    if not report["rows"]:
        return "За указанный период или на указанную дату данных нет."

    money_labels = {
        "amount": "Сумма", "balance": "Остаток", "debt": "Долг",
        "revenue": "Выручка", "cost": "Себестоимость", "gross_profit": "Валовая прибыль",
        "inflow": "Поступило", "outflow": "Израсходовано", "payments": "Выплачено поставщикам",
        "income": "Доходы", "expenses": "Расходы", "profit": "Прибыль",
    }
    lines = []
    for row in report["rows"]:
        headings = []
        values = []
        for column, value in zip(report["columns"], row, strict=True):
            name = column.lower()
            if name in {"name", "money_type"}:
                headings.append(str(value or "Не указано"))
            elif name == "period":
                headings.append(datetime.fromisoformat(value).strftime("%m.%Y"))
            elif name == "quantity":
                whole, _, fraction = format(Decimal(str(value)), ",f").partition(".")
                quantity = whole.replace(",", " ")
                fraction = fraction.rstrip("0")
                if fraction:
                    quantity += "," + fraction
                values.append(f"Количество: {quantity} ед.")
            else:
                values.append(f"{money_labels[name]}: {_format_amount(value)} руб.")
        lines.append(" — ".join([*headings, ", ".join(values)]))

    if report.get("truncated"):
        lines.append("Показаны первые строки отчёта. Уточните период, чтобы увидеть остальные.")
    return "\n".join(lines)

def format_buyer_debt_top(report: dict) -> str:
    if not report["items"]:
        return "На указанную дату задолженности покупателей нет."

    unit = report["unit"]
    return "\n".join(
        f"{item['buyer']} — {_format_amount(item['amount'])} {unit}"
        for item in report["items"]
    )


def format_payroll_report(report: dict) -> str:
    if not report.get("ok"):
        error = report.get("error", "Неизвестная ошибка")
        return f"1С не выполнила отчёт по ФОТ:\n{error}"

    unit = report["unit"]

    if "items" in report:
        items = report["items"]
        if not items:
            return "За этот период начислений нет."

        lines = [
            f"{item['employee']} — {_format_amount(item['amount'])} {unit}"
            for item in items
        ]
        return "\n".join(lines)

    return f"ФОТ за период — {_format_amount(report['amount'])} {unit}"
