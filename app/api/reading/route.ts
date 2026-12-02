import { NextResponse } from "next/server";
import { calculateSaju, InputError } from "@/lib/saju/calculate";
import { parseBirthInput } from "@/lib/saju/parse";
import { buildReadingPrompt } from "@/lib/ai/prompts";
import { NDJSON_HEADERS, streamClaude } from "@/lib/ai/claude";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

/** 생년월일을 받아 서버에서 다시 계산한 뒤(계산값 위조 방지) Claude 풀이를 스트리밍 */
export async function POST(req: Request) {
  let prompt: string;
  try {
    const saju = calculateSaju(parseBirthInput(await req.json()));
    prompt = buildReadingPrompt(saju);
  } catch (err) {
    const message = err instanceof InputError ? err.message : "계산 중 오류가 발생했습니다.";
    return NextResponse.json({ error: message }, { status: 400 });
  }
  return new Response(streamClaude({ prompt, signal: req.signal }), { headers: NDJSON_HEADERS });
}
