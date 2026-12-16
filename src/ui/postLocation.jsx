import React, { useId, useState } from "react";
import { Feedback, useTask } from "./common";

const waitError = "위치 확인 시간이 지났어요. 다시 시도하거나 장소를 직접 입력해 주세요.";
const unavailable = "위치를 확인할 수 없어요. 장소를 직접 입력해 주세요.";

function currentLocation(signal) {
  return new Promise((resolve, reject) => {
    if (signal.aborted) return resolve();
    // The browser's position timeout may not include the permission prompt.
    // getCurrentPosition itself has no cancellation handle.
    let finished = false;
    const cancel = () => finish();
    const timer = setTimeout(() => finish(waitError), 30000);
    signal.addEventListener("abort", cancel, { once: true });
    function finish(error, value) {
      if (finished) return;
      finished = true;
      clearTimeout(timer);
      signal.removeEventListener("abort", cancel);
      if (error) reject(Error(error));
      else resolve(value);
    }
    try {
      if (!navigator.geolocation) {
        finish("이 브라우저에서는 위치를 사용할 수 없어요. 장소를 직접 입력해 주세요.");
        return;
      }
      navigator.geolocation.getCurrentPosition(
        (position) => {
          const { latitude, longitude } = position?.coords ?? {};
          if (!Number.isFinite(latitude) || Math.abs(latitude) > 90 ||
              !Number.isFinite(longitude) || Math.abs(longitude) > 180) {
            finish(unavailable);
            return;
          }
          finish(null, `위도 ${latitude.toFixed(3)}, 경도 ${longitude.toFixed(3)}`);
        },
        (error) => {
          if (error?.code === 1)
            finish("브라우저에서 위치 권한을 허용하거나 장소를 직접 입력해 주세요.");
          else finish(error?.code === 3 ? waitError : unavailable);
        },
        { timeout: 10000 },
      );
    } catch {
      finish(unavailable);
    }
  });
}

export function PostLocation({ value, onChange, required, request }) {
  const hint = useId();
  const task = useTask();
  const [located, setLocated] = useState(false);

  async function locate() {
    setLocated(false);
    const signal = request.start();
    const label = await currentLocation(signal);
    if (!signal.aborted && label) {
      onChange(label);
      setLocated(true);
    }
  }

  return (
    <>
      <label className="field">
        장소
        <input
          value={value}
          required={required}
          maxLength={255}
          placeholder="예) 본관 1층 도서관"
          aria-describedby={hint}
          onChange={(event) => {
            request.cancel();
            task.setError("");
            setLocated(false);
            onChange(event.target.value);
          }}
        />
      </label>
      <small id={hint}>장소를 직접 입력하거나 현재 위치를 사용하세요. 현재 위치는 위도와 경도로 게시돼요.</small>
      <span className="action">
        <button type="button" disabled={task.busy} aria-describedby={hint} onClick={() => task.run(locate)}>
          현재 위치 사용
        </button>
        {task.busy && <small role="status">위치를 확인하고 있어요…</small>}
        {located && !task.busy && <small role="status">좌표를 입력했어요. 등록 전에 장소를 확인해 주세요.</small>}
        <Feedback task={task} />
      </span>
    </>
  );
}
