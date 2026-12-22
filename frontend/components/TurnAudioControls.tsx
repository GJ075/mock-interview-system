"use client";

import { useEffect, useState } from "react";

import { api, ApiError } from "@/lib/api";
import { clearStoredToken } from "@/lib/auth";

/**
 * 单条录音播放 + 删除。删除前确认弹窗，成功后回调父级刷新状态
 * （父级应重新拉取回放/报告，失败时本地把 has_audio 置 false）。
 */
export function TurnAudioControls({
  token,
  sessionId,
  turnId,
  onDeleted,
}: {
  token: string;
  sessionId: number;
  turnId: number;
  onDeleted: (turnId: number) => void | Promise<void>;
}) {
  const [audioUrl, setAudioUrl] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [deleted, setDeleted] = useState(false);
  const [controlError, setControlError] = useState<string | null>(null);

  useEffect(() => {
    return () => {
      if (audioUrl) {
        URL.revokeObjectURL(audioUrl);
      }
    };
  }, [audioUrl]);

  async function loadAudio() {
    if (loading || audioUrl || deleting) {
      return;
    }
    setLoading(true);
    setControlError(null);
    try {
      const blob = await api.turnAudio(token, sessionId, turnId);
      setAudioUrl(URL.createObjectURL(blob));
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearStoredToken();
      }
      setControlError(err instanceof ApiError ? err.message : "加载录音失败");
    } finally {
      setLoading(false);
    }
  }

  async function handleDelete() {
    if (deleting) {
      return;
    }
    if (
      !window.confirm(
        "确定要删除本题录音吗？删除后无法恢复回放，文字回答与评分记录保留。",
      )
    ) {
      return;
    }
    setDeleting(true);
    setControlError(null);
    try {
      const result = await api.deleteTurnAudio(token, sessionId, turnId);
      if (!result.deleted) {
        setControlError("删除录音未生效，请稍后重试");
        return;
      }
      setAudioUrl((previous) => {
        if (previous) {
          URL.revokeObjectURL(previous);
        }
        return null;
      });
      setDeleted(true);
      await onDeleted(turnId);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearStoredToken();
      }
      setControlError(err instanceof ApiError ? err.message : "删除录音失败，请稍后重试");
    } finally {
      setDeleting(false);
    }
  }

  if (deleted) {
    return (
      <p role="status" className="mt-3 text-xs text-[#637068]">
        本题录音已删除。
      </p>
    );
  }

  return (
    <div className="mt-3">
      {audioUrl ? (
        <audio controls autoPlay src={audioUrl} className="w-full" />
      ) : null}
      <div className="mt-2 flex flex-wrap items-center gap-2">
        {!audioUrl && (
          <button
            type="button"
            onClick={loadAudio}
            disabled={loading || deleting}
            className="rounded-sm border border-[#173f33]/20 bg-[#fdfbf7] px-4 py-2 text-xs font-medium text-[#33473d] transition hover:border-[#173f33]/40 disabled:opacity-60"
          >
            {loading ? "正在解密加载录音…" : "播放本题录音"}
          </button>
        )}
        <button
          type="button"
          onClick={handleDelete}
          disabled={deleting || loading}
          className="rounded-sm border border-[#b44b37]/30 bg-[#fdfbf7] px-4 py-2 text-xs font-medium text-[#8f3523] transition hover:bg-[#f7e4de] disabled:opacity-60"
        >
          {deleting ? "正在删除录音…" : "删除本题录音"}
        </button>
      </div>
      {controlError && (
        <p role="alert" className="mt-2 text-xs text-[#8f3523]">
          {controlError}
        </p>
      )}
    </div>
  );
}
