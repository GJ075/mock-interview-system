"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { FormEvent, useEffect, useRef, useState } from "react";

import { SiteHeader } from "@/components/SiteHeader";
import { api, ApiError, DecisionInfo, SessionDetail } from "@/lib/api";
import { clearStoredToken, getStoredToken } from "@/lib/auth";

const CATEGORY_LABEL: Record<string, string> = {
  tech: "技术知识",
  project: "项目深挖",
  scenario: "场景题",
  behavior: "行为题",
};

const DIFFICULTY_LABEL: Record<string, string> = {
  easy: "简单",
  medium: "适中",
  hard: "困难",
};

function formatClock(totalSeconds: number): string {
  const safe = Math.max(0, Math.floor(totalSeconds));
  const minutes = Math.floor(safe / 60);
  const seconds = safe % 60;
  return `${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")}`;
}

function formatNumber(value: number | null | undefined, digits = 1): string {
  return typeof value === "number" && Number.isFinite(value) ? value.toFixed(digits) : "—";
}

function draftKey(sessionId: number, turnId: number): string {
  return `mock_interview_draft_${sessionId}_${turnId}`;
}

function pauseKey(sessionId: number): string {
  return `mock_interview_timer_pause_${sessionId}`;
}

type TimerPauseRecord = {
  turnId: number;
  sessionRemaining: number;
  questionRemaining: number;
  savedAt: number;
};

function readTimerPause(sessionId: number): TimerPauseRecord | null {
  try {
    const raw = window.localStorage.getItem(pauseKey(sessionId));
    if (!raw) return null;
    const parsed = JSON.parse(raw) as TimerPauseRecord;
    return typeof parsed.turnId === "number" ? parsed : null;
  } catch {
    return null;
  }
}

function formatPercent(value: number | null | undefined): string {
  return typeof value === "number" && Number.isFinite(value)
    ? `${(value * 100).toFixed(1)}%`
    : "—";
}

