import type { StreamEvent } from "@/lib/ai/claude";

/** 서버의 NDJSON 스트림을 한 줄씩 읽어 이벤트로 전달 */
export async function readStream(res: Response, onEvent: (e: StreamEvent) => void): Promise<void> {
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    onEvent({ type: "error", message: data.error ?? `요청 실패 (${res.status})` });
    onEvent({ type: "done" });
    return;
  }
  const reader = res.body!.getReader();
  const decoder = new TextDecoder();
  let buf = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += decoder.decode(value, { stream: true });
    let nl: number;
    while ((nl = buf.indexOf("\n")) >= 0) {
      const line = buf.slice(0, nl).trim();
      buf = buf.slice(nl + 1);
      if (line) onEvent(JSON.parse(line));
    }
  }
}
