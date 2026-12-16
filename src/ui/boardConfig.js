import { C, E, L } from "../data";
import { getErrandStatusLabel } from "../constants/errands";
import { getLostStatusLabel } from "../constants/lostFound";

export const boardConfig = {
  community: { title: "커뮤니티", read: C.getPost, tag: (post) => post.category },
  errands: {
    title: "심부름",
    read: E.getErrand,
    tag: (post) => getErrandStatusLabel(post.workflowStatus || post.status),
  },
  lost: { title: "분실물", read: L.getLostItem, tag: getLostStatusLabel },
};
