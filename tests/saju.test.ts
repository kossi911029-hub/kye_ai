import { describe, expect, it } from "vitest";
import { calculateSaju, InputError, type BirthInput } from "@/lib/saju/calculate";
import { correctBirthTime } from "@/lib/saju/timeCorrection";

const base: BirthInput = {
  gender: "male",
  calendar: "solar",
  year: 1990,
  month: 5,
  day: 15,
  hour: 14,
  minute: 30,
};
const gz = (r: ReturnType<typeof calculateSaju>) => r.pillars.map((p) => p.gan + p.zhi).join(" ");
const NOW = new Date("2026-06-01T00:00:00Z");

describe("시간 보정", () => {
  it("1990년 서울: UTC+9, 경도 보정 약 -32분", () => {
    const c = correctBirthTime({ year: 1990, month: 5, day: 15, hour: 14, minute: 30 }, 126.98);
    expect(c.utcOffsetMinutes).toBe(540);
    expect(c.dst).toBe(false);
    expect(c.totalShiftMinutes).toBe(-32);
    expect(c.corrected).toMatchObject({ hour: 13, minute: 58 });
  });

  it("1988년 여름: 서머타임(UTC+10) 반영", () => {
    const c = correctBirthTime({ year: 1988, month: 7, day: 1, hour: 10, minute: 0 }, 126.98);
    expect(c.utcOffsetMinutes).toBe(600);
    expect(c.dst).toBe(true);
    expect(c.corrected).toMatchObject({ hour: 8, minute: 28 });
  });

  it("1958년: 표준시 UTC+8:30 시기", () => {
    const c = correctBirthTime({ year: 1958, month: 12, day: 1, hour: 10, minute: 0 }, 126.98);
    expect(c.utcOffsetMinutes).toBe(510);
    expect(c.dst).toBe(false);
    expect(c.totalShiftMinutes).toBe(-2);
  });

  it("1961년 9월: 표준시가 UTC+9로 바뀐 것을 서머타임으로 오인하지 않음", () => {
    const c = correctBirthTime({ year: 1961, month: 9, day: 1, hour: 10, minute: 0 }, 126.98);
    expect(c.utcOffsetMinutes).toBe(540);
    expect(c.dst).toBe(false);
  });

  it("자정 근처 보정은 날짜를 앞당김", () => {
    const c = correctBirthTime({ year: 1990, month: 5, day: 15, hour: 0, minute: 10 }, 126.98);
    expect(c.corrected).toMatchObject({ day: 14, hour: 23, minute: 38 });
  });
});

describe("사주 계산", () => {
  it("기본 예시: 1990-05-15 14:30 (보정 없음)", () => {
    const r = calculateSaju({ ...base, applyCorrection: false }, NOW);
    expect(gz(r)).toBe("庚午 辛巳 庚辰 癸未");
    expect(r.dayMaster.ko).toBe("경");
    expect(r.pillars[0].ganShishen).toBe("비견");
    expect(r.pillars[3].ganShishen).toBe("상관");
  });

  it("오행 개수 합은 기둥 수 x 2", () => {
    const r = calculateSaju(base, NOW);
    const total = Object.values(r.elementCount).reduce((a, b) => a + b, 0);
    expect(total).toBe(8);
  });

  it("입춘 경계(2024-02-04 17:27 KST 전후)에 년주·월주가 바뀜", () => {
    const before = calculateSaju({ ...base, year: 2024, month: 2, day: 4, hour: 17, minute: 20 }, NOW);
    const after = calculateSaju({ ...base, year: 2024, month: 2, day: 4, hour: 17, minute: 35 }, NOW);
    expect(before.pillars[0].gan + before.pillars[0].zhi).toBe("癸卯");
    expect(before.pillars[1].gan + before.pillars[1].zhi).toBe("乙丑");
    expect(after.pillars[0].gan + after.pillars[0].zhi).toBe("甲辰");
    expect(after.pillars[1].gan + after.pillars[1].zhi).toBe("丙寅");
  });

  it("음력 윤달 입력: 2020년 윤4월 10일 = 양력 2020-06-01", () => {
    const r = calculateSaju(
      { ...base, calendar: "lunar", leapMonth: true, year: 2020, month: 4, day: 10, hour: null, minute: null },
      NOW,
    );
    expect(r.solarDate).toBe("2020-06-01");
    expect(r.lunarDate).toBe("2020년 윤4월 10일");
  });

  it("시간 모름이면 3기둥, 보정 없음", () => {
    const r = calculateSaju({ ...base, hour: null, minute: null }, NOW);
    expect(r.pillars).toHaveLength(3);
    expect(r.timeKnown).toBe(false);
    expect(r.correction).toBeNull();
    expect(Object.values(r.elementCount).reduce((a, b) => a + b, 0)).toBe(6);
  });

  it("자시 처리: 23:30 출생은 통자시(1)면 다음 날 일주, 야자시(2)면 당일 일주", () => {
    const input = { ...base, year: 2000, month: 1, day: 1, hour: 23, minute: 30, applyCorrection: false };
    const sect1 = calculateSaju({ ...input, ziSect: 1 }, NOW);
    const sect2 = calculateSaju({ ...input, ziSect: 2 }, NOW);
    expect(sect2.pillars[2].gan + sect2.pillars[2].zhi).toBe("戊午");
    expect(sect1.pillars[2].gan + sect1.pillars[2].zhi).toBe("己未");
  });

  it("대운과 올해 세운", () => {
    const r = calculateSaju(base, NOW);
    expect(r.luck.periods.length).toBeGreaterThanOrEqual(8);
    expect(r.luck.periods.filter((p) => p.isCurrent)).toHaveLength(1);
    expect(r.currentYear.ganZhiKo).toBe("병오");
  });

  it("잘못된 날짜는 InputError", () => {
    expect(() => calculateSaju({ ...base, month: 2, day: 30 }, NOW)).toThrow(InputError);
    expect(() =>
      calculateSaju({ ...base, calendar: "lunar", leapMonth: true, year: 2021, month: 4, day: 1 }, NOW),
    ).toThrow(InputError);
  });
});
