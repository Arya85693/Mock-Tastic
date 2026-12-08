import { SQL, type SqlName } from "@/lib/sql";

/** Shows the real SQL (from lib/sql.ts) behind part of a page. */
export function QueryNote({ title, names }: { title: string; names: SqlName[] }) {
  return (
    <details className="sql">
      <summary>{title}</summary>
      {names.map((name) => (
        <div key={name}>
          <p className="tiny muted">SQL.{name}</p>
          <pre>{SQL[name].trim() || "-- not written yet (website/lib/sql.ts)"}</pre>
        </div>
      ))}
    </details>
  );
}
