const APPLICATION_LABELS = {
  APPLIED: "신청 중",
  WITHDRAWN: "신청 철회",
  SELECTED: "선정",
  REJECTED: "미선정",
};

const ERRAND_LABELS = {
  MATCHING: "모집중",
  MATCHED: "매칭완료",
  IN_PROGRESS: "진행중",
  COMPLETION_PENDING: "완료 확인중",
  CANCELLATION_PENDING: "취소 확인중",
  UNDER_REVIEW: "검토중",
  COMPLETED: "완료",
  CANCELLED: "취소됨",
};

const STATUS_LABELS = { ...APPLICATION_LABELS, ...ERRAND_LABELS };

export function getErrandStatusOptions(applications) {
  return Object.entries(applications ? APPLICATION_LABELS : ERRAND_LABELS);
}

export function getErrandStatusLabel(status) {
  return Object.hasOwn(STATUS_LABELS, status) ? STATUS_LABELS[status] : "상태 확인 필요";
}
