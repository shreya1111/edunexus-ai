import { lazy, useState } from "react";
import {
  FileText,
  Files,
  LibraryBig,
  Plus,
  ClipboardCheck,
  UploadCloud,
  Search,
  BookOpen,
  ChevronRight,
} from "lucide-react";
import {
  type Course,
  type Id,
  post,
  api,
  go,
  useAction,
  useData,
} from "./data";
import {
  B,
  Field,
  Area,
  Status,
  ErrorBox,
  Progress,
  Loading,
  Back,
  Modal,
} from "./ui";
import s from "./app.module.css";
import { DeleteButton, TrashButton } from "./trash";
const Reader = lazy(() => import("./reader"));
function CourseForm({ course, close }: { course?: Course; close: () => void }) {
  const [title, name] = useState(course?.title || ""),
    [description, describe] = useState(course?.description || "");
  const { run, error, busy } = useAction();
  return (
    <Modal title={course ? "Edit course" : "New course"} close={close}>
      <form
        className={s.stack}
        onSubmit={(e) => {
          e.preventDefault();
          run(async () => {
            const c = await api<Id>(
              course ? "/courses/" + course.id : "/courses",
              course ? "PATCH" : "POST",
              { title, description },
            );
            close();
            go("/course/" + c.id);
          });
        }}
      >
        <Field
          label="Course title"
          isRequired
          value={title}
          onChange={name}
          placeholder="Signals and systems"
        />
        <Area
          label="Description"
          value={description}
          onChange={describe}
          rows={4}
        />
        <ErrorBox error={error} />
        <B
          label={course ? "Save changes" : "Create course"}
          variant="primary"
          type="submit"
          isLoading={busy}
        />
      </form>
    </Modal>
  );
}
export function Library({ author, mine }: { author: boolean; mine: boolean }) {
  const { data, error, refetch } = useData<Course[]>(
    mine ? "/me/courses" : "/courses",
  );
  const [open, edit] = useState(false),
    [search, filter] = useState("");
  const action = useAction();
  const courses = data?.filter((c) =>
    c.title.toLowerCase().includes(search.trim().toLowerCase()),
  );
  return (
    <section className={s.narrow}>
      <header className={s.between}>
        <h1>
          {author ? "My courses" : mine ? "My learning" : "Course catalogue"}
        </h1>
        {author ? (
          <section className={s.row}>
            <TrashButton />
            <B
              label="New course"
              icon={<Plus size={18} />}
              variant="primary"
              onClick={() => edit(true)}
            />
          </section>
        ) : (
          <B
            label={mine ? "Browse catalogue" : "My learning"}
            href={mine ? "#/" : "#/learn"}
          />
        )}
      </header>
      {open && <CourseForm close={() => edit(false)} />}
      <ErrorBox error={action.error} />
      {data && data.length > 0 && (
        <section className={s.toolbar}>
          <Field
            label="Search courses"
            isLabelHidden
            type="search"
            value={search}
            onChange={filter}
            startIcon={<Search size={17} />}
            placeholder="Search courses"
            hasClear
          />
          <small>
            {courses?.length} {courses?.length === 1 ? "course" : "courses"}
          </small>
        </section>
      )}
      {!courses ? (
        <Loading error={error} />
      ) : !courses.length ? (
        <section className={s.empty}>
          <LibraryBig size={40} />
          <h2>
            {search
              ? "No matches"
              : author
                ? "Create your first course"
                : mine
                  ? "No courses yet"
                  : "No published courses yet"}
          </h2>
          <p>
            {search
              ? "Try a different course title."
              : author
                ? "Start with a title, then upload a lesson to prepare a quiz."
                : mine
                  ? "Enrol from the catalogue to start learning."
                  : "Check back after your instructor publishes a lesson."}
          </p>
          {search ? (
            <B label="Clear search" onClick={() => filter("")} />
          ) : !author && !mine ? (
            <B label="Refresh" onClick={() => refetch()} />
          ) : null}
        </section>
      ) : (
        courses.map((c) => (
          <article key={c.id} className={s.record}>
            <section className={s.book}>
              <BookOpen size={27} />
            </section>
            <section className={s.grow}>
              <h2>{c.title}</h2>
              <p>{c.description}</p>
              <small className={s.row}>
                <Files size={16} />
                {c.lessons} {c.lessons === 1 ? "lesson" : "lessons"}{" "}
                <ClipboardCheck size={16} />
                {c.quizzes} {c.quizzes === 1 ? "quiz" : "quizzes"}
              </small>
            </section>
            {author ? (
              <Status ok={c.published} />
            ) : c.enrolled ? (
              <Progress c={c} />
            ) : null}
            {author || c.enrolled ? (
              <B
                endContent={<ChevronRight size={16} />}
                label={
                  author ? (c.lessons ? "Manage" : "Add lesson") : "Open course"
                }
                href={"#/course/" + c.id}
              />
            ) : (
              <B
                variant="primary"
                isDisabled={action.busy}
                label="Enrol"
                onClick={() =>
                  action.run(async () => {
                    await post("/courses/" + c.id + "/enrol");
                    go("/course/" + c.id);
                  })
                }
              />
            )}
            {author && (
              <DeleteButton compact kind="course" id={c.id} title={c.title} />
            )}
          </article>
        ))
      )}
    </section>
  );
}
function QuizForm({ c, close }: { c: Course; close: () => void }) {
  const [title, name] = useState(""),
    [minutes, time] = useState("10");
  const { run, error, busy } = useAction();
  return (
    <Modal title="New quiz" close={close}>
      <form
        className={s.stack}
        onSubmit={(e) => {
          e.preventDefault();
          run(async () => {
            const q = await post("/courses/" + c.id + "/quizzes", {
              title,
              minutes: +minutes,
            });
            go("/course/" + c.id + "/studio/" + q.id);
          });
        }}
      >
        <Field
          label="Quiz title"
          isRequired
          value={title}
          onChange={name}
          placeholder="Sampling fundamentals"
        />
        <label>
          Minutes{" "}
          <input
            type="number"
            min="1"
            max="120"
            required
            value={minutes}
            onChange={(e) => time(e.target.value)}
          />
        </label>
        <ErrorBox error={error} />
        <B
          label="Open review studio"
          type="submit"
          variant="primary"
          isLoading={busy}
        />
      </form>
    </Modal>
  );
}
export function CoursePage({ id, author }: { id: string; author: boolean }) {
  const path = "/courses/" + id;
  const { data: c, error, refetch } = useData<Course>(path);
  const [modal, open] = useState(""),
    [notice, notify] = useState("");
  const action = useAction();
  if (!c) return <Loading error={error} />;
  if (!author)
    return c.enrolled ? (
      <Reader c={c} refresh={refetch} />
    ) : (
      <Back label="Enrol in the catalogue" to="/" />
    );
  function close() {
    open("");
    refetch();
  }
  return (
    <>
      <Back to="/" label="My courses" />
      <header className={s.between}>
        <h1>{c.title}</h1>
        <section className={s.row}>
          <Status ok={c.published} />
          <B label="Edit course" onClick={() => open("edit")} />
          <DeleteButton
            kind="course"
            id={c.id}
            title={c.title}
            disabled={action.busy}
            onDeleted={() => go("/")}
          />
          {!c.published && (
            <B
              label="Publish course"
              variant="primary"
              isDisabled={!c.lessons || action.busy}
              onClick={() =>
                action.run(async () => {
                  await post(path + "/publish");
                  await refetch();
                  notify("Course published in the catalogue.");
                })
              }
            />
          )}
        </section>
      </header>
      <p>{c.description}</p>
      {modal === "edit" && <CourseForm course={c} close={close} />}
      {modal === "quiz" && <QuizForm c={c} close={close} />}
      <ErrorBox error={action.error} />
      <p role="status" className={s.good}>
        {notice}
      </p>
      <section className={s.columns}>
        <section>
          <h2>Lessons ({c.lessons})</h2>
          <label className={s.drop}>
            <UploadCloud size={32} />
            <strong>{action.busy ? "Working…" : "Upload lesson"}</strong>
            <small>PDF, DOC or DOCX up to 10 MB</small>
            <input
              type="file"
              aria-label="Upload lesson"
              accept=".doc,.pdf,.docx"
              disabled={action.busy}
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (!file) return;
                const data = new FormData();
                data.append("file", file);
                e.target.value = "";
                action.run(async () => {
                  notify("Extracting lesson text and checking file format…");
                  try {
                    await post(path + "/materials", data);
                  } finally {
                    notify("");
                  }
                  await refetch();
                  notify("Lesson ready for review.");
                });
              }}
            />
          </label>
          {c.materials.map((m) => (
            <a
              className={s.line}
              key={m.id}
              href={"/api/materials/" + m.id + "/content"}
            >
              <FileText size={18} />
              {m.name}
            </a>
          ))}
        </section>
        <section>
          <header className={s.between}>
            <h2>Quizzes ({c.quizzes})</h2>
            <B
              icon={<Plus size={17} />}
              label="New quiz"
              variant={c.published ? "secondary" : "primary"}
              isDisabled={!c.lessons}
              onClick={() => open("quiz")}
            />
          </header>
          {!c.quizzes && (
            <p className={s.note}>
              {c.lessons
                ? "Create a timed quiz, check each source and publish approved questions."
                : "Upload a lesson to create your first quiz."}
            </p>
          )}
          {c.tests.map((q) => (
            <article key={q.id} className={s.line}>
              <section className={s.grow}>
                <strong>{q.title}</strong>
                <p>{q.minutes} min</p>
              </section>
              <Status ok={!!q.count} />
              <B label="Review" href={"#/course/" + id + "/studio/" + q.id} />
              <DeleteButton
                compact
                kind="quiz"
                id={q.id}
                title={q.title}
                disabled={action.busy}
                onDeleted={() => {
                  notify("Quiz moved to Trash.");
                  refetch();
                }}
              />
            </article>
          ))}
          {c.published && (
            <small>
              New lessons are visible immediately. Only published quiz versions
              appear to students.
            </small>
          )}
        </section>
      </section>
    </>
  );
}
