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
    "On Haven, Team One won 50% of 40 defense rounds (5 series). Most common opening: 2 A · 1 B · 2 C (30%). Operator in 85% of defense rounds. 4 rounds had contact before the opening snapshot: they count in the win rate, not in setups.",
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

test("adds the comp line only when every card shares it", async () => {
  let host = await render(response());
  expect(host.textContent).toContain("Comp: Astra, Breach, Omen, Sova, Yoru");
  document.body.innerHTML = "";
  host = await render(
    response({ formations: [formation(), formation({ agents: [...COMP.slice(1), "jett"] })] }),
  );
  expect(host.textContent).not.toContain("Comp:");
});
