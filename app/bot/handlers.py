import json

from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.types import Message

from app.llm.client import LLMError, YandexGPTClient
from app.onec.client import OneCClient
from mcp import Client
from app.db.request_logs import save_request_log

from app.generator.query_generator import generate_query
from app.generator.query_validator import validate_query
from app.generator.table_selector import get_selected_objects, select_tables
from app.bot.reports import (
    execute_report_tool,
    format_buyer_debt_top,
    format_payroll_report,
    format_tabular_report,
    select_report_tool,
)

from app.db.users import is_user_allowed

import logging

log = logging.getLogger(__name__)

async def check_access(message: Message) -> bool:
    sender = message.from_user
    if sender is None or message.sender_chat is not None:
        await message.answer("Доступ закрыт")
        return False
    
    try:
        allowed = await is_user_allowed(sender.id)
    except Exception:
        log.exception("Не удалось проверить доступ к Базе Данных")
        await message.answer("Не удалось проверить доступ к Базе Данных")
        return False
    if not allowed:
        await message.answer("Доступ закрыт")
        return False
    return True

def create_router(onec: OneCClient, llm: YandexGPTClient, mcp_client: Client) -> Router:
    router = Router()
    router.message.filter(F.chat.type == "private")

    @router.message(CommandStart())
    async def start(message: Message) -> None:
        if not await check_access(message):
            return
        await message.answer(
            "Задайте вопрос о продажах, закупках, деньгах или запасах обычным текстом."
        )

    @router.message(F.text)
    async def question(message: Message) -> None:
        if not await check_access(message):
            return
        question_text = message.text
        
        attempts = 0
        answer = None
        status = "error"

        try:
            tool_selection = await select_report_tool(question_text, mcp_client, llm)
            result = await execute_report_tool(tool_selection, mcp_client)
            tool_calls = tool_selection.tool_calls
            if result is not None and tool_calls:
                call = tool_calls[0]
                if result.get("ok") and "columns" in result and "rows" in result:
                    answer = format_tabular_report(result)
                    chunk = ""
                    for line in answer.splitlines(keepends=True):
                        if chunk and len(chunk) + len(line) > 4000:
                            await message.answer(chunk.rstrip())
                            chunk = ""
                        chunk += line
                    if chunk:
                        await message.answer(chunk.rstrip())
                    status = "success"
                    return
                if (
                    call.type == "function"
                    and call.function.name == "buyer_debt_report"
                    and result.get("ok")
                    and "items" in result
                ):
                    answer = format_buyer_debt_top(result)
                    await message.answer(answer)
                    status = "success"
                    return
                if call.type == "function" and call.function.name == "payroll_report":
                    answer = format_payroll_report(result)
                    await message.answer(answer)
                    if result.get("ok"):
                        status = "success"
                    return
            if result is None:
                selected_names = await select_tables(question_text, llm)
                if not selected_names:
                    answer = "Уточните, что хотите узнать. Например, «Сколько всего продали в январе 2021?»"
                    await message.answer(answer)
                    status = "clarification"
                    return
                objects = await get_selected_objects(selected_names)
                attempts = 1
                generated = await generate_query(question_text, objects, llm)
                log.info("YandexGPT сгенерировала запрос: %s", generated)

                try:
                    generated["query"] = validate_query(
                        generated["query"],
                        generated["params"],
                        objects,
                    )
                except ValueError as error:
                    answer = f"Запрос не прошёл проверку: {error}"
                    await message.answer(answer)
                    return
                log.info("Отправляем запрос в 1С")

                result = await onec.query(
                    generated["query"],
                    generated.get("params", {}),
                )

            log.info("1С вернула результат: %s", result)

            if not result.get("ok"):
                answer = (
                    "1С не выполнила запрос:\n"
                    f"{result.get('error', 'неизвестная ошибка')}"
                )
                await message.answer(answer)
                return

            answer_prompt = f"""
Ответь руководителю коротко.

Вопрос:
{question_text}

Результат запроса 1С:
{json.dumps(result, ensure_ascii=False)}

Сформулируй ответ в одном-двух предложениях.
Не упоминай JSON, Python, YandexGPT или технические детали.
"""
            answer = await llm.chat(
                [{"role": "user", "content": answer_prompt}],
                temperature=0.2,
            )
            log.info("Итоговый ответ сформирован")
            await message.answer(answer)
            status = "success"            
                        
            return

        except KeyError:
            answer = "YandexGPT вернула запрос в неправильном формате."
            await message.answer(answer)
        except LLMError as error:
            answer = str(error)
            await message.answer(answer)
        except Exception:
            log.exception("Ошибка обработки вопроса")
            answer = "Не удалось обработать вопрос."
            await message.answer(answer)
        
        finally:
            try: 
                await save_request_log(
                    telegram_id=message.from_user.id,
                    question=question_text,
                    status=status,
                    answer=answer,
                    attempts=attempts,
                )
            except Exception:
                log.exception("Не удалось сохранить историю вопроса")

    return router
