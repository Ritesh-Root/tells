// @vitest-environment jsdom
import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, expect, test, vi } from "vitest";
import type { Baseline, Formation } from "../api";
import { FormationCard } from "./FormationCard";
import { COMP, formation, member, variant } from "./testData";

// biome-ignore lint/suspicious/noExplicitAny: React's flag for act() outside a test renderer
(globalThis as any).IS_REACT_ACT_ENVIRONMENT = true;

afterEach(() => {
  document.body.innerHTML = "";
});

const baseline: Baseline = { won: 20, decided: 40, rate: 0.5, interval: [0.4, 0.6], series: 5 };

async function render(f: Formation, props: Partial<Parameters<typeof FormationCard>[0]> = {}) {
  const host = document.body.appendChild(document.createElement("div"));
  const p = {
    formation: f,
    first: false,
    selected: false,
    variantId: null,
    eligible: 36,
    axisMax: 0.5,
    baseline,
    comp: COMP,
    onSelect: () => {},
    filterId: null,
    onFilter: () => {},
    ...props,
  };
  await act(async () => createRoot(host).render(<FormationCard {...p} />));
  return host;
}

test("the share says of what, and the line under it says what other matches could show", async () => {
  const host = await render(formation());
  expect(host.querySelector(".share")?.textContent).toBe("30%");
  expect(host.querySelector(".of")?.textContent).toBe("of rounds without early contact");
  expect(host.querySelector(".whisker")).not.toBeNull();
  expect(host.querySelector(".interval")?.textContent).toBe(
    "3 of 36 rounds · could be 10–50% in other matches",
  );
  // the technical wording lives in the list's "How these numbers are counted"
  expect(host.querySelector(".interval")?.hasAttribute("title")).toBe(false);
  expect(host.textContent).not.toContain("likely");
  expect(host.textContent).not.toMatch(/\brange\b/i);
  expect(host.textContent).toContain("3/10 rounds · 2 series · 2 opponents");
});

test("win line sets the formation against the team's baseline", async () => {
  const host = await render(formation());
  expect(host.textContent).toContain("Won 1 of 3 · team 50% on defense here");
});

test("one series: words instead of a percentage and whisker", async () => {
  const host = await render(
    formation({
      series: 1,
      one_series: true,
      opponents: ["Bravo"],
      evidence: "seen 3 times vs Bravo, one match",
    }),
  );
  expect(host.querySelector(".share")).toBeNull();
  expect(host.querySelector(".whisker")).toBeNull();
  expect(host.textContent).not.toContain("could be");
  expect(host.textContent).not.toContain("rounds without early contact");
  expect(host.textContent?.match(/seen 3 times vs Bravo, one match/g)).toHaveLength(1);
});

test("uses k of d decided when a member winner is unknown", async () => {
  const host = await render(formation({ wins: 1, members: [member(true), member(false), member(null)] }));
  expect(host.textContent).toContain("Won 1 of 2 decided · team 50% on defense here");
  expect(host.textContent).not.toContain("Won 1 of 3");
});

test("shows Thin evidence under 5 rounds or one series, and not otherwise", async () => {
  expect((await render(formation({ thin: true }))).textContent).toContain("Thin evidence");
  document.body.innerHTML = "";
  expect((await render(formation({ thin: false, rounds: 8 }))).textContent).not.toContain("Thin evidence");
});

test("operator line counts rounds", async () => {
  const host = await render(formation({ rounds: 12, op_share: 0.5 }));
  expect(host.textContent).toContain("Operator in 6 of 12");
});

test("only the first card carries the subtitle", async () => {
  expect((await render(formation(), { first: true })).textContent).toContain(
    "Defenders per site at the opening snapshot",
  );
  document.body.innerHTML = "";
  expect((await render(formation())).textContent).not.toContain("Defenders per site");
});

test("hides agent chips when agents equal comp, shows them when they differ", async () => {
  expect((await render(formation())).querySelector(".agents")).toBeNull();
  document.body.innerHTML = "";
  const host = await render(formation({ agents: ["astra", "breach", "omen", "sova", "jett"] }));
  expect(host.querySelector(".agents")?.textContent).toContain("Jett");
});

const lost = {
  lost: 5,
  plants: [
    {
      site: "C",
      count: 3,
      median_t: 52.4,
      alive: ["5v5", "5v4", "4v4"],
      rounds: [
        ["g", 2],
        ["g", 3],
        ["g", 4],
      ] as [string, number][],
    },
    { site: null, count: 1, median_t: 30, alive: ["?"], rounds: [["g", 5]] as [string, number][] },
  ],
  no_plant: { count: 1, rounds: [["g", 6]] as [string, number][] },
};

test("how-it-lost is a list: a lead line, then one button per part, no comma separators", async () => {
  const onFilter = vi.fn();
  const host = await render(formation({ how_lost: lost }), { onFilter });
  const box = host.querySelector(".how-lost");
  expect(box?.querySelector(".lost-lead")?.textContent).toBe("Lost 5");
  const items = [...(box?.querySelectorAll("ul > li") ?? [])];
  expect(items.map((li) => li.textContent)).toEqual([
    "planted C ×3 · median 52 s · alive at plant (atk v def): 5v5, 5v4, 4v4",
    "planted site unknown ×1 · median 30 s · alive at plant (atk v def): ?",
    "no plant ×1",
  ]);
  // nothing between the items to wrap onto a new line
  expect(box?.textContent).not.toMatch(/,\s*(planted|no plant)/);
  const buttons = [...(box?.querySelectorAll("button") ?? [])];
  expect(buttons).toHaveLength(3);
  await act(async () => buttons[0].click());
  expect(onFilter).toHaveBeenCalledWith({
    id: "2 A · 1 B · 2 C|planted C ×3 · median 52 s · alive at plant (atk v def): 5v5, 5v4, 4v4",
    label: "planted C ×3 · median 52 s · alive at plant (atk v def): 5v5, 5v4, 4v4",
    keys: ["g:2", "g:3", "g:4"],
  });
  await act(async () => buttons[2].click());
  expect(onFilter).toHaveBeenLastCalledWith({
    id: "2 A · 1 B · 2 C|no plant ×1",
    label: "no plant ×1",
    keys: ["g:6"],
  });
});

