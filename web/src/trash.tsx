import { useState } from "react";
import { RotateCcw, Trash2 } from "lucide-react";
import { api, cache, post, useAction, useData } from "./data";
import { B, ErrorBox, Loading, Modal } from "./ui";
import s from "./app.module.css";

type Item = { kind: "course" | "quiz"; id: string; title: string };
type Removed = Item & { course?: string; published: boolean };

function path(item: Item) {
  return (item.kind === "course" ? "/courses/" : "/quizzes/") + item.id;
}

function refreshLists() {
  return Promise.all(
    ["/courses", "/trash"].map((key) =>
      cache.invalidateQueries({ queryKey: [key] }),
    ),
  );
}

export function DeleteButton({
  compact,
  disabled,
  onDeleted,
  ...item
}: Item & { compact?: boolean; disabled?: boolean; onDeleted?: () => void }) {
  const [show, setShow] = useState(false);
  const label = "Delete " + item.kind;
  return (
    <>
      <B
        label={compact ? label + " “" + item.title + "”" : label}
        icon={<Trash2 size={17} />}
        isIconOnly={compact}
        tooltip={compact ? label : undefined}
        variant="ghost"
        isDisabled={disabled}
        onClick={() => setShow(true)}
      />
      {show && (
        <ConfirmDelete
          {...item}
          close={() => setShow(false)}
          onDeleted={onDeleted}
        />
      )}
    </>
  );
}

function ConfirmDelete({
  close,
  onDeleted,
  ...item
}: Item & { close: () => void; onDeleted?: () => void }) {
  const { busy, run, error } = useAction();
  return (
    <Modal title={"Delete " + item.kind + "?"} close={() => !busy && close()}>
      <section className={s.stack}>
        <strong>{item.title}</strong>
        <p>
          {item.kind === "course"
            ? "Students will lose access to this course, including its lessons and quizzes."
            : "This quiz and its questions will disappear from the course. Lessons and other quizzes will stay in place."}{" "}
          You can restore it with saved scores from Trash in My courses.
        </p>
        <ErrorBox error={error} />
        <section className={s.row}>
          <B label="Cancel" isDisabled={busy} onClick={close} />
          <B
            label="Move to Trash"
            variant="destructive"
            isLoading={busy}
            onClick={() =>
              run(async () => {
                await api(path(item), "DELETE");
                cache.removeQueries({
                  queryKey: [
                    path(item) + (item.kind === "quiz" ? "/studio" : ""),
                  ],
                });
                await refreshLists();
                close();
                onDeleted?.();
              })
            }
          />
        </section>
      </section>
    </Modal>
  );
}

export function TrashButton() {
  const [show, setShow] = useState(false);
  return (
    <>
      <B
        label="Trash"
        icon={<Trash2 size={17} />}
        variant="ghost"
        onClick={() => setShow(true)}
      />
      {show && <Trash close={() => setShow(false)} />}
    </>
  );
}

function Trash({ close }: { close: () => void }) {
  const { data, error } = useData<Removed[]>("/trash");
  const action = useAction();
  const [notice, setNotice] = useState("");
  return (
    <Modal title="Trash" close={() => !action.busy && close()}>
      <p>Restored items return to their previous draft or published status.</p>
      <p role="status" className={s.good}>
        {notice}
      </p>
      <ErrorBox error={action.error} />
      {!data ? (
        <Loading error={error} />
      ) : !data.length ? (
        <p>Trash is empty.</p>
      ) : (
        data.map((item) => (
          <article key={item.kind + item.id} className={s.line}>
            <section className={s.grow}>
              <strong>{item.title}</strong>
              <small>
                {item.kind === "course" ? "Course" : "Quiz in " + item.course}
                {" · "}
                {item.published ? "Published" : "Draft"}
              </small>
            </section>
            <B
              label="Restore"
              icon={<RotateCcw size={16} />}
              isDisabled={action.busy}
              onClick={() =>
                action.run(async () => {
                  setNotice("");
                  await post(path(item) + "/restore");
                  await refreshLists();
                  setNotice("Restored “" + item.title + "”.");
                })
              }
            />
          </article>
        ))
      )}
    </Modal>
  );
}
