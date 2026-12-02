import { Lunar, LunarUtil, Solar } from "lunar-javascript";
import {
  ELEMENTS,
  GAN,
  ZHI,
  dishiKo,
  ganZhiKo,
  shishenKo,
  type Element,
} from "./constants";
import {
  correctBirthTime,
  partsFromUtc,
  seoulWallClockToUtc,
  type CorrectionResult,
  type DateTimeParts,
} from "./timeCorrection";

export interface BirthInput {
  name?: string;
  gender: "male" | "female";
  calendar: "solar" | "lunar";
  leapMonth?: boolean;
  year: number;
  month: number;
  day: number;
  /** 태어난 시각을 모르면 null */
  hour: number | null;
  minute: number | null;
  /** 출생지 경도 (기본 서울 126.98) */
  longitude?: number;
  /** 진태양시 보정 적용 여부 (기본 true) */
  applyCorrection?: boolean;
  /**
   * 자시(23~01시) 처리
   * 1: 23시부터 다음 날로 본다 (통자시, 기본)
   * 2: 23~24시는 당일 일주를 유지한다 (야자시/조자시 구분)
   */
  ziSect?: 1 | 2;
}

export interface Pillar {
  label: "년주" | "월주" | "일주" | "시주";
  gan: string;
  zhi: string;
  ganKo: string;
  zhiKo: string;
  ganElement: Element;
  zhiElement: Element;
  ganYin: boolean;
  zhiYin: boolean;
  /** 천간 십신 (일주는 "일간") */
  ganShishen: string;
  /** 지지 십신 (지장간 본기 기준) */
  zhiShishen: string;
  /** 지장간 (한글) */
  hiddenGan: string[];
  /** 12운성 (일간 기준) */
  twelveStage: string;
  /** 납음 오행 (한자) */
  nayin: string;
}

export interface LuckPeriod {
  startAge: number;
  endAge: number;
  startYear: number;
  endYear: number;
  ganZhi: string;
  ganZhiKo: string;
  ganShishen: string;
  zhiShishen: string;
  isCurrent: boolean;
}

export interface SajuResult {
  name?: string;
  gender: "male" | "female";
  input: {
    calendar: "solar" | "lunar";
    leapMonth: boolean;
    text: string;
  };
  solarDate: string;
  lunarDate: string;
  timeKnown: boolean;
  correction: CorrectionResult | null;
  pillars: Pillar[];
  dayMaster: { gan: string; ko: string; element: Element; yin: boolean };
  elementCount: Record<Element, number>;
  zodiac: string;
  luck: {
    startAgeText: string;
    periods: LuckPeriod[];
  };
  currentYear: {
    year: number;
    ganZhi: string;
    ganZhiKo: string;
    ganShishen: string;
    zhiShishen: string;
  };
}

export class InputError extends Error {}

function shishenOfGan(dayGan: string, gan: string): string {
  if (dayGan === gan) return "비견";
  return shishenKo(LunarUtil.SHI_SHEN[dayGan + gan] ?? "");
}

function shishenOfZhi(dayGan: string, zhi: string): string {
  const main = LunarUtil.ZHI_HIDE_GAN[zhi]?.[0];
  return main ? shishenOfGan(dayGan, main) : "";
}

const GAN_ORDER = "甲乙丙丁戊己庚辛壬癸";
const ZHI_ORDER = "子丑寅卯辰巳午未申酉戌亥";

/** 12운성: 일간이 각 지지에서 어떤 상태인지 (lunar-javascript의 _getDiShi와 같은 방식) */
function twelveStageOf(dayGan: string, zhi: string): string {
  const offset: number = LunarUtil.CHANG_SHENG_OFFSET[dayGan];
  const zi = ZHI_ORDER.indexOf(zhi);
  let idx = offset + (GAN_ORDER.indexOf(dayGan) % 2 === 0 ? zi : -zi);
  idx = ((idx % 12) + 12) % 12;
  return dishiKo(LunarUtil.CHANG_SHENG[idx]);
}

function isValidSolarDate(y: number, m: number, d: number): boolean {
  const dt = new Date(Date.UTC(y, m - 1, d));
  return dt.getUTCFullYear() === y && dt.getUTCMonth() === m - 1 && dt.getUTCDate() === d;
}

function pad(n: number) {
  return String(n).padStart(2, "0");
}

function fmt(p: DateTimeParts, withTime = true) {
  const date = `${p.year}-${pad(p.month)}-${pad(p.day)}`;
  return withTime ? `${date} ${pad(p.hour)}:${pad(p.minute)}` : date;
}

