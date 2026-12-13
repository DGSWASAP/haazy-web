const STATUS_LABELS = {
  APPLIED: "신청 중",
  WITHDRAWN: "신청 철회",
  SELECTED: "선정",
  REJECTED: "미선정",
  MATCHING: "모집중",
  MATCHED: "매칭완료",
  IN_PROGRESS: "진행중",
  COMPLETION_PENDING: "완료 확인중",
  CANCELLATION_PENDING: "취소 확인중",
  UNDER_REVIEW: "검토중",
  COMPLETED: "완료",
  CANCELLED: "취소됨",
};

export function getErrandStatusLabel(status) {
  return Object.hasOwn(STATUS_LABELS, status) ? STATUS_LABELS[status] : "상태 확인 필요";
}
