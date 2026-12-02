import { NextResponse } from "next/server";
import { calculateSaju, InputError } from "@/lib/saju/calculate";
import { parseBirthInput } from "@/lib/saju/parse";

export const runtime = "nodejs";

export async function POST(req: Request) {
  try {
    const input = parseBirthInput(await req.json());
    return NextResponse.json(calculateSaju(input));
  } catch (err) {
    const message = err instanceof InputError ? err.message : "계산 중 오류가 발생했습니다.";
    if (!(err instanceof InputError)) console.error(err);
    return NextResponse.json({ error: message }, { status: 400 });
  }
}
