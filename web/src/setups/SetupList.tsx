import type { SetupsResponse } from "../api";
import { SetupCard } from "./SetupCard";

type Props = {
  data: SetupsResponse;
  selectedId: string | null;
  colors: Map<string, string>;
  onSelect: (setupId: string) => void;
};

/** Ranked setup cards, or the API's reason with the counts behind it. */
export function SetupList({ data, selectedId, colors, onSelect }: Props) {
  if (data.reason || data.setups.length === 0) {
    return (
      <div className="reason">
        <p className="reason-title">{data.reason ?? "No recurring setup yet"}</p>
        <p className="meta">
          {data.defense_rounds} defensive rounds on this map, {data.excluded_early_contact} left out for early
          contact.
        </p>
      </div>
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
              colors={colors}
              onSelect={() => onSelect(s.setup_id)}
            />
          </li>
        ))}
      </ol>
    </>
  );
}
