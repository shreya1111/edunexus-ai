import { useState, useEffect, useRef } from "react";
import { Timer, CheckCircle2 } from "lucide-react";
import {
  api,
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
export default function Exam({ id, course }: { id: string; course: string }) {
  const path = "/attempts/" + id;
  const { data, error, refetch } = useData<Attempt>(path);
  const [remaining, tick] = useState<number | null>(null),
    [i, pick] = useState(0),
    [open, confirm] = useState(false);
  const [answers, update] = useState<Record<string, string>>({}),
    [finished, finish] = useState(false);
  const [pending, setPending] = useState(0),
    [failed, warn] = useState("");
  const queue = useRef(Promise.resolve());
  const action = useAction();
  const expiry = data?.expiry,
    server = data?.serverTime,
    submitted = finished || data?.submitted;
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
    window.addEventListener("online", sync);
    return () => {
      clearInterval(interval);
      document.removeEventListener("visibilitychange", sync);
      window.removeEventListener("online", sync);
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
    saved = { ...data.answers, ...answers };
  const left = total - Object.keys(saved).length;
  function save(optionId: string) {
    const id = q.id;
    update((prev) => ({ ...prev, [id]: optionId }));
    setPending((n) => n + 1);
    queue.current = queue.current.then(async () => {
      try {
        await api(path + "/answers/" + id, "PUT", { optionId });
        warn("");
      } catch (e) {
        update((prev) => {
          if (prev[id] !== optionId) return prev;
          const restored = { ...prev };
          delete restored[id];
          return restored;
        });
        warn("Answer not saved. " + (e as Error).message);
        refetch();
      } finally {
        setPending((n) => n - 1);
      }
    });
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
      <ErrorBox error={failed || action.error} />
      <section className={s.exam}>
        <section>
          <fieldset className={s.answers}>
            <legend>{q.stem}</legend>
            {q.options.map((o, j) => (
              <label key={o.id}>
                <input
                  type="radio"
                  name={q.id}
                  checked={saved[q.id] === o.id}
                  onChange={() => save(o.id)}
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
              {pending
                ? "Saving…"
                : failed
                  ? "Save failed"
                  : saved[q.id]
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
                data-saved={!!saved[x.id]}
                aria-current={j === i ? "step" : undefined}
                aria-label={
                  "Question " +
                  (j + 1) +
                  (saved[x.id] ? " answered" : " unanswered")
                }
                onClick={() => pick(j)}
              >
                {j + 1}
              </button>
            ))}
          </nav>
          <p>{left} unanswered</p>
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
              {left} unanswered. Unanswered questions count as incorrect. You
              cannot retake this quiz.
            </p>
            <ErrorBox error={action.error} />
            <B
              variant="primary"
              label="Submit answers"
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
