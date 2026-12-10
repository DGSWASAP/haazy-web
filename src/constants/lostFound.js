export const LOST_TYPES = [
  { value: "LOST", label: "분실물" },
  { value: "FOUND", label: "습득물" },
];
const STATUS_LABELS = {
  SEARCHING: "찾는 중",
  KEEPING: "주인 찾는 중",
  MATCHED: "확인 중",
  CLOSED: "종료",
};
export function getLostStatusLabel(item) {
  if (item.status === "COMPLETED") return item.type === "LOST" ? "찾았어요" : "반환 완료";
  return Object.hasOwn(STATUS_LABELS, item.status) ? STATUS_LABELS[item.status] : "상태 확인 필요";
}
