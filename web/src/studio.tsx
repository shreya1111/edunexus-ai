import { useRef, useState } from "react";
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
  type Course,
  type Studio,
  type Draft,
  api,
  post,
  useData,
  useAction,
} from "./data";
import { B, Field, Area, Back, Loading, Status, ErrorBox, Modal } from "./ui";
import s from "./app.module.css";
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
  replace,
  edit,
  set,
}: {
  edit: Draft;
  set: (v: Draft) => void;
  q: Draft;
  busy: boolean;
  act: (name: string, body?: object) => void;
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
        {dirty ? (
          <>
            <small>Saving creates a new revision and clears approval.</small>
            <section className={s.row}>
              <B
                label="Save revision"
                variant="primary"
                isLoading={busy}
                onClick={save}
              />
              <B label="Discard edits" onClick={() => set(q)} />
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
              isDisabled={busy}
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
  if (!quiz || !c.data) return <Loading error={error || c.error} />;
  const list = quiz.questions,
    approved = list.filter((x) => x.approved && !edits[x.revision]),
    q = list.find((x) => x.id === selected) || list[0];
  const materials = sources ?? c.data.materials.map((x) => x.id);
  function generate(replace?: string) {
    run(async () => {
      notify("");
      const res = await post<{ ids: string[] }>(path + "/generate", {
        count: replace ? 1 : +count,
        difficulty,
        materials,
        replace,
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
    run(async () => {
      notify("");
      const edit = !url.endsWith("/approve") && !url.endsWith("/reject");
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
      <ErrorBox error={warning} />
      <p role="status" className={s.good}>
        {busy ? "Working…" : notice}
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
            {c.data.materials.map((m) => (
              <CheckboxInput
                key={m.id}
                label={m.name}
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
            <small>
              {demo
                ? "Demo mode uses six local examples from the Sampling lesson. Nothing leaves this server."
                : "Generating or regenerating sends selected lesson text and prior prompts to Google Gemini. Choose only authorised, non-sensitive materials."}
            </small>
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
            <B
              label={demo ? "Generate demo drafts" : "Generate with Gemini"}
              type="submit"
              isDisabled={!materials.length}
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
            replace={() => generate(q.id)}
          />
        </section>
      )}
    </>
  );
}
