/**
 * 출생 시각 보정 (진태양시 근사)
 *
 * 1) 시계 시각(한국 표준시/서머타임 포함) → UTC
 *    Node 내장 시간대 DB(Asia/Seoul)에 한국 표준시 변경 이력(UTC+8:30 ↔ +9)과
 *    서머타임(1948~51, 1955~60, 1987~88) 기록이 들어 있어 이를 그대로 사용한다.
 * 2) UTC → 출생지 경도 기준 지방평균태양시 (경도 15° = 1시간, 1° = 4분)
 *
 * 균시차(계절에 따른 ±16분 변동)는 대부분의 국내 만세력처럼 적용하지 않는다.
 */

export interface DateTimeParts {
  year: number;
  month: number;
  day: number;
  hour: number;
  minute: number;
}

export interface CorrectionResult {
  input: DateTimeParts;
  corrected: DateTimeParts;
  /** 시계 시각의 UTC 오프셋(분). 예: 540 = UTC+9 */
  utcOffsetMinutes: number;
  /** 서머타임 적용 여부 (오프셋이 그 시기 표준시보다 큰 경우) */
  dst: boolean;
  /** 경도 보정까지 합친 총 보정량(분, 음수면 시각을 앞당김) */
  totalShiftMinutes: number;
  longitude: number;
}

const TZ = "Asia/Seoul";

const offsetFormatter = new Intl.DateTimeFormat("en-US", {
  timeZone: TZ,
  timeZoneName: "longOffset",
});

/** 특정 UTC 순간의 Asia/Seoul 오프셋(분) */
export function seoulOffsetMinutes(utcMs: number): number {
  const name =
    offsetFormatter
      .formatToParts(new Date(utcMs))
      .find((p) => p.type === "timeZoneName")?.value ?? "GMT+09:00";
  const m = name.match(/GMT([+-])(\d{2}):?(\d{2})?/);
  if (!m) return 540;
  const sign = m[1] === "-" ? -1 : 1;
  return sign * (parseInt(m[2], 10) * 60 + parseInt(m[3] ?? "0", 10));
}

/** 시계 시각(서울 기준 벽시계) → UTC 밀리초 */
export function seoulWallClockToUtc(p: DateTimeParts): { utcMs: number; offset: number } {
  const asIfUtc = Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute);
  let offset = seoulOffsetMinutes(asIfUtc);
  let utcMs = asIfUtc - offset * 60_000;
  // 오프셋 경계 근처 보정을 위해 한 번 더 계산
  const offset2 = seoulOffsetMinutes(utcMs);
  if (offset2 !== offset) {
    offset = offset2;
    utcMs = asIfUtc - offset * 60_000;
  }
  return { utcMs, offset };
}

/**
 * 한국 서머타임은 늘 5~10월 사이였으므로, 가까운 겨울(상반기는 1월 1일,
 * 하반기는 12월 31일)의 오프셋을 그 시기 표준시로 보고 그보다 크면 서머타임으로 판단.
 * (1954·1961년의 표준시 변경도 이 방식이면 서머타임으로 오인하지 않는다.)
 */
function isDst(year: number, month: number, offset: number): boolean {
  const winter =
    month <= 6 ? Date.UTC(year, 0, 1, 3) : Date.UTC(year, 11, 31, 3);
  return offset > seoulOffsetMinutes(winter);
}

export function partsFromUtc(ms: number): DateTimeParts {
  const d = new Date(ms);
  return {
    year: d.getUTCFullYear(),
    month: d.getUTCMonth() + 1,
    day: d.getUTCDate(),
    hour: d.getUTCHours(),
    minute: d.getUTCMinutes(),
  };
}

export function correctBirthTime(input: DateTimeParts, longitude: number): CorrectionResult {
  const { utcMs, offset } = seoulWallClockToUtc(input);
  const solarOffsetMinutes = Math.round(longitude * 4); // 경도 1° = 4분
  const correctedMs = utcMs + solarOffsetMinutes * 60_000;
  return {
    input,
    corrected: partsFromUtc(correctedMs),
    utcOffsetMinutes: offset,
    dst: isDst(input.year, input.month, offset),
    totalShiftMinutes: solarOffsetMinutes - offset,
    longitude,
  };
}

/** 출생지 목록 (경도) */
export const BIRTHPLACES: { name: string; longitude: number }[] = [
  { name: "서울", longitude: 126.98 },
  { name: "인천", longitude: 126.71 },
  { name: "수원", longitude: 127.03 },
  { name: "춘천", longitude: 127.73 },
  { name: "강릉", longitude: 128.9 },
  { name: "청주", longitude: 127.49 },
  { name: "대전", longitude: 127.38 },
  { name: "전주", longitude: 127.15 },
  { name: "광주", longitude: 126.85 },
  { name: "대구", longitude: 128.6 },
  { name: "울산", longitude: 129.31 },
  { name: "부산", longitude: 129.08 },
  { name: "창원", longitude: 128.68 },
  { name: "제주", longitude: 126.53 },
];
