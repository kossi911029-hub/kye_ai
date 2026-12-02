import Markdown from "./Markdown";

export default function ReadingView({ text, streaming }: { text: string; streaming: boolean }) {
  if (!text && streaming) {
    return (
      <div className="flex items-center gap-3 py-6 text-ink-soft">
        <span className="inline-block h-5 w-5 animate-spin rounded-full border-2 border-line border-t-seal" />
        사주를 읽고 있습니다…
      </div>
    );
  }
  return (
    <div className={`reading ${streaming ? "caret" : ""}`}>
      <Markdown>{text}</Markdown>
    </div>
  );
}
