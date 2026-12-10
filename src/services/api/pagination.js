const isNonNegativeInteger = value => Number.isSafeInteger(value) && value >= 0;

export function isPageRequest(page, size) {
  return isNonNegativeInteger(page) && Number.isSafeInteger(size) && size >= 1 && size <= 100;
}

export function matchesPage(value, page, size) {
  return (
    Array.isArray(value?.content) &&
    value.page === page &&
    value.size === size &&
    isNonNegativeInteger(value.totalPages) &&
    isNonNegativeInteger(value.totalElements)
  );
}
