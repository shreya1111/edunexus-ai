import { useState } from "react";
import { CheckCircle2, FileText, Download, Clock } from "lucide-react";
import {
  type Course,
  type Attempt,
  api,
  post,
  go,
  useData,
  useAction,
} from "./data";
import { B, Progress, ErrorBox, Back, Loading, Modal } from "./ui";
import s from "./app.module.css";
export default function Reader({
  c,
  refresh,
}: {
  c: Course;
  refresh: () => Promise<unknown>;
}) {
  const next = c.materials.find((m) => !m.completed);
  const [selected, pick] = useState(next?.id || c.materials[0].id),
    [start, confirm] = useState("");
  const m = c.materials.find((m) => m.id === selected)!;
  const quiz = c.tests.find((q) => q.id === start);
  const action = useAction();
  const { data, error } = useData<{ text: string; location: string }[]>(
    "/materials/" + m.id + "/passages",
  );
  const route = (id: string) => go("/course/" + c.id + "/attempt/" + id);
  return (
    <>
      <Back label="My learning" to="/learn" />
      <header className={s.between}>
        <h1>{c.title}</h1>
        <Progress c={c} />
      </header>
      <section className={s.reader}>
        <aside>
          <h3>Course contents</h3>
          {c.materials.map((l) => (
            <button
              className={s.item}
              aria-current={m.id === l.id ? "page" : undefined}
              key={l.id}
              onClick={() => pick(l.id)}
            >
              {l.completed ? (
                <CheckCircle2 aria-label="Completed" size={18} />
              ) : (
                <FileText size={18} />
              )}
              <section>
                {l.name}
                {(l === m || l === next) && (
                  <small>{l === m ? "Current lesson" : "Next lesson"}</small>
                )}
              </section>
            </button>
          ))}
          {c.tests.map((q) => (
            <section className={s.test} key={q.id}>
              <h3>{q.title}</h3>
              <small className={s.row}>
                <Clock size={15} />
                {q.minutes} min / {q.count} {q.count === 1 ? "question" : "questions"}
              </small>
              {q.score !== null && (
                <strong>
                  Score {q.score} / {q.count}
                </strong>
              )}
              <B
                label={
                  q.score !== null
                    ? "View result"
                    : q.attempt
                      ? "Resume quiz"
                      : "Start quiz"
                }
                variant="primary"
                onClick={() => (q.attempt ? route(q.attempt) : confirm(q.id))}
              />
            </section>
          ))}
        </aside>
        <article className={s.paper}>
          <header className={s.between}>
            <small>{m.name}</small>
            <B
              label="Download"
              size="sm"
              icon={<Download size={16} />}
              href={"/api/materials/" + m.id + "/content"}
            />
          </header>
          {!data ? (
            <Loading error={error} />
          ) : (
            data.map((p, i) => (
              <section key={i}>
                <small>{p.location}</small>
                {i === 0 && p.text.length < 100 ? (
                  <h2>{p.text}</h2>
                ) : (
                  <p>{p.text}</p>
                )}
              </section>
            ))
          )}
          <ErrorBox error={action.error} />
          {m.completed ? (
            <strong className={s.good}>Lesson complete</strong>
          ) : (
            <B
              label="Mark complete"
              isLoading={action.busy}
              isDisabled={!data}
              icon={<CheckCircle2 size={17} />}
              onClick={() =>
                action.run(async () => {
                  await api("/materials/" + m.id + "/completion", "PUT");
                  await refresh();
                })
              }
            />
          )}
        </article>
      </section>
      {quiz && (
        <Modal title={quiz.title} close={() => confirm("")}>
          <section className={s.stack}>
            <p>
              You have {quiz.minutes} minutes and one attempt. The timer keeps
              running if you leave. Saved answers are submitted when time
              expires.
            </p>
            <ErrorBox error={action.error} />
            <B
              label="Begin attempt"
              variant="primary"
              isLoading={action.busy}
              onClick={() =>
                action.run(async () =>
                  route(
                    (await post<Attempt>("/quizzes/" + quiz.id + "/attempts"))
                      .id,
                  ),
                )
              }
            />
          </section>
        </Modal>
      )}
    </>
  );
}
