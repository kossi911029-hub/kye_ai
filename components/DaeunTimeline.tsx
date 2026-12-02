import type { SajuResult } from "@/lib/saju/calculate";
import { GAN, ZHI } from "@/lib/saju/constants";
import { ELEMENT_STYLE } from "./elementStyle";

export default function DaeunTimeline({ saju }: { saju: SajuResult }) {
  return (
    <div>
      <div className="-mx-1 flex gap-2 overflow-x-auto px-1 pb-2">
        {saju.luck.periods.map((d) => {
          const g = GAN[d.ganZhi[0]];
          const z = ZHI[d.ganZhi[1]];
          return (
            <div
              key={d.startYear}
              className={`min-w-[4.6rem] shrink-0 rounded-xl border px-2 py-2.5 text-center ${
                d.isCurrent ? "border-seal bg-seal/5 ring-2 ring-seal/20" : "border-line bg-paper"
              }`}
            >
              <div className="text-xs font-semibold">{d.startAge}세~</div>
              <div className="text-[10px] text-ink-soft">{d.startYear}</div>
              <div className="mt-1.5 font-serif text-2xl font-black leading-tight">
                <span className={ELEMENT_STYLE[g.element].text}>{d.ganZhi[0]}</span>
                <br />
                <span className={ELEMENT_STYLE[z.element].text}>{d.ganZhi[1]}</span>
              </div>
              <div className="mt-1 text-[11px] text-ink-soft">{d.ganZhiKo}</div>
              <div className="mt-1 text-[10px] leading-tight text-ink-soft">
                {d.ganShishen}
                <br />
                {d.zhiShishen}
              </div>
              {d.isCurrent && <div className="mt-1 text-[10px] font-bold text-seal">현재</div>}
            </div>
          );
        })}
      </div>
      <p className="mt-1 text-xs text-ink-soft">대운 시작: {saju.luck.startAgeText}</p>
    </div>
  );
}
