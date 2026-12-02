"use client";

import { useRef, useState } from "react";
import BirthForm, { toBirthPayload, type BirthFormValue } from "@/components/BirthForm";
import SajuTable from "@/components/SajuTable";
import OhaengChart from "@/components/OhaengChart";
import DaeunTimeline from "@/components/DaeunTimeline";
import ReadingView from "@/components/ReadingView";
import ChatBox, { type ChatMessage } from "@/components/ChatBox";
import type { SajuResult } from "@/lib/saju/calculate";
import { readStream } from "@/lib/client/ndjson";

type Payload = ReturnType<typeof toBirthPayload>;

function Card({ title, children, aside }: { title: string; children: React.ReactNode; aside?: React.ReactNode }) {
  return (
    <section className="rounded-2xl border border-line bg-card p-5 shadow-[0_1px_0_rgba(0,0,0,0.03)] sm:p-6">
      <div className="mb-4 flex items-baseline justify-between gap-3">
        <h2 className="font-serif text-lg font-bold">{title}</h2>
        {aside}
      </div>
      {children}
    </section>
  );
}

const pad = (n: number) => String(n).padStart(2, "0");

export default function Home() {
  const [payload, setPayload] = useState<Payload | null>(null);
  const [saju, setSaju] = useState<SajuResult | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [reading, setReading] = useState("");
  const [readingError, setReadingError] = useState<string | null>(null);
  const [streaming, setStreaming] = useState(false);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [chat, setChat] = useState<ChatMessage[]>([]);
  const [chatBusy, setChatBusy] = useState(false);
  const abortRef = useRef<AbortController | null>(null);

  async function handleSubmit(v: BirthFormValue) {
    abortRef.current?.abort();
    const body = toBirthPayload(v);
    setFormError(null);
    setReading("");
    setReadingError(null);
    setSessionId(null);
    setChat([]);

    const res = await fetch("/api/saju", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await res.json();
    if (!res.ok) {
      setFormError(data.error ?? "계산에 실패했습니다.");
      setSaju(null);
      return;
    }
    setSaju(data);
    setPayload(body);
    requestAnimationFrame(() => document.getElementById("result")?.scrollIntoView({ behavior: "smooth" }));

    // AI 풀이 스트리밍
    const ac = new AbortController();
    abortRef.current = ac;
    setStreaming(true);
    try {
      const r = await fetch("/api/reading", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
        signal: ac.signal,
      });
      await readStream(r, (e) => {
        if (e.type === "text") setReading((t) => t + e.text);
        else if (e.type === "session") setSessionId(e.id);
        else if (e.type === "error") setReadingError(e.message);
      });
    } catch (err) {
      if (!ac.signal.aborted) setReadingError(err instanceof Error ? err.message : String(err));
    } finally {
      if (abortRef.current === ac) setStreaming(false);
    }
  }

  async function handleAsk(question: string) {
    if (!payload) return;
    setChat((c) => [...c, { role: "user", text: question }, { role: "assistant", text: "" }]);
    setChatBusy(true);
    const update = (fn: (m: ChatMessage) => ChatMessage) =>
      setChat((c) => [...c.slice(0, -1), fn(c[c.length - 1])]);
    try {
      const r = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question, sessionId, birth: payload }),
      });
      await readStream(r, (e) => {
        if (e.type === "text") update((m) => ({ ...m, text: m.text + e.text }));
        else if (e.type === "session") setSessionId(e.id);
        else if (e.type === "error") update(() => ({ role: "assistant", text: e.message, error: true }));
      });
    } catch (err) {
      update(() => ({ role: "assistant", text: err instanceof Error ? err.message : String(err), error: true }));
    } finally {
      setChatBusy(false);
    }
  }

  const c = saju?.correction;

  return (
    <main className="mx-auto max-w-6xl px-4 pb-24 pt-10 sm:px-6">
      <header className="mb-8 flex items-center gap-4">
        <div className="flex h-14 w-14 shrink-0 rotate-[-4deg] items-center justify-center rounded-md border-2 border-seal font-serif text-3xl font-black text-seal">
          命
        </div>
        <div>
          <h1 className="font-serif text-2xl font-black sm:text-3xl">AI 사주 풀이</h1>
          <p className="text-sm text-ink-soft">만세력으로 정확히 계산하고, Claude가 풀어 드립니다.</p>
        </div>
      </header>

      <div className="grid gap-6 lg:grid-cols-[22rem_1fr] lg:items-start">
        <div className="min-w-0 lg:sticky lg:top-6">
          <Card title="태어난 날">
            <BirthForm loading={streaming} onSubmit={handleSubmit} />
            {formError && <p className="mt-3 rounded-lg bg-seal/10 px-3 py-2 text-sm text-seal">{formError}</p>}
          </Card>
        </div>

        <div id="result" className="min-w-0 space-y-6">
          {!saju ? (
            <div className="flex min-h-[20rem] flex-col items-center justify-center rounded-2xl border border-dashed border-line p-8 text-center text-ink-soft">
              <div className="font-serif text-5xl text-line">四柱八字</div>
              <p className="mt-4 text-sm">왼쪽에 생년월일을 입력하면 사주 원국과 AI 풀이가 여기에 나타납니다.</p>
            </div>
          ) : (
            <>
              <Card
                title={`${saju.name ? `${saju.name}님의 ` : ""}사주 원국`}
                aside={<span className="text-xs text-ink-soft">{saju.zodiac}띠 · 일간 {saju.dayMaster.ko}{saju.dayMaster.element}</span>}
              >
                <SajuTable saju={saju} />
                <dl className="mt-5 grid gap-x-6 gap-y-1 border-t border-line pt-4 text-xs text-ink-soft sm:grid-cols-2">
                  <div>
                    <dt className="inline">입력 · </dt>
                    <dd className="inline">{saju.input.text}</dd>
                  </div>
                  <div>
                    <dt className="inline">양력 / 음력 · </dt>
                    <dd className="inline">
                      {saju.solarDate.slice(0, 10)} / {saju.lunarDate}
                    </dd>
                  </div>
                  {c && (
                    <div className="sm:col-span-2">
                      <dt className="inline">시간 보정 · </dt>
                      <dd className="inline">
                        {pad(c.input.hour)}:{pad(c.input.minute)} → <b className="text-ink">{pad(c.corrected.hour)}:{pad(c.corrected.minute)}</b>{" "}
                        ({c.totalShiftMinutes > 0 ? "+" : ""}
                        {c.totalShiftMinutes}분, 동경 {c.longitude}° 기준
                        {c.dst ? ", 서머타임 −1시간 포함" : ""})
                      </dd>
                    </div>
                  )}
                </dl>
              </Card>

              <div className="grid gap-6 md:grid-cols-2">
                <Card title="오행 분포">
                  <OhaengChart saju={saju} />
                </Card>
                <Card
                  title={`${saju.currentYear.year}년 세운`}
                  aside={<span className="font-serif text-lg font-bold">{saju.currentYear.ganZhi}</span>}
                >
                  <p className="text-sm leading-relaxed text-ink-soft">
                    올해는 <b className="text-ink">{saju.currentYear.ganZhiKo}년</b>입니다. 일간 기준으로 천간은{" "}
                    <b className="text-ink">{saju.currentYear.ganShishen}</b>, 지지는{" "}
                    <b className="text-ink">{saju.currentYear.zhiShishen}</b>의 기운이 들어옵니다.
                  </p>
                </Card>
              </div>

              <Card title="대운 흐름">
                <DaeunTimeline saju={saju} />
              </Card>

              <Card title="AI 풀이" aside={<span className="text-xs text-ink-soft">Claude</span>}>
                {readingError && !reading ? (
                  <div className="rounded-lg border border-seal/40 bg-seal/5 px-4 py-3 text-sm text-seal">{readingError}</div>
                ) : (
                  <>
                    <ReadingView text={reading} streaming={streaming} />
                    {readingError && <p className="mt-3 text-sm text-seal">{readingError}</p>}
                  </>
                )}
              </Card>

              {!streaming && (reading || readingError) && (
                <Card title="더 물어보기">
                  <ChatBox messages={chat} busy={chatBusy} onAsk={handleAsk} />
                </Card>
              )}
            </>
          )}
        </div>
      </div>

      <footer className="mt-16 text-center text-xs text-ink-soft">
        사주 풀이는 재미와 자기 성찰을 위한 참고 자료입니다. 중요한 결정은 스스로의 판단과 전문가 상담을 우선하세요.
      </footer>
    </main>
  );
}
