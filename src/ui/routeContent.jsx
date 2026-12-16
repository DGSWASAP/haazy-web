import React, { Component, Suspense } from "react";

class RouteErrorBoundary extends Component {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <div className="state" role="alert">
        화면을 불러오지 못했습니다. 페이지를 새로고침해 주세요.
        <button type="button" onClick={() => location.reload()}>
          페이지 새로고침
        </button>
      </div>
    );
  }
}

export function RouteLoading() {
  return <div className="state" role="status">불러오는 중…</div>;
}

export function RouteContent({ children }) {
  return (
    <RouteErrorBoundary>
      <Suspense fallback={<RouteLoading />}>
        {children}
      </Suspense>
    </RouteErrorBoundary>
  );
}
