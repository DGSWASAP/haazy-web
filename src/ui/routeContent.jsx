import React, { Component, useSyncExternalStore } from "react";

export class RouteContent extends Component {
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

// Route-only loader with React.lazy's default-export contract. Show the
// existing status until the import settles, without waiting for Suspense
// to retire its fallback. Never store props, session data or API results.
export function lazyRoute(load) {
  let request, result;
  const read = () => result;
  const preload = () => request ??= load().then(
    ({ default: View }) => { result = { View }; },
    (error) => {
      result = { error };
      throw error;
    },
  );
  function subscribe(notify) {
    let active = true;
    const settled = () => {
      if (active) notify();
    };
    if (!result) preload().then(settled, settled);
    return () => { active = false; };
  }

  function Route(props) {
    const current = useSyncExternalStore(subscribe, read);
    if (!current) return <div className="state" role="status">불러오는 중…</div>;
    if ("error" in current) throw current.error;
    const { View } = current;
    return <View {...props} />;
  }
  Route.preload = preload;
  Route.hasStarted = () => Boolean(request);
  return Route;
}