export default function InterviewSessionPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const sessionId = Number(params.id);
  const [token, setToken] = useState<string | null>(null);
  const [checkedAuth, setCheckedAuth] = useState(false);
  const [session, setSession] = useState<SessionDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [evaluating, setEvaluating] = useState(false);
  const [evalError, setEvalError] = useState<string | null>(null);
  const [answer, setAnswer] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [lastDecision, setLastDecision] = useState<DecisionInfo | null>(null);
  const [sessionRemaining, setSessionRemaining] = useState(0);
  const [questionRemaining, setQuestionRemaining] = useState(0);
  const [modeFallback, setModeFallback] = useState(false);
  const [consentOpen, setConsentOpen] = useState(false);
  const [consentGranted, setConsentGranted] = useState(false);
  const [recording, setRecording] = useState(false);
  const [recordingSeconds, setRecordingSeconds] = useState(0);
  const [voiceBusy, setVoiceBusy] = useState(false);
  const [micError, setMicError] = useState<string | null>(null);
  const [transcript, setTranscript] = useState("");
  const [audioPreviewUrl, setAudioPreviewUrl] = useState<string | null>(null);
  const [audioLoading, setAudioLoading] = useState(false);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const recordTimerRef = useRef<number | null>(null);
  const recordStartedAtRef = useRef<number>(0);
  const uploadInProgressRef = useRef(false);
  const [rerecordTurnId, setRerecordTurnId] = useState<number | null>(null);
  const [timerPaused, setTimerPaused] = useState(false);
  const sessionRef = useRef<SessionDetail | null>(null);
  const sessionRemainingRef = useRef(0);
  const questionRemainingRef = useRef(0);
  const timerPausedRef = useRef(false);

  function syncTimers(detail: SessionDetail) {
    sessionRef.current = detail;
    let nextSessionRemaining = 0;
    let nextQuestionRemaining = 0;
    if (detail.status === "created") {
      // 未开始：展示完整时长，不启动倒计时、不报超时
      nextSessionRemaining = detail.duration_limit;
      nextQuestionRemaining = detail.current_turn?.per_question_limit_sec ?? 0;
    } else if (detail.status === "in_progress") {
      nextSessionRemaining = detail.remaining_seconds;
      nextQuestionRemaining = detail.current_turn?.question_remaining_seconds ?? 0;
      // 离线/隐藏期间暂停计时：同一题的暂停记录优先于服务端剩余（离线时长不计）
      const pause = detail.current_turn ? readTimerPause(detail.id) : null;
      if (pause && detail.current_turn && pause.turnId === detail.current_turn.id) {
        nextSessionRemaining = Math.min(
          detail.duration_limit,
          Math.max(nextSessionRemaining, pause.sessionRemaining),
        );
        nextQuestionRemaining = Math.min(
          detail.current_turn.per_question_limit_sec,
          Math.max(nextQuestionRemaining, pause.questionRemaining),
        );
      }
    }
    sessionRemainingRef.current = nextSessionRemaining;
    questionRemainingRef.current = nextQuestionRemaining;
    setSessionRemaining(nextSessionRemaining);
    setQuestionRemaining(nextQuestionRemaining);
  }

  useEffect(() => {
    const storedToken = getStoredToken();
    if (!storedToken || !Number.isInteger(sessionId) || sessionId < 1) {
      setCheckedAuth(true);
      setLoading(false);
      return;
    }
    setToken(storedToken);
    let cancelled = false;

    api
      .session(storedToken, sessionId)
      .then((detail) => {
        if (cancelled) {
          return;
        }
        setSession(detail);
        syncTimers(detail);
      })
      .catch((err) => {
        if (cancelled) {
          return;
        }
        if (err instanceof ApiError && err.status === 401) {
          clearStoredToken();
          setToken(null);
        } else {
          setError(err instanceof ApiError ? err.message : "加载面试失败");
        }
      })
      .finally(() => {
        if (!cancelled) {
          setCheckedAuth(true);
          setLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [sessionId]);

  useEffect(() => {
    sessionRef.current = session;
  }, [session]);

  useEffect(() => {
    if (
      !session ||
      session.status !== "in_progress" ||
      session.current_turn?.status === "answered"
    ) {
      return;
    }
    const timer = window.setInterval(() => {
      if (timerPausedRef.current || document.hidden) {
        return;
      }
      sessionRemainingRef.current = Math.max(0, sessionRemainingRef.current - 1);
      questionRemainingRef.current = Math.max(0, questionRemainingRef.current - 1);
      setSessionRemaining(sessionRemainingRef.current);
      setQuestionRemaining(questionRemainingRef.current);
    }, 1000);
    return () => window.clearInterval(timer);
  }, [session?.id, session?.status, session?.current_turn?.id, session?.current_turn?.status]);

  // 页面隐藏/关闭时记录剩余时间，回来时扣除离线时长（即暂停计时）
  useEffect(() => {
    function savePause() {
      const current = sessionRef.current;
      if (!current || current.status !== "in_progress" || !current.current_turn) {
        return;
      }
      try {
        const record: TimerPauseRecord = {
          turnId: current.current_turn.id,
          sessionRemaining: sessionRemainingRef.current,
          questionRemaining: questionRemainingRef.current,
          savedAt: Date.now(),
        };
        window.localStorage.setItem(pauseKey(current.id), JSON.stringify(record));
      } catch {
        // localStorage 不可用时仅靠隐藏暂停
      }
    }
    function handleVisibility() {
      if (document.hidden) {
        timerPausedRef.current = true;
        setTimerPaused(true);
        savePause();
      } else {
        timerPausedRef.current = false;
        setTimerPaused(false);
      }
    }
    document.addEventListener("visibilitychange", handleVisibility);
    window.addEventListener("beforeunload", savePause);
    window.addEventListener("pagehide", savePause);
    return () => {
      document.removeEventListener("visibilitychange", handleVisibility);
      window.removeEventListener("beforeunload", savePause);
      window.removeEventListener("pagehide", savePause);
    };
  }, []);

  useEffect(() => {
    const turn = session?.current_turn;
    if (turn && turn.status === "transcribed") {
      setTranscript(turn.answer_text ?? turn.asr_raw_text ?? "");
    } else {
      setTranscript("");
    }
    setConsentGranted(false);
    setModeFallback(false);
    setMicError(null);
    setAudioPreviewUrl((previous) => {
      if (previous) {
        URL.revokeObjectURL(previous);
      }
      return null;
    });
  }, [session?.current_turn?.id, session?.current_turn?.status]);

  // 文字草稿按 session+turn 持久化，刷新/重进恢复
  useEffect(() => {
    const turn = session?.current_turn;
    if (!session || !turn || turn.status === "answered" || turn.status === "transcribed") {
      return;
    }
    try {
      setAnswer(window.localStorage.getItem(draftKey(session.id, turn.id)) ?? "");
    } catch {
      setAnswer("");
    }
  }, [session?.id, session?.current_turn?.id, session?.current_turn?.status]);

  function handleAnswerChange(value: string) {
    setAnswer(value);
    const turn = sessionRef.current?.current_turn;
    if (!sessionRef.current || !turn) {
      return;
    }
    try {
      if (value) {
        window.localStorage.setItem(draftKey(sessionRef.current.id, turn.id), value);
      } else {
        window.localStorage.removeItem(draftKey(sessionRef.current.id, turn.id));
      }
    } catch {
      // 草稿保存失败不阻断作答
    }
  }

  function clearDraft(turnId: number | null | undefined) {
    if (!turnId) return;
    try {
      window.localStorage.removeItem(draftKey(sessionId, turnId));
    } catch {
      // ignore
    }
  }

  useEffect(() => {
    if (recording && recordingSeconds >= 120) {
      stopRecording();
    }
  }, [recording, recordingSeconds]);

  useEffect(() => {
    return () => {
      if (mediaRecorderRef.current) {
        mediaRecorderRef.current.onstop = null;
        try {
          mediaRecorderRef.current.stop();
        } catch {
          // recorder may already be inactive
        }
      }
      if (recordTimerRef.current !== null) {
        window.clearInterval(recordTimerRef.current);
      }
      if (mediaStreamRef.current) {
        mediaStreamRef.current.getTracks().forEach((track) => track.stop());
      }
    };
  }, []);

  async function refreshSession(authToken: string) {
    try {
      const detail = await api.session(authToken, sessionId);
      setSession(detail);
      syncTimers(detail);
      return detail;
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearStoredToken();
        setToken(null);
      }
      throw err;
    }
  }

  async function handleRefresh() {
    if (!token || submitting) {
      return;
    }
    setError(null);
    try {
      await refreshSession(token);
      setNotice("已同步最新面试状态");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "刷新状态失败");
    }
  }

  function stopTracks() {
    if (recordTimerRef.current !== null) {
      window.clearInterval(recordTimerRef.current);
      recordTimerRef.current = null;
    }
    if (mediaStreamRef.current) {
      mediaStreamRef.current.getTracks().forEach((track) => track.stop());
      mediaStreamRef.current = null;
    }
  }

  function stopRecording() {
    const recorder = mediaRecorderRef.current;
    if (recorder && recorder.state !== "inactive") {
      recorder.stop();
    }
    stopTracks();
  }

  async function startRecording() {
    if (!token || !session || recording || voiceBusy) {
      return;
    }
    setMicError(null);
    setError(null);
    setNotice(null);
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      setMicError("当前浏览器不支持录音，请改用文字作答。");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true },
      });
      mediaStreamRef.current = stream;
      const candidates = [
        "audio/webm;codecs=opus",
        "audio/webm",
        "audio/ogg;codecs=opus",
        "audio/mp4",
      ];
      const mimeType = candidates.find((type) => MediaRecorder.isTypeSupported(type));
      const recorder = mimeType
        ? new MediaRecorder(stream, { mimeType })
        : new MediaRecorder(stream);
      mediaRecorderRef.current = recorder;
      chunksRef.current = [];
      recorder.ondataavailable = (event) => {
        if (event.data && event.data.size > 0) {
          chunksRef.current.push(event.data);
        }
      };
      recorder.onstop = () => {
        const blob = new Blob(chunksRef.current, {
          type: recorder.mimeType || "audio/webm",
        });
        const seconds = Math.max(
          1,
          Math.round((Date.now() - recordStartedAtRef.current) / 1000),
        );
        chunksRef.current = [];
        mediaRecorderRef.current = null;
        stopTracks();
        setRecording(false);
        setRecordingSeconds(0);
        if (blob.size > 0) {
          void uploadVoice(blob, seconds);
        }
      };
      recorder.onerror = () => {
        stopTracks();
        mediaRecorderRef.current = null;
        setRecording(false);
        setRecordingSeconds(0);
        setMicError("录音过程出现错误，请重试或改用文字作答。");
      };
      recordStartedAtRef.current = Date.now();
      setRecordingSeconds(0);
      setRecording(true);
      recorder.start(250);
      recordTimerRef.current = window.setInterval(() => {
        setRecordingSeconds((value) => value + 1);
      }, 1000);
    } catch {
      stopTracks();
      mediaRecorderRef.current = null;
      setRecording(false);
      setRecordingSeconds(0);
      setMicError("无法访问麦克风，请检查浏览器录音权限或设备；也可以改用文字作答。");
    }
  }

  function handleRequestRecord() {
    if (!currentTurn || recording || voiceBusy || submitting) {
      return;
    }
    if (!consentGranted) {
      setConsentOpen(true);
      return;
    }
    void startRecording();
  }

  function handleConsentAgree() {
    setConsentOpen(false);
    setConsentGranted(true);
    void startRecording();
  }

  async function uploadVoice(blob: Blob, seconds: number) {
    if (!token || !session || uploadInProgressRef.current) {
      return;
    }
    uploadInProgressRef.current = true;
    setVoiceBusy(true);
    setError(null);
    setNotice("正在上传录音并转写，请稍候…");
    try {
      const result = await api.submitVoiceAnswer(token, session.id, blob, seconds, true);
      if (result.degraded && result.fallback_mode === "text") {
        setModeFallback(true);
        setNotice(result.message);
        try {
          await refreshSession(token);
        } catch {
          // session refresh is best-effort; fallback UI still works
        }
        return;
      }
      setTranscript(result.answer_text ?? result.asr_raw_text ?? "");
      setRerecordTurnId(null);
      await refreshSession(token);
      setNotice("转写完成，请核对或修正后确认提交");
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearStoredToken();
        setToken(null);
        return;
      }
      if (err instanceof ApiError && err.status === 409) {
        setError("当前题目状态已变化，已为你刷新到最新状态");
        try {
          await refreshSession(token);
        } catch {
          // ignore refresh errors after conflict
        }
        return;
      }
      setError(err instanceof ApiError ? err.message : "上传录音失败，请重试或改用文字作答");
    } finally {
      uploadInProgressRef.current = false;
      setVoiceBusy(false);
    }
  }

  async function handleConfirmTranscript() {
    if (!token || !session || !currentTurn || !transcript.trim() || submitting || voiceBusy) {
      return;
    }
    setSubmitting(true);
    setError(null);
    setNotice(null);
    setLastDecision(null);
    let confirmed = false;
    try {
      await api.correctAsr(token, session.id, currentTurn.id, transcript.trim(), true);
      confirmed = true;
      const result = await api.nextStep(token, session.id);
      setSession(result.session);
      syncTimers(result.session);
      setLastDecision(result.decision);
      setRerecordTurnId(null);
      setTranscript("");
      setAudioPreviewUrl((previous) => {
        if (previous) {
          URL.revokeObjectURL(previous);
        }
        return null;
      });
      setNotice(
        result.decision.action === "followup"
          ? "面试官对你的回答进行了追问"
          : result.decision.action === "next"
            ? "已进入下一题"
            : "面试已全部完成",
      );
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearStoredToken();
        setToken(null);
        return;
      }
      if (confirmed) {
        try {
          await refreshSession(token);
        } catch {
          // ignore refresh errors after confirmation
        }
        setError("转写已确认，但获取下一步失败，请点击“刷新状态”重试");
      } else {
        setError(err instanceof ApiError ? err.message : "确认转写失败，请重试");
      }
    } finally {
      setSubmitting(false);
    }
  }

  async function handlePlayRecording() {
    if (!token || !session || !currentTurn || audioLoading) {
      return;
    }
    setAudioLoading(true);
    setError(null);
    try {
      const blob = await api.turnAudio(token, session.id, currentTurn.id);
      setAudioPreviewUrl((previous) => {
        if (previous) {
          URL.revokeObjectURL(previous);
        }
        return URL.createObjectURL(blob);
      });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "加载录音失败，请稍后重试");
    } finally {
      setAudioLoading(false);
    }
  }

  async function handleNextOnly() {
    if (!token || submitting) {
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const result = await api.nextStep(token, sessionId);
      setRerecordTurnId(null);
      setSession(result.session);
      syncTimers(result.session);
      setLastDecision(result.decision);
      setNotice(
        result.decision.action === "followup"
          ? "面试官进行了追问"
          : result.decision.action === "next"
            ? "已进入下一题"
            : "面试已完成",
      );
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearStoredToken();
        setToken(null);
      } else {
        setError(err instanceof ApiError ? err.message : "继续面试失败");
      }
    } finally {
      setSubmitting(false);
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !session || !answer.trim() || submitting) {
      return;
    }
    setSubmitting(true);
    setError(null);
    setNotice(null);
    setLastDecision(null);
    let answerSaved = false;
    try {
      const submittedTurnId = session.current_turn?.id;
      await api.submitAnswer(token, session.id, answer.trim());
      answerSaved = true;
      clearDraft(submittedTurnId);
      const result = await api.nextStep(token, session.id);
      setSession(result.session);
      syncTimers(result.session);
      setLastDecision(result.decision);
      setAnswer("");
      setNotice(
        result.decision.action === "followup"
          ? "面试官对你的回答进行了追问"
          : result.decision.action === "next"
            ? "已进入下一题"
            : "面试已全部完成",
      );
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearStoredToken();
        setToken(null);
        return;
      }
      if (answerSaved) {
        setNotice("回答已保存，正在恢复下一步状态");
        try {
          await refreshSession(token);
        } catch {
          setError("回答已保存，但获取下一步失败，请点击“刷新状态”重试");
        }
      } else if (err instanceof ApiError && err.status === 409) {
        setError("当前题目状态已变化，已为你刷新到最新状态");
        try {
          await refreshSession(token);
        } catch {
          setError("当前题目状态已变化，请刷新页面重试");
        }
      } else {
        setError(err instanceof ApiError ? err.message : "提交回答失败，请稍后重试");
      }
    } finally {
      setSubmitting(false);
    }
  }

  async function handleFinish() {
    if (!token || !session || submitting) {
      return;
    }
    if (!window.confirm("确定要结束本场面试吗？结束后可在回放中查看全部问答。")) {
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const detail = await api.finishSession(token, session.id);
      setSession(detail);
      syncTimers(detail);
      setNotice("面试已结束");
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearStoredToken();
        setToken(null);
      } else {
        setError(err instanceof ApiError ? err.message : "结束面试失败");
      }
    } finally {
      setSubmitting(false);
    }
  }

  const shell = (content: React.ReactNode) => (
    <div className="relative min-h-screen overflow-hidden">
      <div className="paper-grid pointer-events-none absolute inset-x-0 top-0 h-[560px]" />
      <div className="pointer-events-none absolute -right-24 top-24 h-80 w-80 rounded-full bg-[#dce8de] blur-3xl" />
      <div className="relative">
        <SiteHeader />
        <main className="mx-auto max-w-6xl px-6 pb-16 lg:px-10">{content}</main>
      </div>
    </div>
  );

  if (!checkedAuth || loading) {
    return shell(
      <div className="mt-10 rounded-2xl border border-[#173f33]/10 bg-[#fbf9f4]/80 p-10 text-center text-sm text-[#637068]">
        正在加载面试…
      </div>,
    );
  }

  if (!token) {
    return shell(
      <section className="mt-10 rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/90 p-8 text-center shadow-paper sm:p-12">
        <h1 className="font-display text-3xl text-[#17231e]">登录后继续面试</h1>
        <p className="mt-3 text-sm leading-7 text-[#637068]">
          请使用创建本场面试的学生账号登录，刷新页面后会自动恢复到当前题目。
        </p>
        <Link
          href="/login"
          className="mt-6 inline-flex rounded-sm bg-[#173f33] px-6 py-3 text-sm font-medium text-[#f8f5ee] transition hover:bg-[#215443]"
        >
          前往登录
        </Link>
      </section>,
    );
  }

  if (!session) {
    return shell(
      <section className="mt-10 rounded-2xl border border-[#b44b37]/25 bg-[#fbf9f4] p-8 text-center shadow-paper">
        <h1 className="font-display text-3xl text-[#17231e]">无法打开本场面试</h1>
        <p className="mt-3 text-sm leading-7 text-[#637068]">
          {error ?? "面试不存在或你没有访问权限。"}
        </p>
        <div className="mt-6 flex flex-wrap justify-center gap-3">
          <Link
            href="/interview"
            className="rounded-sm bg-[#173f33] px-5 py-3 text-sm font-medium text-[#f8f5ee] transition hover:bg-[#215443]"
          >
            返回模拟面试
          </Link>
          <button
            type="button"
            onClick={handleRefresh}
            className="rounded-sm border border-[#173f33]/20 px-5 py-3 text-sm font-medium text-[#33473d]"
          >
            重试
          </button>
        </div>
      </section>,
    );
  }

  const degradedEvents = session.degraded_events ?? [];

  async function handleEvaluate() {
    if (!token || evaluating) {
      return;
    }
    setEvaluating(true);
    setEvalError(null);
    try {
      await api.evaluateSession(token, sessionId);
      router.push(`/interview/${sessionId}/report`);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearStoredToken();
        setToken(null);
      } else {
        setEvalError(err instanceof ApiError ? err.message : "生成评估报告失败");
      }
    } finally {
      setEvaluating(false);
    }
  }

  if (session.status !== "in_progress" && session.status !== "created") {
    const evaluated = session.status === "evaluated";
    return shell(
      <>
        <section className="mt-10 rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-8 shadow-paper sm:p-10">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <p className="text-[11px] font-semibold tracking-[0.2em] text-[#a24c2f]">
                {evaluated ? "INTERVIEW EVALUATED" : "INTERVIEW COMPLETED"}
              </p>
              <h1 className="mt-3 font-display text-4xl text-[#17231e]">
                {evaluated ? "本场面试已生成评估报告。" : "本场面试已完成。"}
              </h1>
              <p className="mt-3 text-sm leading-7 text-[#637068]">
                {session.position_name} · {DIFFICULTY_LABEL[session.difficulty] ?? session.difficulty}{" "}
                难度 · {session.interviewer_style}风格
              </p>
            </div>
            <span className="rounded-full bg-[#dce8de] px-3 py-1 text-[11px] font-medium text-[#23604d]">
              {evaluated ? "已评估" : "已完成"}
            </span>
          </div>

          <div className="mt-8 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            {[
              ["完成主题", `${session.completed_main_questions} / ${session.total_questions}`],
              ["追问次数", `${session.followup_count}`],
              ["整场用时", formatClock(session.elapsed_seconds)],
              ["时长时间", formatClock(session.duration_limit)],
              ["作答模式", session.mode === "text" ? "文字" : "语音"],
            ].map(([label, value]) => (
              <div key={label} className="rounded-xl bg-[#f3eee3] px-4 py-4">
                <p className="text-xs text-[#87938b]">{label}</p>
                <p className="mt-2 font-display text-2xl text-[#223c31]">{value}</p>
              </div>
            ))}
          </div>

          <p className="mt-6 rounded-xl border border-[#173f33]/10 bg-[#f7f3ea] px-4 py-3 text-sm leading-7 text-[#637068]">
            {evaluated
              ? "评分引擎已逐题逐维完成评分：内容 4 维（技术正确性、知识深度、逻辑严谨性、岗位匹配度）；语音作答另含表达 3 维（语速、清晰度、自信度）；文字作答的表达维标注「无语音数据」。每个分数均附带评分依据并引用回答原句，可查看雷达图、同岗位均值并导出 Markdown / PDF 报告。"
              : "点击「生成评估报告」，评分引擎将逐题逐维评分并给出评分依据（引用回答原句）；文字作答的表达 3 维标注「无语音数据」，不编造分数。生成后可查看雷达图、同岗位均值并导出报告。"}
          </p>
          {evalError && (
            <p role="alert" className="mt-3 text-sm text-[#8f3523]">
              {evalError}
            </p>
          )}

          <div className="mt-7 flex flex-wrap gap-3">
            {evaluated ? (
              <Link
                href={`/interview/${session.id}/report`}
                className="rounded-sm bg-[#173f33] px-6 py-3 text-sm font-medium text-[#f8f5ee] transition hover:bg-[#215443]"
              >
                查看评估报告
              </Link>
            ) : (
              <button
                type="button"
                onClick={handleEvaluate}
                disabled={evaluating}
                className="rounded-sm bg-[#173f33] px-6 py-3 text-sm font-medium text-[#f8f5ee] transition hover:bg-[#215443] disabled:opacity-60"
              >
                {evaluating ? "评分引擎正在逐题评估…" : "生成评估报告"}
              </button>
            )}
            <Link
              href={`/interview/${session.id}/replay`}
              className="rounded-sm border border-[#173f33]/20 px-6 py-3 text-sm font-medium text-[#33473d] transition hover:border-[#173f33]/40"
            >
              查看本场回放
            </Link>
            <Link
              href="/interview"
              className="rounded-sm border border-[#173f33]/20 px-6 py-3 text-sm font-medium text-[#33473d] transition hover:border-[#173f33]/40"
            >
              再开始一场
            </Link>
            <Link
              href="/me"
              className="px-3 py-3 text-sm font-medium text-[#526158] transition hover:text-[#173f33]"
            >
              返回个人中心
            </Link>
          </div>
        </section>
      </>,
    );
  }

  const currentTurn = session.current_turn;
  const asrDegraded = degradedEvents.some((event) => event.stage === "asr");
  const isVoiceMode = session.mode === "voice" && !modeFallback && !asrDegraded;
  const features = currentTurn?.speech_features ?? null;
  const isCreated = session.status === "created";
  const questionOver =
    session.status === "in_progress" && Boolean(currentTurn) && questionRemaining <= 0;
  const sessionOver =
    session.status === "in_progress" && (sessionRemaining <= 0 || session.session_timed_out);
  const progressPercent = Math.min(
    100,
    Math.round((session.completed_main_questions / Math.max(1, session.total_questions)) * 100),
  );

  return shell(
    <div className="py-8 lg:py-10">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="flex items-center gap-3 text-[11px] font-semibold tracking-[0.24em] text-[#a24c2f]">
            <span className="h-px w-9 bg-[#a24c2f]" />
            {isCreated ? "SIMULATED INTERVIEW · NOT STARTED" : "SIMULATED INTERVIEW · IN PROGRESS"}
          </div>
          <h1 className="mt-3 font-display text-3xl text-[#17231e] sm:text-4xl">
            {session.position_name} 模拟面试
          </h1>
          <p className="mt-2 text-sm text-[#637068]">
            {DIFFICULTY_LABEL[session.difficulty] ?? session.difficulty} 难度 ·{" "}
            {session.interviewer_style}风格 ·{" "}
            {session.mode === "voice"
              ? isVoiceMode
                ? "语音作答"
                : "语音转文字兜底"
              : "文字作答"}{" "}
            · 面试编号 #{session.id}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={handleRefresh}
            disabled={submitting}
            className="rounded-sm border border-[#173f33]/18 bg-[#fbf9f4]/80 px-4 py-2.5 text-sm font-medium text-[#33473d] transition hover:border-[#173f33]/35 disabled:opacity-60"
          >
            刷新状态
          </button>
          <button
            type="button"
            onClick={handleFinish}
            disabled={submitting}
            className="rounded-sm border border-[#b44b37]/30 bg-[#fbf9f4]/80 px-4 py-2.5 text-sm font-medium text-[#8f3523] transition hover:bg-[#f7e4de] disabled:opacity-60"
          >
            结束面试
          </button>
        </div>
      </div>

      {degradedEvents.length > 0 && (
        <div
          role="status"
          className="mt-5 rounded-xl border border-[#a24c2f]/25 bg-[#f8ece5] px-5 py-4 text-sm leading-7 text-[#7d4b3d]"
        >
          <p className="font-semibold text-[#5d2a1c]">当前处于降级模式</p>
          <p className="mt-1">
            {degradedEvents.map((event) => event.message).join(" ")}
          </p>
        </div>
      )}

      {lastDecision && (
        <div
          role="status"
          className="mt-5 rounded-xl border border-[#173f33]/12 bg-[#e9efe9] px-5 py-3 text-sm text-[#2f5547]"
        >
          {lastDecision.action === "followup"
            ? "面试官根据你的回答继续追问，请结合具体细节补充说明。"
            : lastDecision.action === "next"
              ? "本题已结束，进入下一题。"
              : "所有题目已完成，面试结束。"}
        </div>
      )}

      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1fr)_310px]">
        <div className="min-w-0 space-y-6">
          {session.opening_text && (
            <section className="rounded-2xl border border-[#173f33]/10 bg-[#f4f0e6]/85 p-5">
              <p className="text-[11px] font-semibold tracking-[0.18em] text-[#87938b]">
                面试官开场
              </p>
              <p className="mt-2 text-sm leading-7 text-[#4e5e55]">{session.opening_text}</p>
            </section>
          )}

          {currentTurn ? (
            <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-6 shadow-paper sm:p-8">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded-full bg-[#173f33] px-3 py-1 text-[11px] font-medium text-[#f8f5ee]">
                    第 {currentTurn.question_index + 1} / {session.total_questions} 题
                  </span>
                  {currentTurn.is_followup && (
                    <span className="rounded-full bg-[#f4ddd5] px-3 py-1 text-[11px] font-semibold text-[#95402e]">
                      追问 {currentTurn.followup_number} / 2
                    </span>
                  )}
                  <span className="rounded-full border border-[#173f33]/12 px-3 py-1 text-[11px] text-[#526158]">
                    {CATEGORY_LABEL[currentTurn.category] ?? currentTurn.category}
                  </span>
                </div>
                <span className="font-mono text-xs text-[#87938b]">
                  难度 {currentTurn.difficulty} / 5
                </span>
              </div>

              <div className="mt-6 border-l-2 border-[#2d6a55]/50 pl-5">
                <p className="whitespace-pre-line font-display text-2xl leading-[1.6] text-[#17231e]">
                  {currentTurn.question_text}
                </p>
              </div>

              {currentTurn.status === "answered" ? (
                <div className="mt-7 rounded-2xl border border-[#173f33]/12 bg-[#f7f3ea] p-5 sm:p-6">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <p className="text-sm font-semibold text-[#223c31]">本题答案已提交</p>
                      <p className="mt-1 text-xs leading-6 text-[#78847c]">
                        上次提交后尚未进入下一步，刷新或重进不会丢失；点击继续后系统将判断追问、换题或结束。
                      </p>
                    </div>
                    <span className="rounded-full bg-[#dce8de] px-3 py-1 text-[11px] font-medium text-[#23604d]">
                      已提交 · 待继续
                    </span>
                  </div>
                  <div className="mt-4 rounded-xl border border-[#173f33]/10 bg-[#fdfbf7] px-4 py-3.5">
                    <p className="text-[11px] font-semibold tracking-[0.16em] text-[#87938b]">
                      已提交的答案
                    </p>
                    <p className="mt-1.5 whitespace-pre-line text-sm leading-7 text-[#3f5148]">
                      {currentTurn.answer_text ?? currentTurn.asr_raw_text ?? "（答案已保存）"}
                    </p>
                  </div>
                  {notice && (
                    <p role="status" className="mt-3 rounded-sm border border-[#2d6a55]/20 bg-[#e4efe7] px-4 py-3 text-sm text-[#23604d]">
                      {notice}
                    </p>
                  )}
                  {error && (
                    <p role="alert" className="mt-3 rounded-sm border border-[#b44b37]/25 bg-[#f7e4de] px-4 py-3 text-sm text-[#8f3523]">
                      {error}
                    </p>
                  )}
                  <button
                    type="button"
                    onClick={handleNextOnly}
                    disabled={submitting}
                    className="mt-4 rounded-sm bg-[#173f33] px-6 py-3 text-sm font-medium text-[#f8f5ee] transition hover:bg-[#215443] disabled:cursor-not-allowed disabled:opacity-60"
                  >
                    {submitting ? "正在生成下一步…" : "继续下一步"}
                  </button>
                </div>
              ) : currentTurn.status === "transcribed" && rerecordTurnId !== currentTurn.id ? (
                <div className="mt-7 rounded-2xl border border-[#173f33]/12 bg-[#f7f3ea] p-5 sm:p-6">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <p className="text-sm font-semibold text-[#223c31]">ASR 转写结果</p>
                      <p className="mt-1 text-xs leading-6 text-[#78847c]">
                        请核对转写文本，可修正专有名词、错别字或补充标点；确认后提交并进入追问判断。
                      </p>
                    </div>
                    <span className="rounded-full bg-[#dce8de] px-3 py-1 text-[11px] font-medium text-[#23604d]">
                      待确认
                    </span>
                  </div>

                  <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6">
                    {[
                      ["语速", `${formatNumber(features?.speech_rate_cpm)} 字/分`],
                      ["停顿", `${formatNumber(features?.pause_count ?? undefined, 0)} 次`],
                      ["静默率", formatPercent(features?.silence_ratio)],
                      ["填充词", formatPercent(features?.filler_ratio)],
                      ["ASR 置信度", formatPercent(features?.asr_confidence)],
                      ["录音时长", `${formatNumber(features?.duration_sec)} 秒`],
                    ].map(([label, value]) => (
                      <div key={label} className="rounded-lg bg-[#fdfbf7] px-3 py-2.5">
                        <p className="text-[10px] text-[#87938b]">{label}</p>
                        <p className="mt-1 font-mono text-xs text-[#223c31]">{value}</p>
                      </div>
                    ))}
                  </div>

                  {currentTurn.asr_raw_text &&
                    currentTurn.asr_raw_text !== transcript && (
                      <p className="mt-3 rounded-sm bg-[#efe9dc] px-3 py-2 text-xs leading-6 text-[#6b6255]">
                        原始转写：{currentTurn.asr_raw_text}
                      </p>
                    )}

                  <div className="mt-4 flex items-center justify-between">
                    <label
                      htmlFor="voice_transcript"
                      className="text-sm font-medium text-[#33473d]"
                    >
                      转写文本（可修正）
                    </label>
                    <span className="font-mono text-[11px] text-[#87938b]">
                      {transcript.length} / 5000
                    </span>
                  </div>
                  <textarea
                    id="voice_transcript"
                    name="voice_transcript"
                    rows={7}
                    maxLength={5000}
                    value={transcript}
                    onChange={(event) => setTranscript(event.target.value)}
                    className="mt-2 w-full resize-y rounded-xl border border-[#173f33]/18 bg-[#fdfbf7] px-4 py-4 text-sm leading-7 text-[#17231e] outline-none transition focus:border-[#2d6a55] focus:ring-2 focus:ring-[#2d6a55]/15"
                  />

                  {(questionOver || sessionOver) && (
                    <div
                      role="alert"
                      className="mt-3 rounded-sm border border-[#b44b37]/25 bg-[#f7e4de] px-4 py-3 text-sm leading-6 text-[#8f3523]"
                    >
                      {sessionOver
                        ? "整场面试时间已到：确认提交后系统将结束本场面试并记录超时标记。"
                        : "本题作答时间已超过建议时长：确认提交后会记录本题超时标记。"}
                    </div>
                  )}

                  {notice && (
                    <p
                      role="status"
                      className="mt-3 rounded-sm border border-[#2d6a55]/20 bg-[#e4efe7] px-4 py-3 text-sm text-[#23604d]"
                    >
                      {notice}
                    </p>
                  )}
                  {error && (
                    <p
                      role="alert"
                      className="mt-3 rounded-sm border border-[#b44b37]/25 bg-[#f7e4de] px-4 py-3 text-sm text-[#8f3523]"
                    >
                      {error}
                    </p>
                  )}

                  <div className="mt-4 flex flex-wrap items-center gap-3">
                    <button
                      type="button"
                      onClick={handleConfirmTranscript}
                      disabled={submitting || voiceBusy || !transcript.trim()}
                      className="rounded-sm bg-[#173f33] px-6 py-3 text-sm font-medium text-[#f8f5ee] transition hover:bg-[#215443] disabled:cursor-not-allowed disabled:opacity-60"
                    >
                      {submitting ? "正在确认并生成下一步…" : "确认并提交"}
                    </button>
                    <button
                      type="button"
                      onClick={handlePlayRecording}
                      disabled={audioLoading}
                      className="rounded-sm border border-[#173f33]/20 px-5 py-3 text-sm font-medium text-[#33473d] transition hover:border-[#173f33]/40 disabled:opacity-60"
                    >
                      {audioLoading ? "正在加载录音…" : "播放我的录音"}
                    </button>
                    {session.mode === "voice" && (
                      <button
                        type="button"
                        disabled={submitting || voiceBusy}
                        onClick={() => {
                          if (
                            !window.confirm(
                              "确定要重新录音吗？新录音上传转写后将替换本题当前转写结果。",
                            )
                          ) {
                            return;
                          }
                          setRerecordTurnId(currentTurn.id);
                          setConsentGranted(true);
                          setError(null);
                          setNotice("已回到录音状态，录制完成后将重新转写本题");
                          setAudioPreviewUrl((previous) => {
                            if (previous) URL.revokeObjectURL(previous);
                            return null;
                          });
                        }}
                        className="rounded-sm border border-[#173f33]/20 px-5 py-3 text-sm font-medium text-[#33473d] transition hover:border-[#173f33]/40 disabled:opacity-60"
                      >
                        重新录音
                      </button>
                    )}
                    {currentTurn.asr_raw_text &&
                      currentTurn.asr_raw_text !== transcript && (
                        <button
                          type="button"
                          onClick={() =>
                            setTranscript(currentTurn.asr_raw_text ?? transcript)
                          }
                          className="px-2 py-2 text-xs font-medium text-[#526158] hover:text-[#173f33]"
                        >
                          恢复原始转写
                        </button>
                      )}
                  </div>

                  {audioPreviewUrl && (
                    <audio controls src={audioPreviewUrl} className="mt-3 w-full" />
                  )}
                  <p className="mt-3 text-[11px] leading-5 text-[#87938b]">
                    修正后，语速与填充词等文本特征会按修正文本重新计算；停顿、静默率与 ASR 置信度保留自原录音。
                  </p>
                </div>
              ) : isVoiceMode || rerecordTurnId === currentTurn.id ? (
                <div className="mt-7 rounded-2xl border border-[#173f33]/12 bg-[#f7f3ea] p-5 sm:p-6">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <p className="text-sm font-semibold text-[#223c31]">
                        {rerecordTurnId === currentTurn.id ? "重新录音（本题）" : "语音作答"}
                      </p>
                      <p className="mt-1 text-xs leading-6 text-[#78847c]">
                        录音前需明确授权；录音仅用于本题转写与表达特征分析，加密存储，仅你本人可回放，教师不可访问。
                      </p>
                    </div>
                    <span className="rounded-full bg-[#e4e6f2] px-3 py-1 text-[11px] font-medium text-[#3e4a78]">
                      ASR + 表达特征
                    </span>
                  </div>

                  <div className="mt-5 flex flex-wrap items-center gap-4">
                    {recording ? (
                      <button
                        type="button"
                        onClick={stopRecording}
                        disabled={voiceBusy}
                        className="inline-flex items-center gap-2 rounded-sm bg-[#a23f2b] px-6 py-3 text-sm font-medium text-[#fdf8f3] transition hover:bg-[#8f3523] disabled:opacity-60"
                      >
                        停止并上传
                        <span className="font-mono">{formatClock(recordingSeconds)}</span>
                      </button>
                    ) : (
                      <button
                        type="button"
                        onClick={handleRequestRecord}
                        disabled={voiceBusy || submitting}
                        className="rounded-sm bg-[#173f33] px-6 py-3 text-sm font-medium text-[#f8f5ee] transition hover:bg-[#215443] disabled:cursor-not-allowed disabled:opacity-60"
                      >
                        {voiceBusy ? "正在上传并转写…" : "开始录音"}
                      </button>
                    )}
                    {recording && (
                      <span className="flex items-center gap-2 text-sm text-[#a23f2b]">
                        <span className="h-2.5 w-2.5 animate-pulse rounded-full bg-[#b44b37]" />
                        正在录音… 最长 120 秒
                      </span>
                    )}
                    {!recording && !voiceBusy && (
                      <span className="text-xs leading-6 text-[#87938b]">
                        {rerecordTurnId === currentTurn.id
                          ? "重新录音已沿用本题录音授权；停止后自动上传并重新转写。"
                          : "点击开始录音会先弹出授权确认；停止后自动上传并转写。"}
                      </span>
                    )}
                    {rerecordTurnId === currentTurn.id && !recording && !voiceBusy && (
                      <button
                        type="button"
                        onClick={() => setRerecordTurnId(null)}
                        className="rounded-sm border border-[#173f33]/20 px-4 py-2.5 text-sm font-medium text-[#33473d] transition hover:border-[#173f33]/40"
                      >
                        取消重录，回到转写确认
                      </button>
                    )}
                  </div>

                  {micError && (
                    <div
                      role="alert"
                      className="mt-4 rounded-sm border border-[#b44b37]/25 bg-[#f7e4de] px-4 py-3 text-sm leading-6 text-[#8f3523]"
                    >
                      <p>{micError}</p>
                      <button
                        type="button"
                        onClick={() => {
                          setModeFallback(true);
                          setMicError(null);
                          setError(null);
                        }}
                        className="mt-2 font-medium underline underline-offset-2"
                      >
                        改用文字作答
                      </button>
                    </div>
                  )}
                  {notice && (
                    <p
                      role="status"
                      className="mt-3 rounded-sm border border-[#2d6a55]/20 bg-[#e4efe7] px-4 py-3 text-sm text-[#23604d]"
                    >
                      {notice}
                    </p>
                  )}
                  {error && (
                    <p
                      role="alert"
                      className="mt-3 rounded-sm border border-[#b44b37]/25 bg-[#f7e4de] px-4 py-3 text-sm text-[#8f3523]"
                    >
                      {error}
                    </p>
                  )}

                  <p className="mt-4 text-[11px] leading-5 text-[#87938b]">
                    转写完成后可修正文本再确认提交；识别服务不可用时会自动切换为文字作答并保留降级提示。
                  </p>
                </div>
              ) : (
                <form className="mt-7" onSubmit={handleSubmit}>
                  {session.mode === "voice" && (asrDegraded || modeFallback) && (
                    <p
                      role="status"
                      className="mb-4 rounded-sm border border-[#a24c2f]/25 bg-[#f8ece5] px-4 py-3 text-sm leading-6 text-[#7d4b3d]"
                    >
                      语音识别服务不可用，当前已自动切换为文字作答，请直接输入回答；本次不会保存录音文件。
                    </p>
                  )}
                  <div className="flex items-center justify-between">
                    <label
                      htmlFor="answer_text"
                      className="text-sm font-medium text-[#33473d]"
                    >
                      你的回答{session.mode === "voice" ? "（文字兜底）" : ""}
                    </label>
                    <span className="font-mono text-[11px] text-[#87938b]">
                      {answer.length} / 5000
                    </span>
                  </div>
                  <textarea
                    id="answer_text"
                    name="answer_text"
                    rows={9}
                    maxLength={5000}
                    value={answer}
                    onChange={(event) => handleAnswerChange(event.target.value)}
                    placeholder="建议先给结论，再说明原因和例子；如果涉及项目，请说明你的个人贡献与结果。"
                    className="mt-2 w-full resize-y rounded-xl border border-[#173f33]/18 bg-[#fdfbf7] px-4 py-4 text-sm leading-7 text-[#17231e] outline-none transition placeholder:text-[#9a9f98] focus:border-[#2d6a55] focus:ring-2 focus:ring-[#2d6a55]/15"
                  />

                  {(questionOver || sessionOver) && (
                    <div
                      role="alert"
                      className="mt-3 rounded-sm border border-[#b44b37]/25 bg-[#f7e4de] px-4 py-3 text-sm leading-6 text-[#8f3523]"
                    >
                      {sessionOver
                        ? "整场面试时间已到：你仍可提交当前回答，提交后系统将结束本场面试并记录超时标记。"
                        : "本题作答时间已超过建议时长：可以继续提交，系统会记录本题超时标记。"}
                    </div>
                  )}

                  {notice && (
                    <p
                      role="status"
                      className="mt-3 rounded-sm border border-[#2d6a55]/20 bg-[#e4efe7] px-4 py-3 text-sm text-[#23604d]"
                    >
                      {notice}
                    </p>
                  )}
                  {error && (
                    <p
                      role="alert"
                      className="mt-3 rounded-sm border border-[#b44b37]/25 bg-[#f7e4de] px-4 py-3 text-sm text-[#8f3523]"
                    >
                      {error}
                    </p>
                  )}

                  <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
                    <p className="text-xs leading-6 text-[#87938b]">
                      提交后系统会判断追问、换题或结束；文字草稿会自动保存在本机，刷新页面会恢复草稿与当前待答题，提交后草稿清除。
                    </p>
                    <button
                      type="submit"
                      disabled={submitting || !answer.trim()}
                      className="rounded-sm bg-[#173f33] px-7 py-3.5 text-sm font-medium text-[#f8f5ee] transition hover:bg-[#215443] disabled:cursor-not-allowed disabled:opacity-60"
                    >
                      {submitting ? "正在提交并生成下一步…" : "提交回答"}
                    </button>
                  </div>
                </form>
              )}
            </section>
          ) : (
            <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-8 text-center shadow-paper">
              <p className="font-display text-2xl text-[#17231e]">回答已保存</p>
              <p className="mt-2 text-sm leading-7 text-[#637068]">
                当前没有待回答的题目。如果下一步尚未生成，可以点击下方按钮继续。
              </p>
              {error && (
                <p role="alert" className="mt-4 text-sm text-[#8f3523]">
                  {error}
                </p>
              )}
              <button
                type="button"
                onClick={handleNextOnly}
                disabled={submitting}
                className="mt-5 rounded-sm bg-[#173f33] px-6 py-3 text-sm font-medium text-[#f8f5ee] transition hover:bg-[#215443] disabled:opacity-60"
              >
                {submitting ? "正在生成下一步…" : "继续生成下一步"}
              </button>
            </section>
          )}
        </div>

        <aside className="space-y-4 lg:sticky lg:top-6 lg:self-start">
          <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/95 p-5">
            <p className="text-[11px] font-semibold tracking-[0.2em] text-[#a24c2f]">
              TIMER
            </p>
            <div className="mt-4">
              <div className="flex items-baseline justify-between">
                <span className="text-xs text-[#78847c]">整场剩余</span>
                <span
                  className={`font-mono text-3xl ${
                    !isCreated && sessionRemaining <= 60 ? "text-[#a23f2b]" : "text-[#223c31]"
                  }`}
                >
                  {formatClock(sessionRemaining)}
                </span>
              </div>
              <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-[#e7e1d5]">
                <div
                  className="h-full rounded-full bg-[#2d6a55]"
                  style={{
                    width: `${Math.min(
                      100,
                      Math.round(
                        (sessionRemaining / Math.max(1, session.duration_limit)) * 100,
                      ),
                    )}%`,
                  }}
                />
              </div>
            </div>

            <div className="mt-5 border-t border-[#173f33]/10 pt-4">
              <div className="flex items-baseline justify-between">
                <span className="text-xs text-[#78847c]">本题剩余</span>
                <span
                  className={`font-mono text-2xl ${
                    questionOver || questionRemaining <= 30
                      ? "text-[#a23f2b]"
                      : "text-[#23604d]"
                  }`}
                >
                  {currentTurn ? formatClock(questionRemaining) : "--:--"}
                </span>
              </div>
              {(isCreated || timerPaused) && (
                <p className="mt-2 text-[11px] leading-5 text-[#23604d]">
                  {isCreated
                    ? "面试尚未开始，计时未启动，不会报超时。"
                    : "页面隐藏期间计时已暂停，回来后继续。"}
                </p>
              )}
              <p className="mt-2 text-[11px] leading-5 text-[#87938b]">
                单题建议时长{" "}
                {currentTurn ? formatClock(currentTurn.per_question_limit_sec) : "--:--"}，
                超时会记录标记但不会自动丢弃回答。
              </p>
            </div>
          </section>

          <section className="rounded-2xl border border-[#173f33]/12 bg-[#fbf9f4]/90 p-5">
            <p className="text-[11px] font-semibold tracking-[0.2em] text-[#a24c2f]">
              PROGRESS
            </p>
            <div className="mt-4 flex items-end justify-between">
              <div>
                <p className="text-xs text-[#78847c]">已完成主题</p>
                <p className="mt-1 font-display text-3xl text-[#223c31]">
                  {session.completed_main_questions}
                  <span className="text-lg text-[#87938b]"> / {session.total_questions}</span>
                </p>
              </div>
              <span className="font-mono text-xs text-[#526158]">{progressPercent}%</span>
            </div>
            <div className="mt-3 h-2 overflow-hidden rounded-full bg-[#e7e1d5]">
              <div
                className="h-full rounded-full bg-[#2d6a55] transition-all"
                style={{ width: `${progressPercent}%` }}
              />
            </div>
            <dl className="mt-5 space-y-2 border-t border-[#173f33]/10 pt-4 text-xs">
              <div className="flex justify-between">
                <dt className="text-[#78847c]">本场追问</dt>
                <dd className="font-mono text-[#33473d]">{session.followup_count} 次</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-[#78847c]">已用时间</dt>
                <dd className="font-mono text-[#33473d]">{formatClock(session.elapsed_seconds)}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-[#78847c]">追问上限</dt>
                <dd className="text-[#33473d]">单题最多 2 次</dd>
              </div>
            </dl>
          </section>

          <p className="px-1 text-[11px] leading-5 text-[#87938b]">
            提示：中途刷新或关闭页面后重新进入本场面试，会从当前待回答的题目恢复；文字草稿保存在本机，页面隐藏/离线期间计时暂停。
          </p>
        </aside>
      </div>

      {consentOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#17231e]/45 px-4">
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="audio-consent-title"
            className="w-full max-w-lg rounded-2xl border border-[#173f33]/15 bg-[#fbf9f4] p-6 shadow-2xl sm:p-8"
          >
            <p className="text-[11px] font-semibold tracking-[0.2em] text-[#a24c2f]">
              AUDIO CONSENT
            </p>
            <h2
              id="audio-consent-title"
              className="mt-2 font-display text-3xl text-[#17231e]"
            >
              录音授权确认
            </h2>
            <div className="mt-4 space-y-3 text-sm leading-7 text-[#526158]">
              <p>
                本次录音仅用于本场模拟面试的语音转写与表达特征分析（语速、停顿、静默率、填充词比例、ASR
                置信度等）。
              </p>
              <p>
                录音文件将加密后存放在私有目录，仅你本人登录后可回放；教师与其他账号无法访问个人音频。删除能力已上线：你可在个人中心「数据删除与隐私」中一键删除本人面试数据及关联加密音频。
              </p>
              <p className="font-medium text-[#33473d]">
                未授权不会开始录音，也不会保存或处理任何音频。是否同意并开始录音？
              </p>
            </div>
            <div className="mt-6 flex flex-wrap justify-end gap-3">
              <button
                type="button"
                onClick={() => setConsentOpen(false)}
                className="rounded-sm border border-[#173f33]/20 px-5 py-2.5 text-sm font-medium text-[#33473d] transition hover:border-[#173f33]/40"
              >
                取消
              </button>
              <button
                type="button"
                onClick={handleConsentAgree}
                className="rounded-sm bg-[#173f33] px-5 py-2.5 text-sm font-medium text-[#f8f5ee] transition hover:bg-[#215443]"
              >
                同意并开始录音
              </button>
            </div>
          </div>
        </div>
      )}
    </div>,
  );
}
