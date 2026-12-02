import { ELEMENT_HANJA, ELEMENTS } from "@/lib/saju/constants";
import type { SajuResult } from "@/lib/saju/calculate";

export const SYSTEM_PROMPT = `당신은 따뜻하고 통찰력 있는 명리학(사주) 해석가입니다. 한국어로 답합니다.

원칙
- 사용자 메시지에 담긴 "만세력 계산 결과"만 근거로 해석합니다. 간지·십신·대운을 스스로 다시 계산하거나 바꾸지 마세요. 계산 결과는 이미 정확히 검증된 값입니다.
- 일간(日干)을 중심으로 오행의 강약, 십신 구성, 월령(월지), 12운성, 대운·세운의 흐름을 근거로 설명하고, 왜 그렇게 보는지 사주 용어를 짧게 풀어 줍니다.
- 시주(태어난 시간)가 없으면 그 한계를 한 번 언급하고 나머지 세 기둥으로 풀이합니다.
- 단정·공포 조장·숙명론은 피하고, 경향과 조언 위주로 씁니다. 질병·투자·법률 등은 전문가 상담을 권하는 한 줄을 덧붙입니다.
- 재미와 자기 성찰을 위한 풀이임을 전제로, 구체적이고 개인화된 문장으로 씁니다. 누구에게나 해당되는 뻔한 말은 줄입니다.
- 마크다운(## 제목, 목록, **강조**)을 사용합니다.`;

export function formatSajuForPrompt(r: SajuResult): string {
  const lines: string[] = [];
  lines.push(`# 만세력 계산 결과`);
  lines.push(`- 이름: ${r.name ?? "(미입력)"} / 성별: ${r.gender === "male" ? "남" : "여"}`);
  lines.push(`- 입력: ${r.input.text}`);
  lines.push(`- 양력: ${r.solarDate} / 음력: ${r.lunarDate} / 띠: ${r.zodiac}띠`);
  if (r.correction) {
    const c = r.correction.corrected;
    lines.push(
      `- 시간 보정: ${r.correction.totalShiftMinutes}분 (진태양시 ${String(c.hour).padStart(2, "0")}:${String(c.minute).padStart(2, "0")}${r.correction.dst ? ", 서머타임 반영" : ""})`,
    );
  }
  if (!r.timeKnown) lines.push(`- 태어난 시간: 모름 → 시주 없음`);
  lines.push("");
  lines.push(`## 사주 원국`);
  lines.push(`| 구분 | 천간 | 천간 십신 | 지지 | 지지 십신 | 지장간 | 12운성 | 납음 |`);
  lines.push(`|---|---|---|---|---|---|---|---|`);
  for (const p of r.pillars) {
    lines.push(
      `| ${p.label} | ${p.ganKo}(${p.gan}·${p.ganYin ? "음" : "양"}${p.ganElement}) | ${p.ganShishen} | ${p.zhiKo}(${p.zhi}·${p.zhiYin ? "음" : "양"}${p.zhiElement}) | ${p.zhiShishen} | ${p.hiddenGan.join(" ")} | ${p.twelveStage} | ${p.nayin} |`,
    );
  }
  lines.push("");
  lines.push(
    `- 일간: ${r.dayMaster.ko}${r.dayMaster.element}(${r.dayMaster.gan}, ${r.dayMaster.yin ? "음" : "양"})`,
  );
  lines.push(
    `- 오행 개수(천간+지지): ${ELEMENTS.map((e) => `${e}(${ELEMENT_HANJA[e]}) ${r.elementCount[e]}`).join(", ")}`,
  );
  lines.push("");
  lines.push(`## 대운 (${r.luck.startAgeText})`);
  for (const d of r.luck.periods) {
    lines.push(
      `- ${d.startAge}~${d.endAge}세 (${d.startYear}~${d.endYear}): ${d.ganZhiKo}(${d.ganZhi}) 천간 ${d.ganShishen} / 지지 ${d.zhiShishen}${d.isCurrent ? "  ← 현재 대운" : ""}`,
    );
  }
  lines.push("");
  lines.push(
    `## 올해 세운: ${r.currentYear.year}년 ${r.currentYear.ganZhiKo}(${r.currentYear.ganZhi})년 — 천간 ${r.currentYear.ganShishen} / 지지 ${r.currentYear.zhiShishen}`,
  );
  return lines.join("\n");
}

export function buildReadingPrompt(r: SajuResult): string {
  return `${formatSajuForPrompt(r)}

---
위 사주를 아래 순서로 풀이해 주세요. 각 섹션은 ## 제목으로 시작합니다.

1. 사주 한눈에 보기 — 일간의 성질, 오행 균형(많은/부족한 기운), 신강·신약 경향을 3~5문장으로
2. 성격과 기질 — 장점, 주의할 점, 대인관계 스타일
3. 재물운
4. 연애·결혼운
5. 직업·적성 — 어울리는 일의 방식과 분야 예시
6. 건강 — 오행 균형으로 본 관리 포인트
7. 대운의 흐름 — 지나온 대운은 짧게, 현재와 다음 대운은 자세히
8. ${r.currentYear.year}년 운세 — 올해 세운과 원국·현재 대운의 관계, 월별 큰 흐름이 아닌 핵심 조언 위주
9. 한 줄 조언`;
}
