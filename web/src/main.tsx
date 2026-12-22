import "@astryxdesign/core/reset.css";
import "@astryxdesign/core/astryx.css";
import "@fontsource-variable/public-sans";
import "@fontsource-variable/source-serif-4";
import { Theme, defineTheme } from "@astryxdesign/core/theme";
import { themes, defaultThemeSlug } from "../astryx-themes";
import { Tab, TabList } from "@astryxdesign/core/TabList";
import { createRoot } from "react-dom/client";
import { lazy, Suspense, useEffect, useState } from "react";
import { QueryClientProvider } from "@tanstack/react-query";
import {
  GraduationCap,
  Presentation,
  LogOut,
  BookOpenText,
} from "lucide-react";
import { B, Logo, Field, Loading, ErrorBox } from "./ui";
import { cache, useData, useAction, go, post, type Profile } from "./data";
import { Library, CoursePage } from "./courses";
import s from "./app.module.css";
const StudioPage = lazy(() => import("./studio")),
  Exam = lazy(() => import("./exam"));
const theme = defineTheme({
  name: "paper",
  extends: themes[defaultThemeSlug],
  radius: { base: 4, multiplier: 1 },
  typography: {
    body: {
      family: "Public Sans Variable",
      fallbacks: "system-ui, sans-serif",
    },
  },
  tokens: {
    "--color-border-control": ["#788398", "#788398"],
    "--color-accent": ["#224BC5", "#224BC5"],
    "--color-on-accent": ["#FFFFFF", "#FFFFFF"],
    "--color-background-body": ["#FBFAF6", "#FBFAF6"],
    "--color-text-primary": ["#17213B", "#17213B"],
  },
});
function Sample() {
  const [rate, setRate] = useState(48);
  function y(x: number) {
    return 135 - 94 * Math.sin((x / 560) * 5 * Math.PI - 0.9);
  }
  return (
    <section className={s.sample}>
      <article>
        <header className={s.row}>
          <BookOpenText size={20} />
          Interactive sample lesson
        </header>
        <h2>Sampling a signal</h2>
        <p>
          Take more samples per second to capture finer changes in a sound wave.
        </p>
        <svg
          viewBox="0 0 584 270"
          role="img"
          aria-label={"A continuous wave sampled at " + rate + " kilohertz"}
        >
          <g transform="translate(12 0)">
            {Array.from({ length: 21 }, (_, i) => (
              <path key={i} d={"M" + 28 * i + " 0v270"} className={s.grid} />
            ))}
            {Array.from({ length: 9 }, (_, i) => (
              <path
                key={i}
                d={"M0 " + (23 + 28 * i) + "h560"}
                className={s.grid}
              />
            ))}
            <path d="M0 135h560" className={s.axis} />
            <polyline
              fill="none"
              stroke="currentColor"
              strokeWidth={3}
              points={Array.from(
                { length: 561 },
                (_, x) => x + "," + y(x),
              ).join(" ")}
            />
            {Array.from({ length: rate / 2 + 1 }, (_, i) => {
              const x = (1120 * i) / rate;
              return (
                <g key={i}>
                  <path d={"M" + x + " 135V" + y(x)} className={s.stem} />
                  <circle cx={x} cy={y(x)} r={5.5} className={s.dot} />
                </g>
              );
            })}
          </g>
        </svg>
        <label className={s.between} htmlFor="rate">
          Sampling rate <strong>{rate} kHz</strong>
        </label>
        <input
          id="rate"
          type="range"
          min="12"
          max="96"
          step="4"
          value={rate}
          onChange={(e) => setRate(+e.target.value)}
        />
        <footer className={s.between}>
          Nyquist frequency <output htmlFor="rate">{rate / 2} kHz</output>
        </footer>
      </article>
    </section>
  );
}
function Access() {
  const [signup, toggle] = useState(false),
    [email, setMail] = useState(""),
    [password, setPass] = useState("");
  const health = useData<{ demo: boolean; demoLogins: boolean }>("/health");
  const { run, busy, error } = useAction();
  function enter(role?: string) {
    run(async () => {
      const user = await post<Profile>(
        "/auth/" + (signup && !role ? "signup" : "login"),
        role
          ? { email: role + "@demo.test", password: "LearnHere!24" }
          : { email, password },
      );
      go("/");
      cache.setQueryData(["/me"], user);
    });
  }
  return (
    <section className={s.login}>
      <section className={s.identity}>
        <Logo />
        <article className={s.auth}>
          <h1>{signup ? "Create an account" : "Welcome back"}</h1>
          <p>
            {signup
              ? "Join as a student with your email."
              : "Sign in to your learning workspace."}
          </p>
          <form
            className={s.stack}
            onSubmit={(e) => {
              e.preventDefault();
              enter();
            }}
          >
            <Field
              size="lg"
              label="Email address"
              placeholder="you@example.com"
              type="email"
              value={email}
              onChange={setMail}
              isRequired
              autoComplete="username"
            />
            <Field
              size="lg"
              label="Password"
              type="password"
              placeholder={
                signup ? "At least 8 characters" : "Enter your password"
              }
              value={password}
              onChange={setPass}
              isRequired
              autoComplete={signup ? "new-password" : "current-password"}
            />
            <ErrorBox error={error || health.error?.message} />
            <B
              size="lg"
              width="100%"
              variant="primary"
              type="submit"
              label={signup ? "Create student account" : "Sign in"}
              isLoading={busy}
            />
          </form>
          <p className={s.center}>
            {signup ? "Already registered?" : "New to EduNexus?"}{" "}
            <button className={s.link} onClick={() => toggle(!signup)}>
              {signup ? "Sign in" : "Create an account"}
            </button>
          </p>
          {health.data?.demoLogins && !signup && (
            <section className={s.quick}>
              <p>
                {health.data.demo
                  ? "Try a demo account"
                  : "Shared demo accounts use live Gemini. Use sample files only."}
              </p>
              <section className={s.pair}>
                <B
                  size="lg"
                  label="Instructor"
                  icon={<Presentation size={18} />}
                  isDisabled={busy}
                  onClick={() => enter("instructor")}
                />
                <B
                  size="lg"
                  label="Student"
                  icon={<GraduationCap size={20} />}
                  isDisabled={busy}
                  onClick={() => enter("student")}
                />
              </section>
            </section>
          )}
        </article>
      </section>
      <Sample />
    </section>
  );
}
function App() {
  const profile = useData<Profile>("/me"),
    [path, set] = useState(location.hash.slice(1)),
    [offline, off] = useState(!navigator.onLine);
  const logout = useAction();
  useEffect(() => {
    function nav() {
      if (
        !window.dispatchEvent(new Event("attemptleave", { cancelable: true }))
      ) {
        history.replaceState(null, "", "#" + path);
        return;
      }
      set(location.hash.slice(1));
      window.scrollTo(0, 0);
    }
    function online() {
      off(!navigator.onLine);
    }
    window.addEventListener("hashchange", nav);
    window.addEventListener("online", online);
    window.addEventListener("offline", online);
    return () => {
      window.removeEventListener("hashchange", nav);
      window.removeEventListener("online", online);
      window.removeEventListener("offline", online);
    };
  }, [path]);
  const user = profile.data;
  if (profile.isPending) return <Loading />;
  if (!user) return <Access />;
  const [, view, id, child, sub] = path.split("/");
  const author = user.role === "instructor";
  const tab = author
    ? "courses"
    : view === "learn" || view === "course"
      ? "learn"
      : "catalogue";
  return (
    <>
      <header className={s.bar}>
        <section className={s.shell}>
          <a href="#/" aria-label="EduNexus home">
            <Logo />
          </a>
          <nav aria-label="Workspace">
            <TabList
              value={tab}
              onChange={(t) => go(t === "learn" ? "/learn" : "/")}
              overflow="scroll"
            >
              {author ? (
                <Tab label="My courses" value="courses" href="#/" />
              ) : (
                [
                  <Tab
                    key="cat"
                    label="Catalogue"
                    value="catalogue"
                    href="#/"
                  />,
                  <Tab
                    key="learn"
                    label="My learning"
                    value="learn"
                    href="#/learn"
                  />,
                ]
              )}
            </TabList>
          </nav>
          <section className={s.account}>
            {user.email === user.role + "@demo.test" ? "Demo " : ""}
            {user.role}
            <B
              label="Sign out"
              size="sm"
              isIconOnly
              icon={<LogOut size={18} />}
              tooltip="Sign out"
              variant="ghost"
              onClick={() =>
                logout.run(async () => {
                  if (
                    !window.dispatchEvent(
                      new Event("attemptleave", { cancelable: true }),
                    )
                  )
                    return;
                  await post("/auth/logout");
                  cache.clear();
                  location.replace(location.pathname);
                  location.reload();
                })
              }
            />
          </section>
        </section>
      </header>
      <section className={s.wrap}>
        <ErrorBox
          error={
            offline
              ? "Offline. Reconnect to save changes. Quiz deadlines still apply."
              : logout.error
          }
        />
        <Suspense fallback={<Loading />}>
          {view === "course" && id ? (
            child === "studio" && author ? (
              <StudioPage
                key={sub}
                course={id}
                id={sub}
                demo={user.provider === "demo"}
              />
            ) : child === "attempt" && !author ? (
              <Exam key={sub} id={sub} course={id} />
            ) : (
              <CoursePage key={id} id={id} author={author} />
            )
          ) : (
            <Library key={tab} author={author} mine={tab === "learn"} />
          )}
        </Suspense>
      </section>
    </>
  );
}
createRoot(document.getElementById("root")!).render(
  <Theme theme={theme} mode="light">
    <QueryClientProvider client={cache}>
      <App />
    </QueryClientProvider>
  </Theme>,
);
