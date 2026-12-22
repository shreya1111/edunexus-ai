import { useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { CheckboxInput } from "@astryxdesign/core/CheckboxInput";
import {
  Check,
  BookOpen,
  RefreshCw,
  Plus,
  CheckCircle2,
  X,
  Quote,
} from "lucide-react";
import {
  RequestError,
  type Course,
  type Studio,
  type Draft,
  api,
  go,
  post,
  useData,
  useAction,
} from "./data";
import { B, Field, Area, Back, Loading, Status, ErrorBox, Modal } from "./ui";
import s from "./app.module.css";
import { DeleteButton } from "./trash";
function Evidence({ q }: { q: Draft }) {
  const start = q.passage.indexOf(q.quote);
  return (
    <article className={s.evidence}>
      <header className={s.row}>
        <Quote size={20} />
        <h3>Source passage</h3>
      </header>
      <small>
        {q.source} / {q.location}
      </small>
      <p>
        {q.passage.slice(0, start)}
        <mark>{q.quote}</mark>
        {q.passage.slice(start + q.quote.length)}
      </p>
      <small>
        Check that the highlighted text supports exactly one answer. Review for
        ambiguity before approval.
      </small>
    </article>
  );
}
function Editor({
  q,
  busy,
  act,
  canReplace,
  replace,
  edit,
  set,
}: {
  edit: Draft;
  set: (v: Draft) => void;
  q: Draft;
  busy: boolean;
  act: (name: string, body?: object) => void;
  canReplace: boolean;
  replace: () => void;
}) {
  const [show, toggle] = useState(true),
    [reject, confirm] = useState(false);
  const [fallback, showInline] = useState(false);
  const drawer = useRef<HTMLDialogElement>(null);
  const dirty = edit !== q && JSON.stringify(edit) !== JSON.stringify(q);
  function change(fields: Partial<Draft>) {
    set({ ...edit, ...fields });
  }
  function reveal() {
    const d = drawer.current!;
    if (matchMedia("(max-width: 64rem)").matches) {
      if (d.showModal) d.showModal();
      else showInline(!fallback);
    } else toggle(!show);
  }
  const path = "/questions/" + q.id;
  function save() {
    const {
      revision,
      stem,
      options,
      correctOptionId,
      explanation,
      difficulty,
      chunkId,
      quote,
    } = edit;
    act(path, {
      revision,
      stem,
      options,
      correctOptionId,
      explanation,
      difficulty,
      chunkId,
      quote,
    });
  }
  return (
    <>
      <section className={s.stack}>
        <header className={s.between}>
          <Status
            ok={q.approved && !dirty}
            yes="Approved"
            no={dirty ? "Unsaved changes" : "Needs review"}
          />
          <small>{q.difficulty}</small>
        </header>
        <small role="status">
          {dirty
            ? "Save to check this edit."
            : q.feedback ||
              (q.verification === "demo"
                ? "Sampling example · Manual source check"
                : "Gemini checked this revision. Confirm it against the source.")}
        </small>
        <Area
          label="Question"
          value={edit.stem}
          onChange={(stem) => change({ stem })}
          rows={3}
        />
        <button className={s.link} onClick={reveal}>
          <BookOpen size={17} /> {q.source} / {q.location}
        </button>
        {fallback && <Evidence q={q} />}
        <fieldset className={s.stack}>
          <legend>Choose the correct answer</legend>
          {edit.options.map((o, i) => (
            <section className={s.option} key={o.id}>
              <label>
                <input
                  type="radio"
                  aria-label={"Correct answer " + o.id}
                  name="correct"
                  checked={edit.correctOptionId === o.id}
                  onChange={() => change({ correctOptionId: o.id })}
                />
                <strong>{o.id}</strong>
              </label>
              <Field
                label={"Option " + o.id}
                isLabelHidden
                width="100%"
                value={o.text}
                onChange={(text) =>
                  change({
                    options: edit.options.map((x, j) =>
                      i === j ? { ...o, text } : x,
                    ),
                  })
                }
              />
            </section>
          ))}
        </fieldset>
        <Area
          label="Explanation"
          value={edit.explanation}
          onChange={(explanation) => change({ explanation })}
          rows={3}
        />
        {dirty ||
        ["pending", "unavailable", "failed"].includes(q.verification) ? (
          <>
            <small>Saving creates a new revision and clears approval.</small>
            <section className={s.row}>
              <B
                label={dirty ? "Save revision" : "Verify again"}
                isDisabled={!dirty && q.verification === "failed"}
                variant="primary"
                isLoading={busy}
                onClick={save}
              />
              {dirty ? (
                <B label="Discard edits" onClick={() => set(q)} />
              ) : (
                <>
                  <B
                    label="Regenerate"
                    isDisabled={busy || !canReplace}
                    onClick={replace}
                  />
                  <B
                    label="Reject"
                    isDisabled={busy}
                    onClick={() => confirm(true)}
                  />
                </>
              )}
            </section>
          </>
        ) : (
          <section className={s.row}>
            <B
              label={q.approved ? "Approved" : "Approve"}
              icon={<Check size={17} />}
              isDisabled={busy || q.approved}
              variant="primary"
              onClick={() => act(path + "/approve", { revision: q.revision })}
            />
            <B
              label="Regenerate"
              icon={<RefreshCw size={15} />}
              isDisabled={busy || !canReplace}
              onClick={replace}
            />
            <B
              label="Reject"
              variant="ghost"
              isDisabled={busy}
              onClick={() => confirm(true)}
            />
          </section>
        )}
      </section>
      <aside className={s.source}>
        {show ? (
          <Evidence q={q} />
        ) : (
          <B label="Show source" onClick={() => toggle(true)} />
        )}
      </aside>
      <dialog className={s.drawer} ref={drawer} aria-label="Source passage">
        <B
          label="Close source"
          icon={<X size={18} />}
          onClick={() => drawer.current?.close()}
        />
        <Evidence q={q} />
      </dialog>
      {reject && (
        <Modal title="Reject this draft?" close={() => confirm(false)}>
          <section className={s.stack}>
            <p>
              This removes the draft from review. Existing published versions
              stay unchanged.
            </p>
            <B
              label="Reject draft"
              variant="destructive"
              onClick={() => {
                confirm(false);
                act(path + "/reject", { revision: q.revision });
              }}
            />
          </section>
        </Modal>
      )}
    </>
  );
}
export default function StudioPage({
  course,
  id,
  demo,
}: {
  course: string;
  id: string;
  demo: boolean;
}) {
  const path = "/quizzes/" + id;
  const { data: quiz, error, refetch } = useData<Studio>(path + "/studio");
  const c = useData<Course>("/courses/" + course);
  const [edits, setEdits] = useState<Record<string, Draft>>({});
  const [selected, pick] = useState(""),
    [more, open] = useState(false),
    [notice, notify] = useState("");
  const [count, amount] = useState("3"),
    [difficulty, level] = useState("Medium"),
    [sources, choose] = useState<string[] | null>(null);
  const { busy, error: warning, run } = useAction();
  const materials =
    sources ?? c.data?.materials.slice(0, 12).map((x) => x.id) ?? [];
  const ready = useData<{ configured: boolean; model?: string }>("/provider");
  const coverage = useQuery({
    queryKey: [
      path,
      "coverage",
      materials,
      quiz?.questions.map((x) => x.revision),
    ],
    enabled: !!quiz && materials.length > 0 && materials.length <= 12,
    queryFn: () =>
      post<{
        remaining: number | null;
        coverage: {
          name: string;
          selected: number;
          total: number;
          excluded: number;
          partial?: number;
        }[];
      }>(path + "/coverage", { materials }),
  });
  const [working, work] = useState("");
  const [retry, offerRetry] = useState<{
    revision?: string;
    replace?: string;
    settings: string;
  }>();
  const settings = JSON.stringify([materials, count, difficulty]);
  const left = coverage.data?.remaining;
  const canReplace =
    materials.length > 0 &&
    materials.length <= 12 &&
    !!coverage.data?.coverage.some((x) => x.selected > 0) &&
    !!ready.data?.configured &&
    (!demo || !!left);
  if (!quiz || !c.data) return <Loading error={error || c.error} />;
  const list = quiz.questions,
    approved = list.filter((x) => x.approved && !edits[x.revision]),
    q = list.find((x) => x.id === selected) || list[0];

  function generate(replace?: string, repeated = false) {
    if (!canReplace || (!replace && left != null && +count > left)) return;
    offerRetry(undefined);
    work("Generating and checking drafts…");
    run(async () => {
      notify("");
      const res = await post<{ ids: string[] }>(path + "/generate", {
        count: replace ? 1 : +count,
        difficulty,
        materials,
        replace,
        revision: replace ? q.revision : undefined,
      }).catch((err: unknown) => {
        if (
          !repeated &&
          err instanceof RequestError &&
          [503, 504].includes(err.status)
        ) {
          offerRetry({
            replace,
            revision: replace ? q.revision : undefined,
            settings,
          });
        }
        throw err;
      });
      await refetch();
      pick(res.ids[0]);
      open(false);
      notify(
        replace
          ? "Replacement ready for review."
          : res.ids.length +
              " draft" +
              (res.ids.length === 1 ? "" : "s") +
              " ready for review.",
      );
    });
  }
  function act(url: string, body?: object) {
    offerRetry(undefined);
    run(async () => {
      notify("");
      const edit = !url.endsWith("/approve") && !url.endsWith("/reject");
      work(edit ? "Saving and checking this revision…" : "Updating draft…");
      await api(url, edit ? "PATCH" : "POST", body);
      await refetch();
      notify(
        edit
          ? "Revision saved. Check the source again."
          : url.endsWith("/approve")
            ? "Revision approved."
            : "Draft rejected.",
      );
    });
  }
  return (
    <>
      <Back label={c.data.title} to={"/course/" + course} />
      <header className={s.between}>
        <section>
          <h1>{quiz.title}</h1>
          <p>
            Review studio / {quiz.minutes} min{" "}
            {quiz.version > 0 && " / Published version " + quiz.version}
          </p>
        </section>
        <section className={s.row}>
          <DeleteButton
            kind="quiz"
            id={id}
            title={quiz.title}
            disabled={busy}
            onDeleted={() => go("/course/" + course)}
          />
          {q && (
            <B
              label={more ? "Close settings" : "Add questions"}
              icon={<Plus size={16} />}
              onClick={() => open(!more)}
            />
          )}
          <B
            label={"Publish approved (" + approved.length + ")"}
            variant="primary"
            isDisabled={
              !approved.length || busy || list.some((x) => !!edits[x.revision])
            }
            onClick={() =>
              run(async () => {
                work("Publishing approved revisions…");
                await post(path + "/publish", {
                  revisions: approved.map((x) => x.revision),
                });
                await refetch();
                notify(
                  "Quiz published. Publish the course to make it available to students.",
                );
              })
            }
          />
        </section>
      </header>
      <p>
        <strong>{demo ? "Offline demo" : "Live Gemini"}</strong>{" "}
        {demo ? (
          <>
            Six fixed examples. Difficulty changes the label only.{" "}
            <a href="/api/sampling">Download Sampling.docx</a>
          </>
        ) : ready.data?.configured ? (
          "Selected text, prior prompts and saved edits go to Gemini. Check every answer before approval."
        ) : (
          "Set GEMINI_MODEL and GEMINI_API_KEY on the server."
        )}
      </p>
      <ErrorBox
        error={warning || coverage.error?.message || ready.error?.message}
      />
      {warning &&
        retry &&
        settings === retry.settings &&
        (!retry.replace || retry.revision === q?.revision) && (
          <B
            label="Retry generation once"
            isDisabled={busy || !canReplace}
            onClick={() => generate(retry.replace, true)}
          />
        )}
      {warning.includes("Refresh") && (
        <B
          label="Refresh drafts"
          onClick={() =>
            run(async () => {
              await refetch();
              await coverage.refetch();
            })
          }
        />
      )}
      {left != null && (
        <small role="status">
          {left} unused demo examples.{" "}
          {left === 0 &&
            (list.length
              ? "Start another quiz or select other material."
              : "Upload Sampling.docx or set PROVIDER=gemini on the server.")}
        </small>
      )}
      <p role="status" className={s.good}>
        {busy ? working || "Working…" : notice}
      </p>
      {(!q || more) && (
        <form
          className={s.generator}
          onSubmit={(e) => {
            e.preventDefault();
            generate();
          }}
        >
          <section className={s.stack}>
            <h2>Source materials</h2>
            <small role="status">
              {materials.length} of 12 selected. Choose 1 to 12 lessons.
              {c.data.materials.length > 12 &&
                " The first 12 start selected. Deselect one to choose another."}
            </small>
            {c.data.materials.map((m) => (
              <CheckboxInput
                key={m.id}
                label={m.name}
                isDisabled={
                  busy || (materials.length >= 12 && !materials.includes(m.id))
                }
                value={materials.includes(m.id)}
                onChange={(v) =>
                  choose(
                    v
                      ? [...materials, m.id]
                      : materials.filter((k) => k !== m.id),
                  )
                }
              />
            ))}
            {coverage.data?.coverage.map((x, i) => (
              <small key={i}>
                {x.name} · {x.selected}/{x.total} passages ·{" "}
                {x.total - x.selected} skipped ({x.excluded} sensitive)
                {x.partial ? " · " + x.partial + " partial" : ""}
              </small>
            ))}
          </section>
          <section className={s.stack}>
            <section className={s.pair}>
              <label>
                Questions
                <input
                  type="number"
                  value={count}
                  min="1"
                  max="10"
                  required
                  onChange={(e) => amount(e.target.value)}
                />
              </label>
              <label>
                Difficulty
                <select
                  value={difficulty}
                  onChange={(e) => level(e.target.value)}
                >
                  {["Easy", "Medium", "Hard"].map((v) => (
                    <option key={v}>{v}</option>
                  ))}
                </select>
              </label>
            </section>
            {left != null && left > 0 && +count > left && (
              <small role="status">
                Reduce the question count to {left} or fewer.
              </small>
            )}
            <B
              label={demo ? "Generate demo drafts" : "Generate with Gemini"}
              type="submit"
              isDisabled={!canReplace || (left != null && +count > left)}
              variant="primary"
              isLoading={busy}
            />
          </section>
        </form>
      )}
      {q && (
        <section className={s.studio}>
          <aside>
            <h3>Questions ({list.length})</h3>
            <section className={s.index}>
              {list.map((r, i) => (
                <button
                  className={s.item}
                  aria-current={q.id === r.id ? "step" : undefined}
                  key={r.id}
                  onClick={() => pick(r.id)}
                >
                  {r.approved && !edits[r.revision] ? (
                    <CheckCircle2 size={17} aria-label="Approved" />
                  ) : (
                    <strong>{String(i + 1).padStart(2, "0")}</strong>
                  )}
                  <section>
                    {edits[r.revision] ? "Unsaved — " : ""}
                    {r.stem}
                  </section>
                </button>
              ))}
            </section>
            <small>
              {demo
                ? "Demo drafts use local examples."
                : "Regeneration sends selected text to Gemini."}
            </small>
          </aside>
          <Editor
            key={q.revision}
            q={q}
            edit={edits[q.revision] || q}
            set={(v) =>
              setEdits((prev) => {
                const out = { ...prev };
                if (JSON.stringify(q) === JSON.stringify(v))
                  delete out[q.revision];
                else out[q.revision] = v;
                return out;
              })
            }
            act={act}
            busy={busy}
            canReplace={canReplace}
            replace={() => generate(q.id)}
          />
        </section>
      )}
    </>
  );
}
