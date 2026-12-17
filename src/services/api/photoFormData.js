export function validateDraftImage(image) {
  const type = image?.file?.type || image?.mimeType;
  const size = image?.file?.size ?? image?.fileSize;
  if (
    !image?.uri ||
    !["image/jpeg", "image/png"].includes(type) ||
    !Number.isSafeInteger(size) ||
    size <= 0 ||
    size > 5 * 1024 * 1024 ||
    !image.file
  )
    throw new Error(
      "5MiB 이하의 JPEG 또는 PNG 사진을 선택해주세요. 크기를 확인할 수 없는 사진은 사용할 수 없습니다."
    );
  return { type, size };
}

export function appendPhoto(form, asset, field = "image") {
  if (!(asset.file instanceof File)) throw new Error("사진 파일을 선택해주세요.");
  form.append(field, asset.file, asset.file.name);
}
