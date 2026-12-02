import type { Element } from "@/lib/saju/constants";

/** Tailwind가 클래스를 찾을 수 있도록 전체 이름을 그대로 적어 둔다 */
export const ELEMENT_STYLE: Record<Element, { text: string; bg: string; border: string; soft: string }> = {
  목: { text: "text-wood", bg: "bg-wood", border: "border-wood", soft: "bg-wood/10" },
  화: { text: "text-fire", bg: "bg-fire", border: "border-fire", soft: "bg-fire/10" },
  토: { text: "text-earth", bg: "bg-earth", border: "border-earth", soft: "bg-earth/10" },
  금: { text: "text-metal", bg: "bg-metal", border: "border-metal", soft: "bg-metal/10" },
  수: { text: "text-water", bg: "bg-water", border: "border-water", soft: "bg-water/10" },
};
