import { Button } from "@astryxdesign/core/Button";
import { Banner } from "@astryxdesign/core/Banner";
import { Dialog, DialogHeader } from "@astryxdesign/core/Dialog";
import type { ReactNode } from "react";
import { BookOpen, ChevronLeft } from "lucide-react";
import type { Course } from "./data";
import s from "./app.module.css";
export { Button as B };
export { TextInput as Field } from "@astryxdesign/core/TextInput";
export { TextArea as Area } from "@astryxdesign/core/TextArea";
export function Logo() {
  return (
    <strong className={s.logo}>
      <BookOpen size={30} strokeWidth={2.3} />
      EduNexus <em>AI</em>
    </strong>
  );
}
export function ErrorBox({ error }: { error?: string }) {
  return error ? (
    <section role="alert">
      <Banner status="error" title={error} collapsible={false} />
    </section>
  ) : null;
}
export function Loading({ error }: { error?: Error | null }) {
  return error ? (
    <section className={s.stack}>
      <ErrorBox error={error.message} />
      <Button label="Retry" onClick={() => location.reload()} />
    </section>
  ) : (
    <section role="status" className={s.skeleton}>
      Loading…
    </section>
  );
}
export function Modal({
  title,
  close,
  children,
}: {
  title: string;
  close: () => void;
  children: ReactNode;
}) {
  return (
    <Dialog
      isOpen
      onOpenChange={(v) => {
        if (!v) close();
      }}
      purpose="form"
      width={460}
    >
      <DialogHeader
        title={title}
        onOpenChange={(v) => {
          if (!v) close();
        }}
      />
      <section className={s.modal}>{children}</section>
    </Dialog>
  );
}
export function Back({ to, label }: { to: string; label: string }) {
  return (
    <a className={s.back} href={"#" + to}>
      <ChevronLeft size={16} />
      {label}
    </a>
  );
}
export function Progress({ c }: { c: Course }) {
  const { done, total } = c.progress;
  return (
    <section className={s.progress}>
      <strong>
        {done} of {total} complete
      </strong>
      <progress aria-label="Course completion" value={done} max={total || 1} />
    </section>
  );
}
export function Status({
  ok,
  yes = "Published",
  no = "Draft",
}: {
  ok: boolean;
  yes?: string;
  no?: string;
}) {
  return (
    <strong className={ok ? s.success : s.pending}>{ok ? yes : no}</strong>
  );
}
