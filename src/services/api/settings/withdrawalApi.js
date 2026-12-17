import { request } from "../api";

export const WITHDRAWAL_BLOCKERS = {
  ERRAND_MATCHING: "모집 상태를 확인할 수 없습니다. 다시 조회해 주세요.",
  ERRAND_UNFINISHED: "진행 중인 심부름이나 완료·취소 대기, 운영자 검토가 끝난 뒤 탈퇴할 수 있습니다.",
  POINT_HOLD_OR_SETTLEMENT_PENDING: "포인트 보관 또는 정산이 끝난 뒤 탈퇴할 수 있습니다. 정산이 지연되면 운영자에게 문의해 주세요.",
  ERRAND_APPLICATION_PENDING: "신청 상태를 확인할 수 없습니다. 다시 조회해 주세요.",
  POINT_BALANCE_REVIEW_REQUIRED: "포인트 잔액 확인이 필요합니다. 운영자에게 문의해주세요.",
};

export async function previewWithdrawal(token, signal) {
  const value = await request("/api/users/me/withdrawal", token, { signal });
  if (
    !Number.isSafeInteger(value?.pointBalance) ||
    !Array.isArray(value.blockers) ||
    value.blockers.some(item => typeof item !== "string") ||
    (!value.blockers.length &&
      (typeof value.confirmationToken !== "string" ||
        !value.confirmationToken ||
        value.confirmationToken.length > 1024))
  )
    throw new Error("탈퇴 가능 상태를 확인하지 못했습니다. 다시 조회해주세요.");
  return value;
}

export async function confirmWithdrawal({ consent, confirmationToken }, token, signal) {
  if (
    consent !== true ||
    typeof confirmationToken !== "string" ||
    !confirmationToken ||
    confirmationToken.length > 1024
  )
    throw new Error("잔여 포인트 소멸과 회원 탈퇴에 동의한 뒤 다시 확인해주세요.");
  return request("/api/users/me/withdrawal", token, {
    method: "POST",
    body: { consent, confirmationToken },
    signal,
  });
}
