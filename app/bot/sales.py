from mcp import Client
import json
from datetime import datetime
from zoneinfo import ZoneInfo
from openai.types.chat import ChatCompletionMessage

from app.llm.client import YandexGPTClient


async def select_sales_tool(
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
        if tool.name in {"sales_report", "payroll_report", "payroll_debt_report"}
    ]

    today = datetime.now(ZoneInfo("Asia/Irkutsk")).date()
    
    messages = [
        {
            "role": "system",
            "content": (
                f"Сегодня {today.isoformat()} по Иркутску. "
                "Определяй относительные периоды по этой дате. "
                "Прошлый месяц — предыдущий календарный месяц целиком. "
                "Вызывай sales_report для вопросов о продажах за период. "
                "Вызывай payroll_report для вопросов о ФОТ и начислениях за период. "
                "Вызывай payroll_debt_report для вопросов о долге по зарплате на дату. "
                "Для payroll_debt_report передавай один аргумент date. "
                "Для долга на начало периода используй 00:00:00 первого дня периода. "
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
    
async def execute_sales_tool(
    massage: ChatCompletionMessage,
    mcp_client: Client,
)-> dict | None:
    if not massage.tool_calls:
        return None
    
    call = massage.tool_calls[0]
    
    if call.type != "function" or call.function.name not in {"sales_report", "payroll_report", "payroll_debt_report"}:
        raise ValueError("Ожидался вызов sales_report, payroll_report или payroll_debt_report")
    
    arguments = json.loads(call.function.arguments)
    if not isinstance(arguments, dict):
        raise ValueError(f"Аргументы {call.function.name} должны быть объектом JSON")
    
    result = await mcp_client.call_tool(call.function.name, arguments)
    if result.is_error or result.structured_content is None:
        raise RuntimeError("MCP не вернул данные отчёта")

    return result.structured_content
    
def _format_amount(amount: int | float) -> str:
    return f"{amount:,.2f}".replace(",", " ").replace(".", ",")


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