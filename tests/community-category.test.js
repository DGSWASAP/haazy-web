import test from "node:test";
import assert from "node:assert/strict";
import { COMMUNITY_CATEGORY_ID, communityCategoryLabel } from "../src/constants/community.js";

test("the required default ID does not become a community badge", () => {
  assert.equal(COMMUNITY_CATEGORY_ID, 4);
  for (const categoryId of [4, "4"]) {
    for (const name of [undefined, null, " ", "카테고리4", "카테고리 4", " 카테고리\u00a0 4 "]) {
      assert.equal(communityCategoryLabel({ categoryId, categoryName: name }), null);
      assert.equal(communityCategoryLabel({ categoryId, category: { name } }), null);
    }
  }
});

test("real names and non-default groups stay visible", () => {
  for (const categoryName of ["학교 행사", "카테고리 4 안내", "카테고리 40", "기본 분류"]) {
    assert.equal(communityCategoryLabel({ categoryId: 4, categoryName }), categoryName);
  }
  assert.equal(communityCategoryLabel({
    categoryId: 4, categoryName: "카테고리4", category: { name: "소식" },
  }), "소식");
  assert.equal(communityCategoryLabel({ categoryId: 14 }), "카테고리 14");
  assert.equal(communityCategoryLabel({ categoryId: 14, categoryName: "동아리" }), "동아리");
});
