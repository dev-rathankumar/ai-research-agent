import { useEffect, useRef, useState } from "react";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { runResearch } from "./api";

const HEADING = "What do you want to know today? Hello World!";

const EXAMPLES = [
  "Which AI skills are companies hiring for in 2027?",
  "FastAPI or Django for an AI product?",
  "How are companies using AI agents today?",
];

const START = { step: null, plan: [], searches: [], urls: [], report: "", sources: [] };

const site = (url) => {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
};

// Adds one streamed event to what is on screen.
function apply(run, event) {
  switch (event.type) {
    case "status":
      return { ...run, step: event.step };
    case "plan":
      return { ...run, plan: event.steps };
    case "search":
      return { ...run, searches: [...run.searches, event.query] };
    case "pages":
      return { ...run, urls: [...new Set([...run.urls, ...event.urls])] };
    case "clear":
      return { ...run, report: "" };
    case "text":
      return { ...run, report: run.report + event.text };
    case "done":
      return { ...run, step: "done", sources: event.sources };
    default:
      return run;
  }
}

export default function App() {
  const [question, setQuestion] = useState("");
  const [asked, setAsked] = useState("");
  const [run, setRun] = useState(START);
  const [error, setError] = useState("");
  const controller = useRef(null);
  const working = Boolean(asked) && run.step !== "done" && !error;

  async function start(text) {
    const value = text.trim();
    if (value.length < 5 || working) return;
    controller.current = new AbortController();
    setQuestion(value);
    setAsked(value);
    setRun({ ...START, step: "plan" });
    setError("");
    try {
      let finished = false;
      await runResearch(
        value,
        (event) => {
          if (event.type === "error") throw new Error(event.message);
          if (event.type === "done") finished = true;
          setRun((current) => apply(current, event));
        },
        controller.current.signal,
      );
      if (!finished) throw new Error("The connection closed early. Please try again.");
    } catch (problem) {
      if (problem.name !== "AbortError") setError(problem.message);
    }
  }

  function reset() {
    controller.current?.abort();
    setAsked("");
    setQuestion("");
    setRun(START);
    setError("");
  }

  return (
    <div className={asked ? "app running" : "app"}>
      <header>
        <button className="brand" onClick={reset}>
          <img src="/favicon.svg" alt="" />
          AI Research Agent
        </button>
        {asked && (
          <button className="ghost" onClick={reset}>
            New research
          </button>
        )}
      </header>

      {asked ? (
        <main className="workspace">
          <Steps run={run} working={working} />
          <Report question={asked} run={run} working={working} error={error} retry={() => start(asked)} />
        </main>
      ) : (
        <main className="home">
          <h1>{HEADING}</h1>
          <p>Ask a question. The agent searches the web, reads the sources and writes you a report.</p>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              start(question);
            }}
          >
            <input
              autoFocus
              aria-label="Your question"
              placeholder="Type your question"
              value={question}
              minLength={5}
              maxLength={300}
              required
              onChange={(e) => setQuestion(e.target.value)}
            />
            <button type="submit">Research</button>
          </form>
          <ul className="examples">
            {EXAMPLES.map((example) => (
              <li key={example}>
                <button onClick={() => start(example)}>{example}</button>
              </li>
            ))}
          </ul>
        </main>
      )}
    </div>
  );
}

const ORDER = ["plan", "search", "write", "done"];

function Steps({ run, working }) {
  const seconds = useTimer(working);
  const now = ORDER.indexOf(run.step);
  const state = (step) => {
    const at = ORDER.indexOf(step);
    if (now > at) return "finished";
    if (now === at) return working ? "active" : "stopped";
    return "waiting";
  };

  return (
    <aside aria-label="What the agent is doing">
      <div className="clock">
        <span>{working ? "Working" : run.step === "done" ? "Finished" : "Stopped"}</span>
        <span>{seconds}s</span>
      </div>

      <ol>
        <li className={state("plan")}>
          <h2>Plan the research</h2>
          {run.plan.map((step) => (
            <p key={step}>{step}</p>
          ))}
        </li>
        <li className={state("search")}>
          <h2>
            Search and read the web
            {run.urls.length > 0 && <b>{run.urls.length} pages</b>}
          </h2>
          {run.searches.map((query, i) => (
            <p key={i} className="search">
              {query}
            </p>
          ))}
        </li>
        <li className={state("write")}>
          <h2>Write the report</h2>
        </li>
      </ol>
    </aside>
  );
}

function Report({ question, run, working, error, retry }) {
  return (
    <article aria-busy={working}>
      <h1>{question}</h1>

      {!run.report && !error && (
        <div className="skeleton" aria-label="The report will appear here">
          <i /> <i /> <i /> <i />
        </div>
      )}

      <div className="markdown">
        <Markdown remarkPlugins={[remarkGfm]} components={{ a: Citation, table: Table }}>
          {run.report}
        </Markdown>
      </div>

      {error && (
        <div className="error" role="alert">
          <p>{error}</p>
          <button onClick={retry}>Try again</button>
        </div>
      )}

      {run.sources.length > 0 && (
        <section className="sources">
          <h2>Sources</h2>
          <ol>
            {run.sources.map(({ url, title }) => (
              <li key={url}>
                <a href={url} target="_blank" rel="noreferrer">
                  {title}
                  <span>{site(url)}</span>
                </a>
              </li>
            ))}
          </ol>
        </section>
      )}
    </article>
  );
}

const Citation = ({ href, children }) => (
  <a href={href} target="_blank" rel="noreferrer">
    {children}
  </a>
);

const Table = ({ children }) => (
  <div className="table">
    <table>{children}</table>
  </div>
);

// Counts seconds while the agent works.
function useTimer(running) {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    if (!running) return;
    const began = Date.now();
    const id = setInterval(() => setSeconds(Math.floor((Date.now() - began) / 1000)), 200);
    return () => clearInterval(id);
  }, [running]);
  return seconds;
}
