import type { Pillar, SajuResult } from "@/lib/saju/calculate";
import { ELEMENT_HANJA } from "@/lib/saju/constants";
import { ELEMENT_STYLE } from "./elementStyle";

function Glyph({ hanja, ko, element, yin }: { hanja: string; ko: string; element: Pillar["ganElement"]; yin: boolean }) {
  const s = ELEMENT_STYLE[element];
  return (
    <div className={`mx-auto flex aspect-square w-full max-w-[5.5rem] flex-col items-center justify-center rounded-xl border-2 ${s.border} ${s.soft}`}>
      <span className={`font-serif text-3xl font-black leading-none sm:text-4xl ${s.text}`}>{hanja}</span>
      <span className="mt-1 text-xs text-ink-soft">
        {ko} · {yin ? "음" : "양"}
        {ELEMENT_HANJA[element]}
      </span>
    </div>
  );
}

const PLACEHOLDER: Pillar["label"] = "시주";

export default function SajuTable({ saju }: { saju: SajuResult }) {
  // 전통 표기는 오른쪽에서 왼쪽: 시 · 일 · 월 · 년
  const cols: (Pillar | null)[] = [...saju.pillars].reverse();
  if (!saju.timeKnown) cols.unshift(null);

  const row = (label: string, render: (p: Pillar) => React.ReactNode, cls = "") => (
    <div className="contents">
      <div className="flex items-center text-xs text-ink-soft">{label}</div>
      {cols.map((p, i) => (
        <div key={i} className={`text-center text-sm ${cls}`}>
          {p ? render(p) : <span className="text-ink-soft/50">–</span>}
        </div>
      ))}
    </div>
  );

  return (
    <div className="grid grid-cols-[2.6rem_repeat(4,minmax(0,1fr))] gap-x-2 gap-y-2 sm:gap-x-3">
      <div />
      {cols.map((p, i) => (
        <div key={i} className="text-center font-serif text-sm font-bold">
          {p ? p.label : PLACEHOLDER}
          {p?.label === "일주" && <span className="ml-1 rounded bg-seal px-1 text-[10px] font-normal text-white">나</span>}
        </div>
      ))}
      {row("십신", (p) => p.ganShishen, "font-medium")}
      <div className="flex items-center text-xs text-ink-soft">천간</div>
      {cols.map((p, i) => (
        <div key={i}>
          {p ? (
            <Glyph hanja={p.gan} ko={p.ganKo} element={p.ganElement} yin={p.ganYin} />
          ) : (
            <div className="mx-auto flex aspect-square w-full max-w-[5.5rem] items-center justify-center rounded-xl border-2 border-dashed border-line text-xs text-ink-soft">
              시간
              <br />
              모름
            </div>
          )}
        </div>
      ))}
      <div className="flex items-center text-xs text-ink-soft">지지</div>
      {cols.map((p, i) => (
        <div key={i}>
          {p ? (
            <Glyph hanja={p.zhi} ko={p.zhiKo} element={p.zhiElement} yin={p.zhiYin} />
          ) : (
            <div className="mx-auto aspect-square w-full max-w-[5.5rem] rounded-xl border-2 border-dashed border-line" />
          )}
        </div>
      ))}
      {row("십신", (p) => p.zhiShishen, "font-medium")}
      {row("지장간", (p) => p.hiddenGan.join(" "), "text-ink-soft")}
      {row("12운성", (p) => p.twelveStage, "text-ink-soft")}
    </div>
  );
}
