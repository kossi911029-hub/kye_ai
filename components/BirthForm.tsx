"use client";

import { useState } from "react";
import { BIRTHPLACES } from "@/lib/saju/timeCorrection";

export interface BirthFormValue {
  name: string;
  gender: "male" | "female";
  calendar: "solar" | "lunar";
  leapMonth: boolean;
  date: string; // YYYY-MM-DD
  time: string; // HH:MM
  timeUnknown: boolean;
  longitude: number;
  applyCorrection: boolean;
  ziSect: 1 | 2;
}

export const DEFAULT_FORM: BirthFormValue = {
  name: "",
  gender: "female",
  calendar: "solar",
  leapMonth: false,
  date: "1990-05-15",
  time: "14:30",
  timeUnknown: false,
  longitude: 126.98,
  applyCorrection: true,
  ziSect: 1,
};

export function toBirthPayload(v: BirthFormValue) {
  const [year, month, day] = v.date.split("-").map(Number);
  const [hour, minute] = v.time.split(":").map(Number);
  return {
    name: v.name,
    gender: v.gender,
    calendar: v.calendar,
    leapMonth: v.calendar === "lunar" && v.leapMonth,
    year,
    month,
    day,
    hour: v.timeUnknown || !v.time ? null : hour,
    minute: v.timeUnknown || !v.time ? null : minute,
    longitude: v.longitude,
    applyCorrection: v.applyCorrection,
    ziSect: v.ziSect,
  };
}

function Segmented<T extends string>({
  value,
  options,
  onChange,
  name,
}: {
  value: T;
  options: { value: T; label: string }[];
  onChange: (v: T) => void;
  name: string;
}) {
  return (
    <div role="radiogroup" aria-label={name} className="grid grid-flow-col auto-cols-fr rounded-lg border border-line bg-paper p-1">
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          role="radio"
          aria-checked={value === o.value}
          onClick={() => onChange(o.value)}
          className={`rounded-md px-3 py-1.5 text-sm transition ${
            value === o.value ? "bg-ink text-paper shadow-sm" : "text-ink-soft hover:text-ink"
          }`}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

const inputCls =
  "w-full rounded-lg border border-line bg-paper px-3 py-2 text-ink outline-none focus:border-seal focus:ring-2 focus:ring-seal/20 disabled:opacity-40";

export default function BirthForm({
  initial = DEFAULT_FORM,
  loading,
  onSubmit,
}: {
  initial?: BirthFormValue;
  loading: boolean;
  onSubmit: (v: BirthFormValue) => void;
}) {
  const [v, setV] = useState<BirthFormValue>(initial);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const set = <K extends keyof BirthFormValue>(k: K, val: BirthFormValue[K]) => setV((p) => ({ ...p, [k]: val }));

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit(v);
      }}
      className="space-y-5"
    >
      <label className="block">
        <span className="mb-1.5 block text-sm font-medium">이름 (선택)</span>
        <input className={inputCls} value={v.name} maxLength={30} placeholder="홍길동" onChange={(e) => set("name", e.target.value)} />
      </label>

      <div className="grid grid-cols-2 gap-3">
        <div>
          <span className="mb-1.5 block text-sm font-medium">성별</span>
          <Segmented
            name="성별"
            value={v.gender}
            onChange={(g) => set("gender", g)}
            options={[
              { value: "female", label: "여성" },
              { value: "male", label: "남성" },
            ]}
          />
        </div>
        <div>
          <span className="mb-1.5 block text-sm font-medium">달력</span>
          <Segmented
            name="달력"
            value={v.calendar}
            onChange={(c) => set("calendar", c)}
            options={[
              { value: "solar", label: "양력" },
              { value: "lunar", label: "음력" },
            ]}
          />
        </div>
      </div>

      <label className="block">
        <span className="mb-1.5 flex items-center justify-between text-sm font-medium">
          생년월일
          {v.calendar === "lunar" && (
            <span className="flex items-center gap-1.5 text-sm font-normal text-ink-soft">
              <input type="checkbox" checked={v.leapMonth} onChange={(e) => set("leapMonth", e.target.checked)} className="accent-seal" />
              윤달
            </span>
          )}
        </span>
        <input
          type="date"
          required
          min="1900-01-01"
          max="2100-12-31"
          className={inputCls}
          value={v.date}
          onChange={(e) => set("date", e.target.value)}
        />
      </label>

      <label className="block">
        <span className="mb-1.5 flex items-center justify-between text-sm font-medium">
          태어난 시간
          <span className="flex items-center gap-1.5 text-sm font-normal text-ink-soft">
            <input type="checkbox" checked={v.timeUnknown} onChange={(e) => set("timeUnknown", e.target.checked)} className="accent-seal" />
            모름
          </span>
        </span>
        <input type="time" className={inputCls} value={v.time} disabled={v.timeUnknown} onChange={(e) => set("time", e.target.value)} />
        {v.timeUnknown && <span className="mt-1 block text-xs text-ink-soft">시주 없이 년·월·일 세 기둥으로 풀이합니다.</span>}
      </label>

      <div className="rounded-lg border border-dashed border-line">
        <button
          type="button"
          onClick={() => setShowAdvanced((s) => !s)}
          className="flex w-full items-center justify-between px-3 py-2 text-sm text-ink-soft hover:text-ink"
          aria-expanded={showAdvanced}
        >
          세부 설정 (출생지 · 시간 보정 · 자시)
          <span aria-hidden>{showAdvanced ? "−" : "+"}</span>
        </button>
        {showAdvanced && (
          <div className="space-y-4 border-t border-dashed border-line px-3 py-3">
            <label className="block">
              <span className="mb-1.5 block text-sm font-medium">출생지</span>
              <select className={inputCls} value={v.longitude} onChange={(e) => set("longitude", Number(e.target.value))}>
                {BIRTHPLACES.map((p) => (
                  <option key={p.name} value={p.longitude}>
                    {p.name} (동경 {p.longitude}°)
                  </option>
                ))}
              </select>
            </label>
            <label className="flex items-start gap-2 text-sm">
              <input
                type="checkbox"
                className="mt-1 accent-seal"
                checked={v.applyCorrection}
                onChange={(e) => set("applyCorrection", e.target.checked)}
              />
              <span>
                진태양시 보정
                <span className="block text-xs text-ink-soft">
                  한국 표준시는 실제 태양보다 약 30분 빠릅니다. 경도 차이와 과거 서머타임·표준시 변경을 반영합니다.
                </span>
              </span>
            </label>
            <div>
              <span className="mb-1.5 block text-sm font-medium">자시(23~01시) 기준</span>
              <Segmented
                name="자시 기준"
                value={String(v.ziSect) as "1" | "2"}
                onChange={(s) => set("ziSect", Number(s) as 1 | 2)}
                options={[
                  { value: "1", label: "다음 날로" },
                  { value: "2", label: "야자시 구분" },
                ]}
              />
              <span className="mt-1 block text-xs text-ink-soft">
                {v.ziSect === 1 ? "23시 이후 출생은 다음 날의 일주로 봅니다." : "23~24시 출생은 당일 일주를 유지합니다(야자시)."}
              </span>
            </div>
          </div>
        )}
      </div>

      <button
        type="submit"
        disabled={loading}
        className="w-full rounded-lg bg-seal py-3 font-serif text-lg font-bold text-white shadow-sm transition hover:brightness-110 disabled:opacity-60"
      >
        {loading ? "풀이하는 중…" : "사주 풀이 보기"}
      </button>
    </form>
  );
}
