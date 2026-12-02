import ReactMarkdown from "react-markdown";
import remarkCjkFriendly from "remark-cjk-friendly";

/**
 * 한국어용 마크다운 렌더러.
 * 기본 규칙에서는 "**경금(庚)**은"처럼 굵은 글씨가 괄호로 끝나고 바로 한글이 붙으면
 * 굵게 처리되지 않아, CJK 보정 플러그인을 함께 쓴다.
 */
export default function Markdown({ children }: { children: string }) {
  return <ReactMarkdown remarkPlugins={[remarkCjkFriendly]}>{children}</ReactMarkdown>;
}
