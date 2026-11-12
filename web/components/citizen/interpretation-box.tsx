import type { Interpretation } from "@/lib/api-types";

export function InterpretationBox({
  interpretation,
}: {
  interpretation: Interpretation;
}) {
  return (
    <div className="rounded-md bg-surface-muted p-3 text-caption text-muted-foreground">
      <p className="font-semibold break-words">{interpretation.intro}</p>
      <ol className="mt-1 list-decimal pl-5">
        {interpretation.items.map((item, index) => (
          <li key={index} className="break-words">
            {item}
          </li>
        ))}
      </ol>
    </div>
  );
}
