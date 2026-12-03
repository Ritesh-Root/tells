import type { ReactNode } from "react";
import type { SetupsResponse } from "../api";
import emptyArt from "../assets/empty-state.png";
import { FormationCard, type RoundFilter } from "./FormationCard";
import { Headline } from "./Headline";

type Props = {
  data: SetupsResponse;
  formation: string | null;
  variant: string | null;
  /** null picks a formation alone; a variant id picks it inside its formation. */
  onSelect: (formation: string, variant: string | null) => void;
  /** The id of the rounds filter now set, if any. */
  filterId: string | null;
  onFilter: (filter: RoundFilter | null) => void;
};

/** An empty or no-result panel: the reason over the line-art backdrop, details beneath. */
export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="empty chamfer">
      <img className="empty-art" src={emptyArt} alt="" width="960" height="540" />
      <p className="empty-title">{title}</p>
      {children}
    </div>
  );
}

/** Formations pooled below the listing floor: a count that opens to the list. */
function Others({ list }: { list: SetupsResponse["other_formations"] }) {
  if (list.length === 0) return null;
  return (
    <details className="others">
      <summary>Other formations ({list.reduce((n, o) => n + o.rounds, 0)} rounds)</summary>
      <ul>
        {list.map((o) => (
          <li key={o.formation}>
            {o.formation} · {o.rounds}
          </li>
        ))}
      </ul>
    </details>
  );
}

/** The headline, ranked formation cards and the pooled rest; or the API's reason with the counts behind it. */
export function FormationList({ data, formation, variant, onSelect, filterId, onFilter }: Props) {
  const headline = data.defense_rounds > 0 ? <Headline data={data} /> : null;
  if (data.reason || data.formations.length === 0) {
    return (
      <>
        {headline}
        <Empty title={data.reason ?? "No recurring setup yet"}>
          <p className="empty-detail">
            {data.defense_rounds} defensive rounds on this map, {data.excluded_early_contact} left out for
            early contact.
          </p>
        </Empty>
        <Others list={data.other_formations} />
      </>
    );
  }
  // one scale for every whisker so cards compare at a glance; rounded up to the next 10%
  const axisMax = Math.max(
    0.1,
    Math.ceil(Math.max(...data.formations.filter((f) => !f.one_series).map((f) => f.interval[1])) * 10) / 10,
  );
  return (
    <>
      {headline}
      <p className="meta">
        How often each opening was set up, out of {data.eligible_rounds} rounds without early contact.
      </p>
      <ol className="cards">
        {data.formations.map((f, i) => (
          <li key={f.formation}>
            <FormationCard
              formation={f}
              first={i === 0}
              selected={f.formation === formation}
              variantId={f.formation === formation ? variant : null}
              eligible={data.eligible_rounds}
              axisMax={axisMax}
              baseline={data.baseline}
              comp={data.comp}
              onSelect={(v) => onSelect(f.formation, v)}
              filterId={filterId}
              onFilter={onFilter}
            />
          </li>
        ))}
      </ol>
      <details className="others">
        <summary>How these numbers are counted</summary>
        <p className="meta">
          Each share is a formation's rounds over the {data.eligible_rounds} rounds without early contact.
          "Could be" ranges are 95% intervals from resampling whole series; bars run from 0 to{" "}
          {Math.round(axisMax * 100)}%.
        </p>
      </details>
      <Others list={data.other_formations} />
    </>
  );
}
