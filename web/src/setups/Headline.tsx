import type { SetupsResponse } from "../api";
import { agentName } from "./FormationCard";

const pct = (v: number) => `${Math.round(v * 100)}%`;
const title = (map: string) => map.charAt(0).toUpperCase() + map.slice(1);

/** One sentence over counted facts, plus the shared comp when every card has it. */
export function Headline({ data: d }: { data: SetupsResponse }) {
  const top = d.formations[0];
  const shared =
    d.comp.length > 0 &&
    d.formations.length > 0 &&
    d.formations.every((f) => [...f.agents].sort().join() === [...d.comp].sort().join());
  const early = d.excluded_early_contact;
  const sentence = [
    d.baseline.rate === null
      ? `On ${title(d.map)}, ${d.team} played ${d.defense_rounds} defense rounds (${d.series} series).`
      : `On ${title(d.map)}, ${d.team} won ${pct(d.baseline.rate)} of ${d.defense_rounds} defense rounds (${d.series} series).`,
    `Most common opening: ${top ? `${top.formation} (${pct(top.share)})` : "none recurring yet"}.`,
    d.op_rate === null ? "" : `Operator in ${pct(d.op_rate)} of defense rounds.`,
    early === 0
      ? ""
      : early === 1
        ? "1 round had contact before the opening snapshot: it counts in the win rate, not in setups."
        : `${early} rounds had contact before the opening snapshot: they count in the win rate, not in setups.`,
  ]
    .filter(Boolean)
    .join(" ");
  return (
    <div className="headline">
      <p>{sentence}</p>
      {shared && <p className="meta">Comp: {d.comp.map(agentName).join(", ")}</p>}
    </div>
  );
}
