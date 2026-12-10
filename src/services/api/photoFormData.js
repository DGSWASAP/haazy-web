export function appendPhoto(form, asset, field = "image") {
  if (!(asset.file instanceof File)) throw new Error("사진 파일을 선택해주세요.");
  form.append(field, asset.file, asset.file.name);
}
