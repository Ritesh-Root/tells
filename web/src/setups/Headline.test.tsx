// @vitest-environment jsdom
import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, expect, test } from "vitest";
import { Headline } from "./Headline";
import { COMP, formation, response } from "./testData";

// biome-ignore lint/suspicious/noExplicitAny: React's flag for act() outside a test renderer
(globalThis as any).IS_REACT_ACT_ENVIRONMENT = true;

afterEach(() => {
  document.body.innerHTML = "";
});

async function render(data: ReturnType<typeof response>) {
  const host = document.body.appendChild(document.createElement("div"));
  await act(async () => createRoot(host).render(<Headline data={data} />));
  return host;
}

test("renders the headline sentence from counts", async () => {
  const host = await render(response());
  expect(host.querySelector("p")?.textContent).toBe(
    "On Haven, Team One won 50% of 40 defense rounds (5 series). Most common opening: 2 A · 1 B · 2 C (3 of 36 rounds without early contact). Operator in 85% of defense rounds. 4 rounds had contact before the opening snapshot: they count in the win rate, not in setups.",
  );
});

test("omits the early-contact sentence when excluded is 0", async () => {
  const host = await render(response({ excluded_early_contact: 0 }));
  expect(host.textContent).not.toContain("contact before the opening snapshot");
  expect(host.textContent).toContain("Operator in 85% of defense rounds.");
});

test("says none recurring yet with no formations", async () => {
  const host = await render(response({ formations: [], reason: "No recurring setup yet" }));
  expect(host.textContent).toContain("Most common opening: none recurring yet.");
});

test("a one-series top formation uses the evidence words, not a share", async () => {
  const host = await render(
    response({
      formations: [formation({ one_series: true, evidence: "seen 3 times vs Bravo, one match" })],
    }),
  );
  expect(host.querySelector("p")?.textContent).toContain(
    "Most common opening: 2 A · 1 B · 2 C (seen 3 times vs Bravo, one match).",
  );
  expect(host.textContent).not.toContain("without early contact");
});

test("the win clause counts decided rounds when some are undecided", async () => {
  const undecided = { won: 20, decided: 38, rate: 20 / 38, interval: null, series: 5 };
  const host = await render(response({ baseline: undecided }));
  expect(host.querySelector("p")?.textContent).toContain("won 53% of 38 decided defense rounds (5 series).");
  document.body.innerHTML = "";
  expect((await render(response())).textContent).toContain("won 50% of 40 defense rounds (5 series).");
});

test("the comp line shows whenever there is a comp, even if the cards differ", async () => {
  let host = await render(response());
  expect(host.textContent).toContain("Comp: Astra, Breach, Omen, Sova, Yoru");
  document.body.innerHTML = "";
  host = await render(
    response({ formations: [formation(), formation({ agents: [...COMP.slice(1), "jett"] })] }),
  );
  expect(host.textContent).toContain("Comp: Astra, Breach, Omen, Sova, Yoru");
  document.body.innerHTML = "";
  host = await render(response({ comp: [] }));
  expect(host.textContent).not.toContain("Comp:");
});
