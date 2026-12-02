import { InputError, type BirthInput } from "./calculate";

/** 요청 본문(JSON)을 BirthInput으로 검증·변환 */
export function parseBirthInput(body: unknown): BirthInput {
  if (!body || typeof body !== "object") throw new InputError("입력값이 없습니다.");
  const b = body as Record<string, unknown>;
  const int = (v: unknown) => (v === null || v === undefined || v === "" ? null : Number(v));
  const year = int(b.year), month = int(b.month), day = int(b.day);
  if (year === null || month === null || day === null) throw new InputError("생년월일을 입력해 주세요.");
  const hour = int(b.hour);
  const longitude = int(b.longitude);
  return {
    name: typeof b.name === "string" ? b.name.slice(0, 30) : undefined,
    gender: b.gender === "female" ? "female" : "male",
    calendar: b.calendar === "lunar" ? "lunar" : "solar",
    leapMonth: !!b.leapMonth,
    year,
    month,
    day,
    hour,
    minute: hour === null ? null : (int(b.minute) ?? 0),
    longitude: longitude ?? undefined,
    applyCorrection: b.applyCorrection !== false,
    ziSect: b.ziSect === 2 ? 2 : 1,
  };
}
