// The server requires this ID for new posts but does not return a display name.
export const COMMUNITY_CATEGORY_ID = 4;

export function communityCategoryLabel(post) {
  const id = String(post.categoryId);
  const isDefault = id === String(COMMUNITY_CATEGORY_ID);
  for (const value of [post.categoryName, post.category?.name]) {
    const name = typeof value === "string" ? value.trim() : "";
    if (!name || (isDefault && name.replace(/\s/g, "") === "카테고리" + id)) continue;
    return name;
  }
  return isDefault || post.categoryId == null ? null : `카테고리 ${id}`;
}
