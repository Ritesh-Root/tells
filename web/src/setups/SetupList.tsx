import type { ReactNode } from "react";
import type { SetupsResponse } from "../api";
import emptyArt from "../assets/empty-state.png";
import { SetupCard } from "./SetupCard";

type Props = {
  data: SetupsResponse;
  selectedId: string | null;
  onSelect: (setupId: string) => void;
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

/** Ranked setup cards, or the API's reason with the counts behind it. */
export function SetupList({ data, selectedId, onSelect }: Props) {
  if (data.reason || data.setups.length === 0) {
    return (
      <Empty title={data.reason ?? "No recurring setup yet"}>
        <p className="empty-detail">
          {data.defense_rounds} defensive rounds on this map, {data.excluded_early_contact} left out for early
          contact.
        </p>
      </Empty>
    );
  }
  // one scale for every whisker so cards compare at a glance; rounded up to the next 10%
  const axisMax = Math.max(0.1, Math.ceil(Math.max(...data.setups.map((s) => s.interval[1])) * 10) / 10);
  return (
    <>
      <p className="meta">
        Share of {data.defense_rounds - data.excluded_early_contact} rounds with a range (95% interval,
        resampling whole series). Bars run from 0 to {Math.round(axisMax * 100)}%.
      </p>
      <ol className="cards">
        {data.setups.map((s) => (
          <li key={s.setup_id}>
            <SetupCard
              setup={s}
              selected={s.setup_id === selectedId}
              axisMax={axisMax}
              onSelect={() => onSelect(s.setup_id)}
            />
          </li>
        ))}
      </ol>
    </>
  );
}