export function calculateSaju(input: BirthInput, now: Date = new Date()): SajuResult {
  const { year, month, day } = input;
  if (![year, month, day].every(Number.isInteger)) throw new InputError("생년월일을 정확히 입력해 주세요.");
  if (year < 1900 || year > 2100) throw new InputError("1900년 ~ 2100년 사이만 계산할 수 있습니다.");

  const timeKnown = input.hour !== null && input.hour !== undefined;
  const hour = timeKnown ? input.hour! : 12;
  const minute = timeKnown ? (input.minute ?? 0) : 0;
  if (hour < 0 || hour > 23 || minute < 0 || minute > 59) throw new InputError("시간을 정확히 입력해 주세요.");

  // 1) 음력이면 양력 날짜로 변환
  let solarY = year, solarM = month, solarD = day;
  const leap = input.calendar === "lunar" && !!input.leapMonth;
  if (input.calendar === "lunar") {
    try {
      const solar = Lunar.fromYmd(year, leap ? -month : month, day).getSolar();
      solarY = solar.getYear();
      solarM = solar.getMonth();
      solarD = solar.getDay();
    } catch {
      throw new InputError(
        leap ? `${year}년에는 음력 윤${month}월이 없거나 날짜가 올바르지 않습니다.` : "음력 날짜가 올바르지 않습니다.",
      );
    }
  } else if (!isValidSolarDate(year, month, day)) {
    throw new InputError("존재하지 않는 날짜입니다.");
  }

  const wallClock: DateTimeParts = { year: solarY, month: solarM, day: solarD, hour, minute };

  // 2) 시간 보정 (시각을 알 때만)
  const longitude = input.longitude ?? 126.98;
  const applyCorrection = input.applyCorrection ?? true;
  const correction = timeKnown && applyCorrection ? correctBirthTime(wallClock, longitude) : null;
  const t = correction ? correction.corrected : wallClock;

  // 3) 팔자 계산
  //  - 년주·월주·대운: 절기(입춘, 경칩 …)가 바뀌는 "실제 순간"이 기준이다.
  //    라이브러리의 절기 시각은 중국 표준시(UTC+8)로 계산되므로, 출생 순간을 UTC+8 시각으로 바꿔 넣는다.
  //  - 일주·시주: 하루와 시진은 태양 기준이므로 보정된 지방태양시(보정 끄면 시계 시각)를 쓴다.
  const { utcMs } = seoulWallClockToUtc(wallClock);
  const bj = partsFromUtc(utcMs + 8 * 3_600_000);
  const ecTerm = Solar.fromYmdHms(bj.year, bj.month, bj.day, bj.hour, bj.minute, 0).getLunar().getEightChar();
  const lunar = Solar.fromYmdHms(t.year, t.month, t.day, t.hour, t.minute, 0).getLunar();
  const ecLocal = lunar.getEightChar();
  ecLocal.setSect(input.ziSect ?? 1);

  const raw: [Pillar["label"], string][] = [
    ["년주", ecTerm.getYear()],
    ["월주", ecTerm.getMonth()],
    ["일주", ecLocal.getDay()],
  ];
  if (timeKnown) raw.push(["시주", ecLocal.getTime()]);

  const dayGan: string = ecLocal.getDayGan();
  const pillars: Pillar[] = raw.map(([label, gz]) => {
    const [gan, zhi] = [...gz];
    return {
      label,
      gan,
      zhi,
      ganKo: GAN[gan].ko,
      zhiKo: ZHI[zhi].ko,
      ganElement: GAN[gan].element,
      zhiElement: ZHI[zhi].element,
      ganYin: GAN[gan].yin,
      zhiYin: ZHI[zhi].yin,
      ganShishen: label === "일주" ? "일간" : shishenOfGan(dayGan, gan),
      zhiShishen: shishenOfZhi(dayGan, zhi),
      hiddenGan: (LunarUtil.ZHI_HIDE_GAN[zhi] as string[]).map((g) => GAN[g]?.ko ?? g),
      twelveStage: twelveStageOf(dayGan, zhi),
      nayin: LunarUtil.NAYIN[gz] ?? "",
    };
  });

  const elementCount = Object.fromEntries(ELEMENTS.map((e) => [e, 0])) as Record<Element, number>;
  for (const p of pillars) {
    elementCount[p.ganElement]++;
    elementCount[p.zhiElement]++;
  }

  // 4) 대운
  const yun = ecTerm.getYun(input.gender === "male" ? 1 : 0);
  const thisYear = now.getFullYear();
  const periods: LuckPeriod[] = (yun.getDaYun(11) as any[]) // eslint-disable-line @typescript-eslint/no-explicit-any
    .filter((d) => d.getIndex() > 0)
    .map((d) => {
      const gz: string = d.getGanZhi();
      return {
        startAge: d.getStartAge(),
        endAge: d.getEndAge(),
        startYear: d.getStartYear(),
        endYear: d.getEndYear(),
        ganZhi: gz,
        ganZhiKo: ganZhiKo(gz),
        ganShishen: shishenOfGan(dayGan, gz[0]),
        zhiShishen: shishenOfZhi(dayGan, gz[1]),
        isCurrent: d.getStartYear() <= thisYear && thisYear <= d.getEndYear(),
      };
    });
  const startAgeText = `${yun.getStartYear()}년 ${yun.getStartMonth()}개월 ${yun.getStartDay()}일 후 (만 나이 기준 대운 시작)`;

  // 5) 올해 세운 (입춘 기준 간지)
  const yearGz: string = Solar.fromYmd(thisYear, 6, 1).getLunar().getYearInGanZhiByLiChun();

  const inputText =
    `${input.calendar === "lunar" ? `음력${leap ? "(윤달)" : ""}` : "양력"} ${year}년 ${month}월 ${day}일 ` +
    (timeKnown ? `${pad(hour)}:${pad(minute)}` : "(시간 모름)");

  return {
    name: input.name?.trim() || undefined,
    gender: input.gender,
    input: { calendar: input.calendar, leapMonth: leap, text: inputText },
    solarDate: fmt(wallClock, timeKnown),
    lunarDate: `${lunar.getYear()}년 ${lunar.getMonth() < 0 ? "윤" : ""}${Math.abs(lunar.getMonth())}월 ${lunar.getDay()}일`,
    timeKnown,
    correction,
    pillars,
    dayMaster: { gan: dayGan, ko: GAN[dayGan].ko, element: GAN[dayGan].element, yin: GAN[dayGan].yin },
    elementCount,
    zodiac: ZHI[pillars[0].zhi].animal,
    luck: { startAgeText, periods },
    currentYear: {
      year: thisYear,
      ganZhi: yearGz,
      ganZhiKo: ganZhiKo(yearGz),
      ganShishen: shishenOfGan(dayGan, yearGz[0]),
      zhiShishen: shishenOfZhi(dayGan, yearGz[1]),
    },
  };
}

export { fmt as formatDateTime };
