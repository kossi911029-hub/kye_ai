import { query, type SDKMessage } from "@anthropic-ai/claude-agent-sdk";
import { SYSTEM_PROMPT } from "./prompts";

/**
 * 브라우저로 보내는 스트림 이벤트 (한 줄에 JSON 하나, NDJSON)
 * - session: 이어서 질문할 때 쓸 세션 ID
 * - text:    풀이 글 조각
 * - error:   사용자에게 보여 줄 오류
 * - done:    끝
 */
export type StreamEvent =
  | { type: "session"; id: string }
  | { type: "text"; text: string }
  | { type: "error"; message: string }
  | { type: "done" };

const ERROR_MESSAGES: Record<string, string> = {
  authentication_failed:
    "Claude 로그인 정보가 없거나 만료되었습니다. 터미널에서 `claude setup-token`으로 토큰을 받아 .env.local의 CLAUDE_CODE_OAUTH_TOKEN에 넣고 서버를 다시 시작해 주세요.",
  oauth_org_not_allowed: "이 Claude 계정(조직)에서는 OAuth 사용이 허용되지 않습니다.",
  rate_limit: "구독 사용 한도에 도달했습니다. 잠시 후 다시 시도해 주세요.",
  overloaded: "Claude 서버가 혼잡합니다. 잠시 후 다시 시도해 주세요.",
  billing_error: "구독/결제 상태를 확인해 주세요.",
  model_not_found: "CLAUDE_MODEL에 지정한 모델을 찾을 수 없습니다. .env.local 설정을 확인해 주세요.",
};

function friendlyError(raw: string | undefined): string {
  if (!raw) return "알 수 없는 오류가 발생했습니다.";
  if (ERROR_MESSAGES[raw]) return ERROR_MESSAGES[raw];
  if (/login|auth|api key|oauth|credential/i.test(raw)) return ERROR_MESSAGES.authentication_failed;
  return raw;
}

/**
 * Claude Agent SDK로 풀이를 요청하고 NDJSON 스트림으로 돌려준다.
 *
 * - 인증: CLAUDE_CODE_OAUTH_TOKEN(구독 토큰) 또는 이 PC의 Claude Code 로그인 정보를 사용.
 *   ANTHROPIC_API_KEY가 환경에 있으면 API 종량 과금이 우선 적용되므로 하위 프로세스에서는 지운다.
 * - 도구(파일 읽기·명령 실행 등)는 모두 끄고 글만 쓰게 한다.
 */
export function streamClaude(opts: { prompt: string; resume?: string; signal?: AbortSignal }): ReadableStream<Uint8Array> {
  const encoder = new TextEncoder();
  const abortController = new AbortController();
  opts.signal?.addEventListener("abort", () => abortController.abort());

  return new ReadableStream<Uint8Array>({
    async start(controller) {
      const send = (e: StreamEvent) => {
        try {
          controller.enqueue(encoder.encode(JSON.stringify(e) + "\n"));
        } catch {
          /* 클라이언트가 연결을 끊은 경우 */
        }
      };

      const env: Record<string, string | undefined> = {
        ...process.env,
        ANTHROPIC_API_KEY: undefined,
        CLAUDE_AGENT_SDK_CLIENT_APP: "kye-ai-saju/0.1.0",
      };

      let streamedText = false;
      let sessionSent = false;
      let errored = false;

      try {
        const q = query({
          prompt: opts.prompt,
          options: {
            systemPrompt: SYSTEM_PROMPT,
            tools: [],
            settingSources: [],
            maxTurns: 1,
            includePartialMessages: true,
            resume: opts.resume,
            model: process.env.CLAUDE_MODEL || undefined,
            env,
            abortController,
          },
        });

        for await (const msg of q as AsyncIterable<SDKMessage>) {
          if (!sessionSent && "session_id" in msg && msg.session_id) {
            send({ type: "session", id: msg.session_id });
            sessionSent = true;
          }

          if (msg.type === "stream_event") {
            const ev = msg.event;
            if (ev.type === "content_block_delta" && ev.delta.type === "text_delta") {
              streamedText = true;
              send({ type: "text", text: ev.delta.text });
            }
          } else if (msg.type === "assistant") {
            if (msg.error) {
              errored = true;
              send({ type: "error", message: friendlyError(msg.error) });
            } else if (!streamedText) {
              // 부분 스트리밍이 오지 않은 경우 완성된 메시지 텍스트를 한 번에 보낸다.
              for (const block of msg.message.content) {
                if (block.type === "text") send({ type: "text", text: block.text });
              }
            }
          } else if (msg.type === "result") {
            if (msg.subtype !== "success" || msg.is_error) {
              if (!errored) {
                const detail = msg.subtype === "success" ? msg.result : msg.subtype;
                send({ type: "error", message: friendlyError(detail) });
              }
            }
          }
        }
      } catch (err) {
        if (!abortController.signal.aborted) {
          send({ type: "error", message: friendlyError(err instanceof Error ? err.message : String(err)) });
        }
      } finally {
        send({ type: "done" });
        try {
          controller.close();
        } catch {
          /* 이미 닫힘 */
        }
      }
    },
    cancel() {
      abortController.abort();
    },
  });
}

export const NDJSON_HEADERS = {
  "Content-Type": "application/x-ndjson; charset=utf-8",
  "Cache-Control": "no-cache, no-transform",
  "X-Accel-Buffering": "no",
};
