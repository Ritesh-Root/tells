import type { Setup } from "../api";

const pct = (v: number) => `${Math.round(v * 100)}%`;
export const agentName = (agent: string) => agent.charAt(0).toUpperCase() + agent.slice(1);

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
    <svg className="whisker" width="80" height="10" viewBox="0 0 80 10" aria-hidden="true">
      <line x1="1" x2="79" y1="5" y2="5" className="whisker-axis" />
      <line x1={x(lo)} x2={x(hi)} y1="5" y2="5" className="whisker-range" />
      <rect x={x(share) - 1} y="1" width="2" height="8" className="whisker-share" />
    </svg>
  );
}

type Props = {
  setup: Setup;
  selected: boolean;
  axisMax: number;
  colors: Map<string, string>;
  onSelect: () => void;
};

export function SetupCard({ setup, selected, axisMax, colors, onSelect }: Props) {
  const [lo, hi] = setup.interval;
  const of = (share: number) => `${Math.round(share * setup.rounds)} of ${setup.rounds}`;
  return (
    <button type="button" className="card" aria-pressed={selected} onClick={onSelect}>
      <span className="formation">{setup.formation}</span>
      <span className="share-row">
        <span className="share">{pct(setup.share)}</span>
        <Whisker share={setup.share} interval={setup.interval} axisMax={axisMax} />
        <span className="interval" title="95% interval, resampling whole series">
          <span className="visually-hidden">, 95% interval </span>
          {Math.round(lo * 100)}–{pct(hi)}
        </span>
      </span>
      <span className="evidence-text">{setup.evidence}</span>
      <span className="facts">
        <span>
          Won {setup.wins} of {setup.rounds}
        </span>
        <span>Operator in {of(setup.op_share)}</span>
        <span>Contact before 25 s in {of(setup.contact_between_share)}</span>
      </span>
      <span className="agents">
        {setup.opening.map((p) => (
          <span key={p.player_id} className="agent">
            <span
              className="swatch"
              style={{ background: `var(${colors.get(p.player_id) ?? "--text-faint"})` }}
            />
            {agentName(p.agent)}
          </span>
        ))}
      </span>
    </button>
  );
}
