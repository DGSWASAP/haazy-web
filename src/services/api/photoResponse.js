import { request } from "./api";

// The server returns the processed JPEG for all four photo endpoints.
export async function requestPhoto(path, token, signal, errorMessage = "사진 응답을 확인하지 못했습니다.") {
  const photo = await request(path, token, { responseType: "blob", signal });
  if (
    photo?.type !== "image/jpeg" ||
    !Number.isSafeInteger(photo.size) ||
    photo.size <= 0 ||
    photo.size > 5 * 1024 * 1024
  ) {
    photo?.close?.();
    throw new Error(errorMessage);
  }
  return photo;
}
