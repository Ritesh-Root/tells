import { useId } from "react";
import type { Baseline, Formation, Group, HowLost } from "../api";
import { focusTable, roundKey } from "../evidence/EvidenceList";

const pct = (v: number) => `${Math.round(v * 100)}%`;
export const agentName = (agent: string) => agent.charAt(0).toUpperCase() + agent.slice(1);

/**
 * The rounds a how-it-lost part or reaction stands for, as the keys the rounds table filters on.
 * `id` names the button that set it (card or variant, plus the part), so only that one shows pressed.
 */
export type RoundFilter = { id: string; label: string; keys: string[] };

/** Interval as a bar on a scale shared by every card (0 to `axisMax`), with a tick at the share. */
function Whisker({
  share,
  interval: [lo, hi],
  axisMax,
}: {
  share: number;
  interval: [number, number];
  axisMax: number;
}) {
  const x = (v: number) => 1 + (Math.min(v, axisMax) / axisMax) * 78;
  return (
    // stretched to the card's width; strokes keep their pixel width (vector-effect in CSS)
    <svg
      className="whisker"
      width="80"
      height="10"
      viewBox="0 0 80 10"
      preserveAspectRatio="none"
      aria-hidden="true"
    >
      <line x1="1" x2="79" y1="5" y2="5" className="whisker-axis" />
      <line x1="1" x2="1" y1="2" y2="8" className="whisker-axis" />
      <line x1="79" x2="79" y1="2" y2="8" className="whisker-axis" />
      <line x1={x(lo)} x2={x(hi)} y1="5" y2="5" className="whisker-range" />
      <line x1={x(share)} x2={x(share)} y1="0" y2="10" className="whisker-share" />
    </svg>
  );
}

/** "Won k of n", or "k of d decided" when a round has no recorded winner; the formation's adds the team's rate. */
function winLine(g: Group, baseline?: Baseline): string {
  const decided = g.members.filter((m) => m.won !== null).length;
  const won =
    decided < g.members.length ? `Won ${g.wins} of ${decided} decided` : `Won ${g.wins} of ${g.rounds}`;
  return !baseline || baseline.rate === null ? won : `${won} · team ${pct(baseline.rate)} on defense here`;
}

type LostProps = {
  lost: HowLost;
  /** The formation or variant id the parts belong to; with the part it names the filter. */
  scope: string;
  /** The id of the filter now set, if any: its button shows pressed. */
  filterId: string | null;
  /** null clears it: the part that set the filter was pressed again. */
  onFilter: (filter: RoundFilter | null) => void;
};

