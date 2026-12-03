import type { Group, RoundRef } from "../api";
import type { RoundFilter } from "../setups/FormationCard";

export const roundKey = (r: { game_id: string; round_no: number }) => `${r.game_id}:${r.round_no}`;

type Props = {
  group: Pick<Group, "members" | "medoid">;
  /** Only these rounds are listed. */
  filter: RoundFilter | null;
  selectedRound: string | null;
  labelledBy: string;
  onReplay: (round: RoundRef) => void;
};

type BarProps = {
  group: Pick<Group, "members">;
  filter: RoundFilter;
  onClear: () => void;
};

/**
 * What the rounds filter shows and the way out. It sits at the top of the workspace column, pinned
 * there, so it stays in view however far that column is scrolled.
 */
export function FilterBar({ group, filter, onClear }: BarProps) {
  const shown = group.members.filter((m) => filter.keys.includes(roundKey(m))).length;
  // pooled reaction keys can name rounds of other formations; say so rather than imply a short list is the whole set
  const elsewhere = filter.keys.length - shown;
  return (
    <p className="filter-bar">
      <span className="filter-text">{`Showing ${shown} of ${group.members.length} rounds · ${filter.label}${elsewhere > 0 ? ` · ${elsewhere} more in other formations` : ""}`}</span>
      <button
        type="button"
        className="clear chamfer-sm"
        onClick={() => {
          onClear();
          // the button leaves with the bar; the table is the stable place to land
          document.querySelector<HTMLElement>(".table-wrap")?.focus();
        }}
      >
        Clear filter
      </button>
    </p>
  );
}

/** The member rounds behind the selected formation or variant, oldest first. */
export function EvidenceList({ group, filter, selectedRound, labelledBy, onReplay }: Props) {
  const medoid = roundKey(group.medoid);
  const rows = filter ? group.members.filter((m) => filter.keys.includes(roundKey(m))) : group.members;
  return (
    <>
      {/* the frame stays put while the region inside scrolls sideways on narrow screens */}
      <div className="table-frame chamfer">
        {/* biome-ignore lint/a11y/noNoninteractiveTabindex: a scrollable region must be reachable by keyboard */}
        <section className="table-wrap" aria-labelledby={labelledBy} tabIndex={0}>
          <table aria-labelledby={labelledBy}>
            <thead>
              <tr>
                <th scope="col">Date</th>
                <th scope="col">Opponent</th>
                <th scope="col" className="num">
                  Round
                </th>
                <th scope="col">Result</th>
                <th scope="col">Economy</th>
                <th scope="col">
                  <span className="visually-hidden">Replay</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {rows.map((m) => {
                const key = roundKey(m);
                return (
                  <tr key={key} aria-current={key === selectedRound ? "true" : undefined}>
                    <td className="date">{m.date ?? "—"}</td>
                    <td className="opponent">{m.opponent}</td>
                    <td className="num">
                      {key === medoid && (
                        <span className="medoid-mark" title="Drawn on the map">
                          ●<span className="visually-hidden"> drawn on the map, round</span>{" "}
                        </span>
                      )}
                      {m.round_no}
                    </td>
                    <td className={m.won === null ? undefined : m.won ? "won" : "lost"}>
                      {m.won === null ? "—" : m.won ? "Won" : "Lost"}
                    </td>
                    <td>{m.economy ? m.economy.charAt(0).toUpperCase() + m.economy.slice(1) : "—"}</td>
                    <td>
                      <button
                        type="button"
                        className="replay chamfer-sm"
                        data-round={key}
                        aria-label={`Replay round ${m.round_no} vs ${m.opponent}${m.date ? `, ${m.date}` : ""}`}
                        onClick={() => onReplay(m)}
                      >
                        Replay
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          <p className="meta table-note">● marks the round drawn on the map.</p>
        </section>
      </div>
    </>
  );
}
