"""웹 AI 에이전트: MCP 서버(mcp_server.py --http)의 도구를 Gemini가 골라 쓰게 해요.

흐름
  1) MCP 서버에서 도구 목록(tools/list)을 받아 Gemini 도구 형식으로 바꿔요.
  2) Gemini가 도구 호출을 요청하면 MCP(tools/call)로 실행하고 결과를 돌려줘요.
  3) Gemini가 도구 호출 없이 답을 내면 끝나요. 최대 MAX_STEPS번까지만 반복해요.
"""
import asyncio
import logging
import os
from datetime import datetime
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from google import genai
from google.genai import types
from mcp import Client

load_dotenv()
gemini = genai.Client()

MCP_URL = os.getenv('MCP_URL', 'http://127.0.0.1:8000/mcp')
MODEL = 'gemini-4-hydrogen'
MAX_STEPS = 6                     # 도구 호출이 끝없이 반복되지 않게 상한을 둬요
KST = ZoneInfo('Asia/Seoul')
EMPTY_ANSWER = '답을 만들지 못했어요. 질문을 조금 바꿔서 다시 시도해 주세요.'

SYSTEM_PROMPT = (
    '너는 정글 AI 게시판의 도우미 에이전트야. 오늘 날짜는 {today}(한국시간)이야. '
    '게시판 내용이 필요한 질문이면 도구로 글을 검색하고, 필요하면 본문과 댓글까지 조회해서 근거를 찾은 뒤 답해. '
    '새 글 초안을 원하면 초안 도구를 써. '
    '답에 근거로 쓴 글이 있으면 "3번 글"처럼 글 번호를 함께 말해. '
    '도구 결과에 없는 내용은 지어내지 말고 게시판에 없다고 말해. 마크다운 없이 일반 문장으로 답해.'
)


def _tool_result_payload(result) -> dict:
    """MCP 도구 결과를 Gemini에 돌려줄 dict로 바꿔요."""
    payload = result.structured_content
    if payload is None:
        text = ''.join(c.text for c in result.content if c.type == 'text')
        payload = {'text': text}
    if result.is_error:
        payload = {'error': payload}
    return payload


async def _run(question: str):
    async with Client(MCP_URL) as mcp:
        # ① MCP 도구 목록 → Gemini 도구 형식
        listed = await mcp.list_tools()
        declarations = [
            types.FunctionDeclaration(
                name=t.name,
                description=t.description or '',
                parameters_json_schema=t.input_schema,     # MCP 입력 스키마를 그대로 넘겨요
            )
            for t in listed.tools
        ]
        config = types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT.format(today=datetime.now(KST).date().isoformat()),
            tools=[types.Tool(function_declarations=declarations)],
            # 도구 실행은 MCP가 맡으니 SDK의 자동 실행은 꺼요
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            temperature=0.2,
        )

        contents = [types.Content(role='user', parts=[types.Part(text=question)])]
        steps = []                                         # 화면에 보여줄 도구 호출 기록

        for _ in range(MAX_STEPS):
            response = await gemini.aio.models.generate_content(
                model=MODEL, contents=contents, config=config,
            )
            calls = response.function_calls
            if not calls:                                  # ② 도구 호출이 없으면 최종 답
                answer = (response.text or '').strip()
                if not answer:
                    # 안전 필터 차단, 출력 길이 초과 등으로 텍스트 없이 끝난 경우
                    reason = response.candidates[0].finish_reason if response.candidates else None
                    logging.warning('에이전트가 빈 응답을 받았어요 (finish_reason=%s)', reason)
                    answer = EMPTY_ANSWER
                return answer, steps

            contents.append(response.candidates[0].content)   # 모델의 "이 도구 불러줘" 응답 기록
            parts = []
            for call in calls:                             # ③ MCP로 도구 실행
                args = dict(call.args or {})
                result = await mcp.call_tool(call.name, args)
                parts.append(types.Part.from_function_response(
                    name=call.name, response=_tool_result_payload(result),
                ))
                steps.append({'tool': call.name, 'args': args, 'is_error': bool(result.is_error)})
            contents.append(types.Content(role='user', parts=parts))   # ④ 결과를 다시 모델에게

        return '작업 단계가 너무 많아 중간에 멈췄어요. 질문을 조금 더 구체적으로 해 주세요.', steps


def run_agent(question: str):
    """Flask(동기 함수)에서 부르는 입구. (답변, 도구 호출 기록)을 돌려줘요."""
    return asyncio.run(_run(question))
