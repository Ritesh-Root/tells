import type { Reaction } from "../api";
import { focusTable, roundKey } from "../evidence/EvidenceList";
import { agentName, type RoundFilter } from "./FormationCard";

const SHOWN = 5;

const rate = (r: Reaction) => r.moved / r.rounds;
/** Highest share of rounds first; equal shares by more moves. */
const byRate = (a: Reaction, b: Reaction) => rate(b) - rate(a) || b.moved - a.moved;
const key = (r: Reaction) => `${r.player_id}:${r.from}:${r.to}:${r.side}`;

type FilterProps = { filterId: string | null; onFilter: (filter: RoundFilter | null) => void };

function Findings({ list, filterId, onFilter }: FilterProps & { list: Reaction[] }) {
  return (
    <ul className="findings">
      {list.map((r) => (
        <li key={key(r)}>
          <button
            type="button"
            className="finding"
            aria-pressed={`reaction|${key(r)}` === filterId}
            title="Show these rounds"
            onClick={() => {
              const id = `reaction|${key(r)}`;
              if (id === filterId) {
                onFilter(null);
                focusTable();
              } else
                onFilter({
                  id,
                  label: `${r.name} to ${r.to} after ${r.side}-side contact`,
                  keys: r.round_keys.map(([game_id, round_no]) => roundKey({ game_id, round_no })),
                });
            }}
          >
            {`On ${r.side}-side contact before 25 s, ${r.name} (${r.agent_mostly ? "mostly " : ""}${agentName(r.agent)}, ${r.from}) moves to ${r.to}: ${r.moved} of ${r.rounds} rounds, ${r.series} series. Without contact: ${r.base_moved} of ${r.base_rounds}.`}
          </button>
        </li>
      ))}
    </ul>
  );
}

type Props = FilterProps & {
  reactions: Reaction[];
};

/** Where players moved after an early contact, pooled over the team and map: the top 5 by rate, the rest behind a disclosure. */
export function Reactions({ reactions, filterId, onFilter }: Props) {
  const sorted = [...reactions].sort(byRate);
  return (
    <div className="reactions">
      <p className="meta">
        Counted over every round of this team on this map; listed for players whose opening spot occurs in
        this formation.
      </p>
      {sorted.length === 0 ? (
        <p className="meta">
          No reaction passes the floors (3 rounds from 2 series, a base of 3 rounds without contact, and a
          clear gap from it).
        </p>
      ) : (
        <>
          <Findings list={sorted.slice(0, SHOWN)} filterId={filterId} onFilter={onFilter} />
          {sorted.length > SHOWN && (
            <details className="more-findings">
              <summary className="more-summary">{`Show all ${sorted.length}`}</summary>
              <Findings list={sorted.slice(SHOWN)} filterId={filterId} onFilter={onFilter} />
            </details>
          )}
        </>
      )}
    </div>
  );
}
