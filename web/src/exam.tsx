import { useState, useEffect, useRef } from "react";
import { Timer, CheckCircle2 } from "lucide-react";
import {
  api,
  RequestError,
  cache,
  type Profile,
  post,
  type Course,
  type Attempt,
  useData,
  useAction,
} from "./data";
import { B, Back, ErrorBox, Loading, Modal, Progress } from "./ui";
import s from "./app.module.css";
function Result({ id, course }: { id: string; course: string }) {
  const res = useData<{ score: number; total: number }>(
    "/attempts/" + id + "/result",
  );
  const c = useData<Course>("/courses/" + course);
  if (!res.data || !c.data) return <Loading error={res.error || c.error} />;
  const q = c.data.tests.find((t) => t.attempt === id);
  return (
    <section className={s.result}>
      <CheckCircle2 size={42} />
      <h1>Quiz submitted</h1>
      <p>{q?.title}</p>
      <section className={s.score}>
        <small>Quiz score</small>
        <strong>
          {res.data.score} / {res.data.total}
        </strong>
        <p>{Math.round((100 * res.data.score) / res.data.total)}% correct</p>
      </section>
      <h3>{c.data.title}</h3>
      <Progress c={c.data} />
      <B
        label="Return to course"
        variant="primary"
        href={"#/course/" + course}
      />
    </section>
  );
}
type Save = {
  option: string;
  state: "pending" | "failed" | "saved";
  retryable?: boolean;
  message?: string;
};
type Saves = Record<string, Save>;

function useAnswers(path: string, active: boolean, refresh: () => unknown) {
  const [saves, show] = useState<Saves>({});
  const latest = useRef<Saves>({});
  const queues = useRef<Record<string, Promise<void>>>({});
  const session = useRef<AbortController | null>(null);
  const account = cache.getQueryData<Profile>(["/me"])?.csrf;
  const dirty = active && Object.values(saves).some((x) => x.state !== "saved");
  useEffect(() => {
    if (!active) return;
    const control = new AbortController();
    session.current = control;
    return () => {
      control.abort();
      latest.current = {};
      queues.current = {};
    };
  }, [path, active, account]);

  function save(id: string, option: string) {
    const control = session.current;
    if (!active || !control || control.signal.aborted) return;
    const entry: Save = { option, state: "pending" };
    function write(value: Save) {
      latest.current = { ...latest.current, [id]: value };
      show(latest.current);
    }
    write(entry);
    const current = () =>
      !control.signal.aborted &&
      latest.current[id] === entry &&
      !!account &&
      cache.getQueryData<Profile>(["/me"])?.csrf === account;
    // Serialize PUTs for one question only. Superseded queued changes never leave the tab.
    queues.current[id] = (queues.current[id] ?? Promise.resolve()).then(
      async () => {
        for (const delay of [0, 600, 1800]) {
          if (delay) await new Promise((resolve) => setTimeout(resolve, delay));
          if (!current()) return;
          try {
            if (!navigator.onLine) throw new RequestError(0, "Offline");
            await api(
              path + "/answers/" + id,
              "PUT",
              { optionId: option },
              typeof AbortSignal.any === "function" &&
                typeof AbortSignal.timeout === "function"
                ? AbortSignal.any([control.signal, AbortSignal.timeout(12000)])
                : control.signal,
            );
            if (current()) write({ option, state: "saved" });
            return;
          } catch (e) {
            if (!current()) return;
            const status = e instanceof RequestError ? e.status : 0;
            const retryable = [0, 408, 500, 502, 503, 504].includes(status);
            if (retryable && navigator.onLine && delay < 1800) continue;
            write({
              option,
              state: "failed",
              retryable,
              message: (e as Error).message,
            });
            if (status === 409) refresh();
            return;
          }
        }
      },
    );
  }
  function retry() {
    for (const [id, x] of Object.entries(latest.current))
      if (x.state === "failed" && x.retryable) save(id, x.option);
  }
  useEffect(() => {
    if (!dirty) return;
    function leave(e: Event) {
      if (!window.confirm("Unsaved answers will be lost. Leave this attempt?"))
        e.preventDefault();
    }
    function unload(e: BeforeUnloadEvent) {
      e.preventDefault();
      e.returnValue = true;
    }
    window.addEventListener("beforeunload", unload);
    window.addEventListener("attemptleave", leave);
    return () => {
      window.removeEventListener("beforeunload", unload);
      window.removeEventListener("attemptleave", leave);
    };
  }, [dirty]);
  return { saves, retry, save };
}

