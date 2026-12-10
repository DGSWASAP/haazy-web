import { positiveId } from "../services/api/id";
import { ROUTES } from "./routes";

const boards = [
  [ROUTES.LOST_FOUND_DETAIL, "id", "분실물·습득물"],
  [ROUTES.ERRAND_DETAIL, "id", "심부름"],
  [ROUTES.HOME, "postId", "커뮤니티"],
].map(([pathname, idParam, board]) => ({
  pathname,
  idParam,
  board,
  // 채팅에 저장되는 링크는 발신 기기의 개발 서버 주소나 플랫폼에 의존하지 않는다.
  prefix: `haazyrn://${pathname.replace("/(tabs)/", "/")}?${idParam}=`,
}));

export function sharedPostMessage(post) {
  const destination = boards.find(({ pathname }) => pathname === post.path);
  if (!destination) throw new Error("공유할 게시글을 확인해주세요.");
  const { prefix, idParam, board } = destination;
  const title = typeof post.title === "string" ? post.title.trim() : "";
  const preview = Array.from(title || board)
    .slice(0, 100)
    .join("");
  return `${preview}\n${prefix}${positiveId(post.params?.[idParam])}`;
}

export function readSharedPost(text) {
  if (typeof text !== "string") return null;
  const split = text.lastIndexOf("\n");
  if (split < 1) return null;
  const link = text.slice(split + 1);
  const destination = boards.find(({ prefix }) => link.startsWith(prefix));
  if (!destination) return null;
  const { prefix, pathname, idParam, board } = destination;
  try {
    const id = positiveId(link.slice(prefix.length));
    return { title: text.slice(0, split), board, href: { pathname, params: { [idParam]: id } } };
  } catch {
    return null;
  }
}
