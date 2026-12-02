/** 한자 → 한글 변환표와 오행 정보 */

export type Element = "목" | "화" | "토" | "금" | "수";

export const GAN: Record<string, { ko: string; element: Element; yin: boolean }> = {
  甲: { ko: "갑", element: "목", yin: false },
  乙: { ko: "을", element: "목", yin: true },
  丙: { ko: "병", element: "화", yin: false },
  丁: { ko: "정", element: "화", yin: true },
  戊: { ko: "무", element: "토", yin: false },
  己: { ko: "기", element: "토", yin: true },
  庚: { ko: "경", element: "금", yin: false },
  辛: { ko: "신", element: "금", yin: true },
  壬: { ko: "임", element: "수", yin: false },
  癸: { ko: "계", element: "수", yin: true },
};

export const ZHI: Record<string, { ko: string; element: Element; yin: boolean; animal: string }> = {
  子: { ko: "자", element: "수", yin: false, animal: "쥐" },
  丑: { ko: "축", element: "토", yin: true, animal: "소" },
  寅: { ko: "인", element: "목", yin: false, animal: "호랑이" },
  卯: { ko: "묘", element: "목", yin: true, animal: "토끼" },
  辰: { ko: "진", element: "토", yin: false, animal: "용" },
  巳: { ko: "사", element: "화", yin: true, animal: "뱀" },
  午: { ko: "오", element: "화", yin: false, animal: "말" },
  未: { ko: "미", element: "토", yin: true, animal: "양" },
  申: { ko: "신", element: "금", yin: false, animal: "원숭이" },
  酉: { ko: "유", element: "금", yin: true, animal: "닭" },
  戌: { ko: "술", element: "토", yin: false, animal: "개" },
  亥: { ko: "해", element: "수", yin: true, animal: "돼지" },
};

/** 십신(十神) — 라이브러리는 간체 한자로 돌려준다 */
export const SHISHEN: Record<string, string> = {
  比肩: "비견",
  劫财: "겁재",
  食神: "식신",
  伤官: "상관",
  偏财: "편재",
  正财: "정재",
  七杀: "편관",
  七殺: "편관",
  正官: "정관",
  偏印: "편인",
  正印: "정인",
  日主: "일간",
};

/** 12운성 */
export const DISHI: Record<string, string> = {
  长生: "장생",
  沐浴: "목욕",
  冠带: "관대",
  临官: "건록",
  帝旺: "제왕",
  衰: "쇠",
  病: "병",
  死: "사",
  墓: "묘",
  绝: "절",
  胎: "태",
  养: "양",
};

export const ELEMENT_HANJA: Record<Element, string> = {
  목: "木",
  화: "火",
  토: "土",
  금: "金",
  수: "水",
};

export const ELEMENTS: Element[] = ["목", "화", "토", "금", "수"];

export function ganZhiKo(gz: string): string {
  return [...gz].map((c) => GAN[c]?.ko ?? ZHI[c]?.ko ?? c).join("");
}

export const shishenKo = (s: string) => SHISHEN[s] ?? s;
export const dishiKo = (s: string) => DISHI[s] ?? s;