/** "Lost 5" over one line per part (planted C ×3 · median 52 s · alive at plant ...): each part filters the rounds table. */
function HowLostLine({ lost, scope, filterId, onFilter }: LostProps) {
  if (lost.lost === 0) return <p className="how-lost">No losses</p>;
  const parts = [
    ...lost.plants.map((p) => ({
      label: `planted ${p.site ?? "site unknown"} ×${p.count} · median ${Math.round(p.median_t)} s · alive at plant (atk v def): ${p.alive.join(", ")}`,
      rounds: p.rounds,
    })),
    ...(lost.no_plant.count
      ? [{ label: `no plant ×${lost.no_plant.count}`, rounds: lost.no_plant.rounds }]
      : []),
  ];
  return (
    <div className="how-lost">
      <p className="lost-lead">{`Lost ${lost.lost}`}</p>
      <ul>
        {parts.map((part) => {
          const id = `${scope}|${part.label}`;
          return (
            <li key={part.label}>
              <button
                type="button"
                className="part"
                aria-pressed={id === filterId}
                title={`Show ${part.rounds.length === 1 ? "this round" : `these ${part.rounds.length} rounds`}`}
                onClick={() => {
                  if (id === filterId) {
                    onFilter(null);
                    focusTable();
                  } else
                    onFilter({
                      id,
                      label: part.label,
                      keys: part.rounds.map(([game_id, round_no]) => roundKey({ game_id, round_no })),
                    });
                }}
              >
                {part.label}
              </button>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

type Props = {
  formation: Formation;
  /** The first card carries the "what is a formation" subtitle. */
  first: boolean;
  selected: boolean;
  /** The selected variant's id, when one of this card's variants is. */
  variantId: string | null;
  /** Rounds without early contact: the denominator of the share. */
  eligible: number;
  axisMax: number;
  baseline: Baseline;
  comp: string[];
  /** null picks the formation itself (clearing any variant); an id picks that variant. */
  onSelect: (variantId: string | null) => void;
  /** The id of the rounds filter now set, if any. */
  filterId: string | null;
  onFilter: (filter: RoundFilter | null) => void;
};

export function FormationCard({
  formation: f,
  first,
  selected,
  variantId,
  eligible,
  axisMax,
  baseline,
  comp,
  onSelect,
  filterId,
  onFilter,
}: Props) {
  const variantsHead = useId();
  const [lo, hi] = f.interval;
  const sameComp = [...f.agents].sort().join() === [...comp].sort().join();
  return (
    <div className="card chamfer" data-selected={selected || undefined}>
      <button type="button" className="card-pick" aria-pressed={selected} onClick={() => onSelect(null)}>
        <span className="formation">{f.formation}</span>
        {first && <span className="card-sub">Defenders per site at the opening snapshot</span>}
        {f.one_series ? (
          // one series is one match: say so in words; a share would overstate it
          <span className="evidence-text">{f.evidence}</span>
        ) : (
          <>
            <span className="share-row">
              <span className="share">{pct(f.share)}</span>
              <span className="of">of rounds without early contact</span>
              <Whisker share={f.share} interval={f.interval} axisMax={axisMax} />
              <span className="interval">
                {`${f.rounds} of ${eligible} rounds · could be ${Math.round(lo * 100)}–${pct(hi)} in other matches`}
              </span>
            </span>
            <span className="evidence-text">{f.evidence}</span>
          </>
        )}
        <span className="facts">
          <span>{winLine(f, baseline)}</span>
          <span>{`Operator in ${Math.round(f.op_share * f.rounds)} of ${f.rounds}`}</span>
          {f.thin && <span className="badge chamfer-sm">Thin evidence</span>}
        </span>
      </button>
      <HowLostLine
        lost={f.how_lost}
        scope={f.formation}
        filterId={filterId}
        onFilter={(filter) => {
          if (filter) onSelect(null);
          onFilter(filter);
        }}
      />
      {!sameComp && (
        <span className="agents">
          {f.agents.map((a, i) => (
            // biome-ignore lint/suspicious/noArrayIndexKey: two players may share an agent
            <span key={i} className="agent">
              {agentName(a)}
            </span>
          ))}
        </span>
      )}
      {f.variants.length > 0 && (
        <>
          <p className="variants-head" id={variantsHead}>
            Variants · same head-count, players in nearly the same spots
          </p>
          <ul className="variants" aria-labelledby={variantsHead}>
            {f.variants.map((v) => (
              <li key={v.setup_id}>
                <button
                  type="button"
                  className="variant-pick"
                  aria-pressed={v.setup_id === variantId}
                  onClick={() => onSelect(v.setup_id)}
                >
                  <span className="variant-name">
                    Variant {v.setup_id.slice(v.setup_id.lastIndexOf("#") + 1)}
                  </span>
                  <span className="meta">
                    {v.rounds} rounds · {v.series} series · {winLine(v)}
                  </span>
                </button>
                {v.how_lost.lost > 0 && (
                  <HowLostLine
                    lost={v.how_lost}
                    scope={v.setup_id}
                    filterId={filterId}
                    onFilter={(filter) => {
                      if (filter) onSelect(v.setup_id);
                      onFilter(filter);
                    }}
                  />
                )}
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}
