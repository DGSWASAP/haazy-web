import { request } from "../api";
import { confirmPatch } from "../patchResult";

const member = "/api/users/me";
const INSTALLATION_ID = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;
const PREFERENCE_FIELDS = ["pushEnabled", "chatEnabled", "errandEnabled"];
const DEVICE_BOOLEAN_FIELDS = [
  "registered",
  "enabled",
  "chatEnabled",
  "errandEnabled",
  "dispatchEnabled",
];

function validateInstallationId(installationId) {
  if (typeof installationId !== "string" || !INSTALLATION_ID.test(installationId)) {
    throw new Error("유효한 기기 식별자(installationId)가 필요합니다.");
  }
  return installationId;
}

function validateBooleanFields(value, fields, errorMessage) {
  if (
    !value ||
    typeof value !== "object" ||
    fields.some(field => typeof value[field] !== "boolean")
  ) {
    throw new Error(errorMessage);
  }
  return value;
}

function preferences(value) {
  return validateBooleanFields(
    value,
    value?.noticeEnabled === undefined
      ? PREFERENCE_FIELDS
      : [...PREFERENCE_FIELDS, "noticeEnabled"],
    "서버 알림 설정을 확인하지 못했습니다. 다시 조회해주세요."
  );
}

export const getNotificationPreferences = async (token, signal) =>
  preferences(await request(`${member}/notification-settings`, token, { signal }));

export const updateNotificationPreferences = async (body, token, signal) => {
  const saved = preferences(
    await request(`${member}/notification-settings`, token, { method: "PATCH", body, signal })
  );
  return confirmPatch(body, saved);
};

function checkedDevice(device) {
  validateInstallationId(device?.installationId);
  return validateBooleanFields(
    device,
    DEVICE_BOOLEAN_FIELDS,
    "서버 기기 알림 설정을 확인하지 못했습니다. 다시 조회해주세요."
  );
}

export const listPushDevices = async (token, signal) => {
  const devices = await request("/api/push/devices", token, { signal });
  if (!Array.isArray(devices)) {
    throw new Error("서버 기기 목록을 확인하지 못했습니다.");
  }
  return devices.map(checkedDevice);
};

export const registerPushDevice = (installationId, body, token, signal) => {
  const deviceId = validateInstallationId(installationId);
  const platform = body?.platform;
  const fcmToken = body?.token;
  if (platform !== "ANDROID" && platform !== "IOS") {
    throw new Error("지원하지 않는 푸시 플랫폼입니다.");
  }
  if (typeof fcmToken !== "string" || !/^[!-~]{1,4096}$/.test(fcmToken)) {
    throw new Error("유효한 FCM 토큰이 필요합니다.");
  }
  return request(`/api/push/devices/${deviceId}`, token, {
    method: "PUT",
    body: { platform, token: fcmToken },
    signal,
  });
};

export const updatePushDevice = async (installationId, body, token, signal) => {
  const updated = checkedDevice(await request(`/api/push/devices/${validateInstallationId(installationId)}`, token, {
    method: "PATCH",
    body,
    signal,
  }));
  if (updated.installationId !== installationId)
    throw new Error("기기 설정 저장 결과를 확인하지 못했어요. 목록을 다시 확인해 주세요.");
  return confirmPatch(body, updated);
};

export const deletePushDevice = (installationId, token, signal) =>
  request(`/api/push/devices/${validateInstallationId(installationId)}`, token, {
    method: "DELETE",
    signal,
  });
