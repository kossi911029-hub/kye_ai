import { NextResponse } from "next/server";
import { calculateSaju, InputError } from "@/lib/saju/calculate";
import { parseBirthInput } from "@/lib/saju/parse";
import { formatSajuForPrompt } from "@/lib/ai/prompts";
import { NDJSON_HEADERS, streamClaude } from "@/lib/ai/claude";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

/**
 * 추가 질문
 * - sessionId가 있으면 앞선 풀이 대화를 이어서(resume) 답한다.
 * - 없으면 사주 계산 결과를 질문 앞에 붙여 새 대화로 시작한다.
 */
export async function POST(req: Request) {
  let prompt: string;
  let resume: string | undefined;
  try {
    const body = await req.json();
    const question = typeof body.question === "string" ? body.question.trim().slice(0, 2000) : "";
    if (!question) throw new InputError("질문을 입력해 주세요.");
    resume = typeof body.sessionId === "string" && /^[0-9a-f-]{36}$/i.test(body.sessionId) ? body.sessionId : undefined;
    if (resume) {
      prompt = question;
    } else {
      const saju = calculateSaju(parseBirthInput(body.birth));
      prompt = `${formatSajuForPrompt(saju)}\n\n---\n위 사주를 바탕으로 다음 질문에 답해 주세요.\n\n${question}`;
    }
  } catch (err) {
    const message = err instanceof InputError ? err.message : "요청을 처리할 수 없습니다.";
    return NextResponse.json({ error: message }, { status: 400 });
  }
  return new Response(streamClaude({ prompt, resume, signal: req.signal }), { headers: NDJSON_HEADERS });
}