export default function Exam({ id, course }: { id: string; course: string }) {
  const path = "/attempts/" + id;
  const { data, error, refetch } = useData<Attempt>(path);
  const [remaining, tick] = useState<number | null>(null),
    [i, pick] = useState(0),
    [open, confirm] = useState(false);
  const [finished, finish] = useState(false);
  const action = useAction();
  const expiry = data?.expiry,
    server = data?.serverTime,
    submitted = finished || data?.submitted;
  const { saves, retry, save } = useAnswers(
    path,
    !!data && !submitted && remaining !== 0,
    refetch,
  );
  useEffect(() => {
    const reconnect = async () => {
      const fresh = await refetch();
      if (fresh.isSuccess && fresh.data && !fresh.data.submitted && !open)
        retry();
    };
    window.addEventListener("online", reconnect);
    return () => window.removeEventListener("online", reconnect);
  }, [refetch, retry, open]);
  useEffect(() => {
    if (!expiry || !server || submitted) return;
    const end = performance.now() + Date.parse(expiry) - Date.parse(server);
    function sync() {
      if (!document.hidden) refetch();
    }
    const interval = setInterval(() => {
      const n = Math.max(0, Math.ceil((end - performance.now()) / 1000));
      tick(n);
      if (n === 0) {
        clearInterval(interval);
        refetch();
      }
    }, 250);
    document.addEventListener("visibilitychange", sync);

    return () => {
      clearInterval(interval);
      document.removeEventListener("visibilitychange", sync);
    };
  }, [expiry, server, submitted, refetch]);
  if (submitted) return <Result id={id} course={course} />;
  if (!data || remaining === 0)
    return error || remaining === 0 ? (
      <section className={s.stack}>
        <h1>Checking submission</h1>
        <Loading error={error} />
        <B label="Check result" onClick={() => refetch()} />
      </section>
    ) : (
      <Loading />
    );
  const q = data.questions[i],
    total = data.questions.length,
    selected = saves[q.id]?.option ?? data.answers[q.id];
  const pending = Object.values(saves).some((x) => x.state === "pending");
  const failed = data.questions.filter((x) => saves[x.id]?.state === "failed");
  const left = data.questions.filter(
    (x) => !data.answers[x.id] && saves[x.id]?.state !== "saved",
  ).length;
  function status(id: string) {
    return saves[id]?.state ?? (data?.answers[id] ? "saved" : "unanswered");
  }
  const time =
    remaining ??
    Math.ceil((Date.parse(data.expiry) - Date.parse(data.serverTime)) / 1000);
  return (
    <section className={s.narrow}>
      <Back label="Leave and resume" to={"/course/" + course} />
      <header className={s.between}>
        <h1>
          Question {i + 1} of {total}
        </h1>
        <strong className={s.timer} role="timer">
          <Timer size={23} />
          {String(Math.floor(time / 60)).padStart(2, "0")}:
          {String(time % 60).padStart(2, "0")}
        </strong>
      </header>
      <section role="status" className={s.warning}>
        {time <= 10
          ? "Ten seconds or less remaining"
          : time <= 60
            ? "One minute or less remaining"
            : ""}
      </section>
      <ErrorBox error={action.error} />
      {failed.length > 0 && (
        <section role="alert" className={s.stack}>
          <strong>
            Unsaved questions ·{" "}
            {failed.map((x) => data.questions.indexOf(x) + 1).join(", ")}
          </strong>
          <p>
            {saves[failed[0].id].message} Only saved answers survive refresh or
            leaving this page. The timer keeps running.
          </p>
          {failed.some((x) => saves[x.id].retryable) && (
            <B label="Retry unsaved answers" onClick={retry} />
          )}
        </section>
      )}
      <section className={s.exam}>
        <section>
          <fieldset className={s.answers}>
            <legend>{q.stem}</legend>
            {q.options.map((o, j) => (
              <label key={o.id}>
                <input
                  type="radio"
                  name={q.id}
                  checked={selected === o.id}
                  onChange={() => save(q.id, o.id)}
                />
                <strong>{"ABCD"[j]}</strong>
                {o.text}
              </label>
            ))}
          </fieldset>
          <footer className={s.between}>
            <B
              label="Previous"
              isDisabled={i === 0}
              onClick={() => pick(i - 1)}
            />
            <small role="status">
              {status(q.id) === "pending"
                ? "Saving…"
                : status(q.id) === "failed"
                  ? "Unsaved"
                  : selected
                    ? "Answer saved"
                    : "Unanswered"}
            </small>
            <B
              label="Next"
              isDisabled={i === total - 1}
              onClick={() => pick(i + 1)}
            />
          </footer>
        </section>
        <aside>
          <h3>Questions</h3>
          <nav aria-label="Questions" className={s.row}>
            {data.questions.map((x, j) => (
              <button
                key={x.id}
                className={s.number}
                data-saved={status(x.id) === "saved"}
                aria-current={j === i ? "step" : undefined}
                aria-label={"Question " + (j + 1) + (" " + status(x.id))}
                onClick={() => pick(j)}
              >
                {j + 1}
              </button>
            ))}
          </nav>
          <p>{left} without a saved answer</p>
          <B
            width="100%"
            variant="primary"
            label="Submit quiz"
            isDisabled={!!pending}
            onClick={() => confirm(true)}
          />
        </aside>
      </section>
      {open && (
        <Modal title="Submit quiz?" close={() => confirm(false)}>
          <section className={s.stack}>
            <p>
              {failed.length > 0 &&
                "Unsaved selections may be lost. Only answers received by the server count. "}{" "}
              {left} unanswered. Unanswered questions count as incorrect. You
              cannot retake this quiz.
            </p>
            <ErrorBox error={action.error} />
            <B
              variant="primary"
              isDisabled={pending}
              label={
                failed.length ? "Submit saved answers only" : "Submit answers"
              }
              isLoading={action.busy}
              onClick={() =>
                action.run(async () => {
                  await post(path + "/submit");
                  finish(true);
                })
              }
            />
          </section>
        </Modal>
      )}
    </section>
  );
}