test("the part that set the filter is aria-pressed until it clears", async () => {
  const id = "2 A · 1 B · 2 C|no plant ×1";
  const pressed = async (filterId: string | null) => {
    document.body.innerHTML = "";
    const host = await render(formation({ how_lost: lost }), { filterId });
    return [...host.querySelectorAll<HTMLButtonElement>(".how-lost button")].map((b) =>
      b.getAttribute("aria-pressed"),
    );
  };
  expect(await pressed(null)).toEqual(["false", "false", "false"]);
  expect(await pressed(id)).toEqual(["false", "false", "true"]);
  expect(await pressed("some other card|no plant ×1")).toEqual(["false", "false", "false"]);
});

test("site unknown and no plant parts render, and no plant is left out at zero", async () => {
  const host = await render(formation({ how_lost: { ...lost, no_plant: { count: 0, rounds: [] } } }));
  expect(host.querySelector(".how-lost")?.textContent).toContain("planted site unknown ×1");
  expect(host.querySelector(".how-lost")?.textContent).not.toContain("no plant");
});

test("No losses when the formation never lost", async () => {
  expect((await render(formation())).querySelector(".how-lost")?.textContent).toBe("No losses");
});

test("a how-it-lost button also selects its own formation", async () => {
  const onSelect = vi.fn();
  const host = await render(formation({ how_lost: lost }), { onSelect });
  await act(async () => host.querySelector<HTMLButtonElement>(".how-lost button")?.click());
  expect(onSelect).toHaveBeenCalledWith(null);
});

test("variants are listed on every card, so selecting never changes a card's height", async () => {
  const f = formation({ variants: [variant(), variant({ setup_id: "2 A · 1 B · 2 C#2", rounds: 4 })] });
  const idle = await render(f);
  expect(idle.querySelectorAll(".variants > li")).toHaveLength(2);
  expect(idle.querySelectorAll('.variants [aria-pressed="true"]')).toHaveLength(0);
  const lostRows = await render(formation({ variants: [variant({ how_lost: lost })] }));
  expect(lostRows.querySelector(".variants .how-lost")?.textContent).toContain("Lost 5");
  document.body.innerHTML = "";
  const onSelect = vi.fn();
  const host = await render(f, { selected: true, variantId: "2 A · 1 B · 2 C#2", onSelect });
  const items = [...host.querySelectorAll(".variants > li")];
  expect(items).toHaveLength(2);
  expect(items[0].textContent).toContain("Variant 1");
  // variant rows say how many rounds and series, and never repeat the team rate
  expect(items[0].querySelector(".meta")?.textContent).toBe("3 rounds · 2 series · Won 2 of 3");
  expect(items[0].textContent).not.toContain("on defense here");
  expect(items[1].querySelector("button")?.getAttribute("aria-pressed")).toBe("true");
  await act(async () => items[0].querySelector<HTMLButtonElement>("button")?.click());
  expect(onSelect).toHaveBeenCalledWith("2 A · 1 B · 2 C#1");
});

test("every card with variants heads the rows with what a variant is", async () => {
  const head = "Variants · same head-count, players in nearly the same spots";
  const host = await render(formation({ variants: [variant()] }));
  const list = host.querySelector(".variants");
  expect(host.querySelector(".variants-head")?.textContent).toBe(head);
  expect(list?.getAttribute("aria-labelledby")).toBe(host.querySelector(".variants-head")?.id);
  document.body.innerHTML = "";
  expect((await render(formation())).querySelector(".variants-head")).toBeNull();
});

test("a variant shows its how-it-lost line only when it lost", async () => {
  const f = formation({ variants: [variant({ how_lost: lost })] });
  const host = await render(f, { selected: true });
  expect(host.querySelector(".variants .how-lost")?.textContent).toContain("Lost 5");
  document.body.innerHTML = "";
  const none = await render(formation({ variants: [variant()] }), { selected: true });
  expect(none.querySelector(".variants .how-lost")).toBeNull();
});

test("selecting the card again selects the formation, clearing the variant", async () => {
  const onSelect = vi.fn();
  const host = await render(formation({ variants: [variant()] }), {
    selected: true,
    variantId: "x#1",
    onSelect,
  });
  await act(async () => host.querySelector<HTMLButtonElement>(".card-pick")?.click());
  expect(onSelect).toHaveBeenCalledWith(null);
});

test("pressing the part that set the filter clears it and leaves the selection alone", async () => {
  const onFilter = vi.fn();
  const onSelect = vi.fn();
  const id = "2 A · 1 B · 2 C|no plant ×1";
  const host = await render(formation({ how_lost: lost }), { filterId: id, onFilter, onSelect });
  const buttons = [...host.querySelectorAll<HTMLButtonElement>(".how-lost button")];
  await act(async () => buttons[2].click());
  expect(onFilter).toHaveBeenCalledExactlyOnceWith(null);
  expect(onSelect).not.toHaveBeenCalled();
});
