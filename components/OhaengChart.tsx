import type { SajuResult } from "@/lib/saju/calculate";
import { ELEMENTS, ELEMENT_HANJA } from "@/lib/saju/constants";
import { ELEMENT_STYLE } from "./elementStyle";

export default function OhaengChart({ saju }: { saju: SajuResult }) {
  const total = Object.values(saju.elementCount).reduce((a, b) => a + b, 0);
  const max = Math.max(...Object.values(saju.elementCount), 1);
  return (
    <div className="space-y-2.5">
      {ELEMENTS.map((e) => {
        const n = saju.elementCount[e];
        const s = ELEMENT_STYLE[e];
        return (
          <div key={e} className="grid grid-cols-[3.2rem_1fr_2.5rem] items-center gap-3">
            <span className={`font-serif text-sm font-bold ${s.text}`}>
              {e} {ELEMENT_HANJA[e]}
            </span>
            <div className="h-3 overflow-hidden rounded-full bg-line/60">
              <div className={`h-full rounded-full ${s.bg} transition-all duration-700`} style={{ width: `${(n / max) * 100}%` }} />
            </div>
            <span className="text-right text-sm tabular-nums text-ink-soft">
              {n}
              <span className="text-xs">/{total}</span>
            </span>
          </div>
        );
      })}
    </div>
  );
}
